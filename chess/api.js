// Where the app's data comes from. On this Mac (localhost) it's the local server: native Stockfish, saved analysis,
// the puzzle maker. Anywhere else (powerband.fit/chess, plain files) everything runs in the visitor's browser:
// Stockfish as WebAssembly in Web Workers, saved analysis in IndexedDB, games straight from chess.com's public API,
// and puzzles from puzzles.json (made ahead of time on the Mac).
const LOCAL = /^(localhost|127\.0\.0\.1)$/.test(location.hostname);
const DEPTHS = LOCAL ? { fast: 14, standard: 18, deep: 22 } : { fast: 12, standard: 14, deep: 18 };   // the browser engine is a small single-threaded build
export const ENGINE_NAME = LOCAL ? 'Stockfish 19' : 'Stockfish 19 (in your browser)';
const json = { 'Content-Type': 'application/json' };
const key = fen => fen.split(' ').slice(0, 4).join(' ');

// ---------- games ----------
async function chesscom(path) {
  const r = await fetch('https://api.chess.com/pub/' + path);
  if (!r.ok) throw new Error(r.status === 404 ? 'No such player' : `chess.com answered ${r.status}`);
  return r.json();
}
export async function games(user) {
  if (LOCAL) {
    const r = await fetch('/api/games?user=' + encodeURIComponent(user));
    const d = await r.json();
    if (!r.ok) throw new Error(d.error || 'Could not load games');
    return d;
  }
  const u = user.trim().toLowerCase();
  if (!/^[a-z0-9_-]{2,40}$/.test(u)) throw new Error('Bad username');
  const { archives = [] } = await chesscom(`player/${u}/games/archives`);
  const out = [];
  for (const a of archives.slice(-3).reverse()) {
    const m = a.match(/games\/(\d{4})\/(\d{2})$/);
    const { games: g = [] } = await chesscom(`player/${u}/games/${m[1]}/${m[2]}`);
    out.push(...g.filter(x => x.rules === 'chess' && x.pgn).reverse());
    if (out.length >= 60) break;
  }
  return out.slice(0, 60);
}

// ---------- the browser engine ----------
class WebEngine {
  constructor(multipv) {
    this.w = new Worker(new URL('./stockfish/stockfish-19-lite-single.js', import.meta.url));
    this.onLine = null;
    this.w.onmessage = e => this.onLine?.(String(e.data));
    this.w.postMessage('uci');
    this.w.postMessage(`setoption name MultiPV value ${multipv}`);
    this.ready = this.until(l => l === 'readyok', 'isready');
  }
  until(test, cmd) { return new Promise(res => { this.onLine = l => { if (test(l)) { this.onLine = null; res(l); } }; this.w.postMessage(cmd); }); }
  // { depth, lines: [{ cp|mate, pv }] } from the side to move's view (the same shape the Mac server sends)
  async analyse(fen, depth) {
    await this.ready;
    const lines = []; let reached = 0;
    await new Promise(res => {
      this.onLine = l => {
        if (l.startsWith('info') && l.includes(' pv ') && l.includes(' multipv ')) {
          const sc = l.match(/ score (cp|mate) (-?\d+)/);
          if (!sc || l.includes('bound')) return;
          const k = +l.match(/ multipv (\d+)/)[1] - 1, pv = l.split(' pv ')[1].split(' ');
          lines[k] = sc[1] === 'cp' ? { cp: +sc[2], pv } : { mate: +sc[2], pv };
          reached = Math.max(reached, +l.match(/ depth (\d+)/)[1]);
        } else if (l.startsWith('bestmove')) { this.onLine = null; res(); }
      };
      this.w.postMessage(`position fen ${fen}`); this.w.postMessage(`go depth ${depth}`);
    });
    return { depth: reached, lines: lines.filter(Boolean) };
  }
  async play(fen, elo) {
    await this.ready;
    const low = elo < 1320;
    this.w.postMessage(`setoption name UCI_LimitStrength value ${!low}`);
    if (low) this.w.postMessage(`setoption name Skill Level value ${Math.max(0, Math.round((elo - 400) / 920 * 5))}`);
    else { this.w.postMessage('setoption name Skill Level value 20'); this.w.postMessage(`setoption name UCI_Elo value ${Math.min(3190, elo)}`); }
    this.w.postMessage(`position fen ${fen}`);
    const l = await this.until(x => x.startsWith('bestmove'), `go movetime ${low ? 200 : elo < 2000 ? 500 : 1200}`);
    const m = l.split(' ')[1];
    return m && m !== '(none)' ? m : null;
  }
}
let pool = null, idle = [], waiting = [];
function engine() {
  if (!pool) { pool = Array.from({ length: Math.max(1, Math.min(4, (navigator.hardwareConcurrency || 2) - 1)) }, () => new WebEngine(2)); idle = [...pool]; }
  return idle.length ? Promise.resolve(idle.pop()) : new Promise(r => waiting.push(r));
}
const free = e => (waiting.length ? waiting.shift()(e) : idle.push(e));

// ---------- saved analysis (IndexedDB in the browser) ----------
let dbp = null;
const db = () => (dbp ||= new Promise((res, rej) => {
  const r = indexedDB.open('second-look', 1);
  r.onupgradeneeded = () => r.result.createObjectStore('pos');
  r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error);
}));
const tx = async (mode, fn) => { const d = await db(); return new Promise((res, rej) => { const t = d.transaction('pos', mode); const q = fn(t.objectStore('pos')); t.oncomplete = () => res(q?.result); t.onerror = () => rej(t.error); }); };
const getPos = k => tx('readonly', s => s.get(k)).catch(() => null);
const putPos = (k, v) => tx('readwrite', s => s.put(v, k)).catch(() => {});

async function analyseOne(fen, d) {
  const hit = await getPos(key(fen));
  if (hit && hit.d >= d) return hit;
  const e = await engine();
  try { const r = { d, ...(await e.analyse(fen, d)) }; await putPos(key(fen), r); return r; } finally { free(e); }
}

// Analyses fens; calls onRow({ i, depth, lines }) as each one finishes.
export async function analyze(fens, mode, onRow, signal) {
  if (LOCAL) {
    const r = await fetch('/api/analyze', { method: 'POST', signal, headers: json, body: JSON.stringify({ fens, mode }) });
    if (!r.ok) throw new Error((await r.json()).error);
    const reader = r.body.getReader(), dec = new TextDecoder();
    let buf = '';
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let k;
      while ((k = buf.indexOf('\n')) >= 0) { onRow(JSON.parse(buf.slice(0, k))); buf = buf.slice(k + 1); }
    }
    return;
  }
  const d = DEPTHS[mode] || DEPTHS.standard;
  await Promise.all(fens.map(async (fen, i) => {
    const r = await analyseOne(fen, d);
    if (signal?.aborted) throw new DOMException('aborted', 'AbortError');
    onRow({ i, depth: r.depth, lines: r.lines });
  }));
}

// Which games are fully analysed already: { url: true|false }
export async function saved(gamesFens, mode) {
  if (LOCAL) return (await fetch('/api/saved', { method: 'POST', headers: json, body: JSON.stringify({ games: gamesFens, mode }) })).json();
  const d = DEPTHS[mode] || DEPTHS.standard, out = {};
  for (const [id, fens] of Object.entries(gamesFens)) out[id] = (await Promise.all(fens.map(f => getPos(key(f))))).every(h => h && h.d >= d);
  return out;
}

// ---------- Coach ----------
let player = null;
export async function play(fen, elo) {
  if (LOCAL) return (await (await fetch('/api/play', { method: 'POST', headers: json, body: JSON.stringify({ fen, elo }) })).json()).move;
  return (player ||= new WebEngine(1)).play(fen, elo);
}

// ---------- Puzzles ----------
// Two sets, both static files: puzzles.json (made by Stockfish on the Mac from chess.com games, republished as it
// grows) and puzzles-lichess.json (a balanced sample of the Lichess puzzle database, rated by real players' results,
// about 1,000 at each 200-point level from 400 to 2800). The one closest to the wanted rating that you haven't seen wins.
let bank = null;
const set = f => fetch(new URL(f, import.meta.url)).then(r => (r.ok ? r.json() : [])).catch(() => []);
export async function puzzle(rating) {
  bank ||= Promise.all([set('./puzzles.json'), set('./puzzles-lichess.json')]).then(a => a.flat());
  const all = await bank;
  if (!all.length) return { pending: true };
  const seen = new Set(JSON.parse(localStorage.getItem('puzzlesSeen') || '[]'));
  let left = all.filter(p => !seen.has(p.id));
  if (!left.length) { seen.clear(); left = all; }   // every puzzle done: start the set again
  const p = left.reduce((a, b) => (Math.abs(b.rating - rating) < Math.abs(a.rating - rating) ? b : a));
  seen.add(p.id);
  localStorage.setItem('puzzlesSeen', JSON.stringify([...seen]));
  return { puzzle: p, ready: left.length - 1 };
}
