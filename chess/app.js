import { Chess } from './vendor/chess.js';
import * as api from './api.js';
import { coachSvg, MOOD } from './art.js';
import { buildReview, CLASSES, CLASS_ORDER, formatScore, winPct, judgeRetry } from './review.js';
import { playSound } from './board.js';
import { openPuzzles, openCoach } from './play.js';

const $ = id => document.getElementById(id);
const NOTABLE = new Set(['brilliant', 'great', 'inaccuracy', 'mistake', 'miss', 'blunder']);
const LIST_ICONS = new Set([...NOTABLE, 'book']);
const RETRYABLE = new Set(['mistake', 'blunder', 'miss']);

const S = {
  game: null, results: [], review: null, cur: 0, flipped: false, me: 'w', meta: {},
  tab: 'report', variation: null, retry: null, sel: null, user: '',
};

// ---------------- Home ----------------
$('user').value = localStorage.getItem('user') || '';
$('mode').value = localStorage.getItem('mode') || 'standard';
$('mode').onchange = () => localStorage.setItem('mode', $('mode').value);

$('userForm').onsubmit = async e => {
  e.preventDefault();
  const user = $('user').value.trim();
  localStorage.setItem('user', user);
  S.user = user.toLowerCase();
  const box = $('games');
  box.innerHTML = '<div class="empty">Loading games…</div>';
  try {
    const games = await api.games(user);
    if (!games.length) { box.innerHTML = '<div class="empty">No recent standard chess games found.</div>'; return; }
    box.innerHTML = '';
    for (const g of games) box.append(gameRow(g));
    lastGames = games;
    markSaved(games);
  } catch (err) {
    box.innerHTML = `<div class="empty err">${esc(err.message)}. Check the username and try again.</div>`;
  }
};
if ($('user').value) $('userForm').requestSubmit();

const DRAWS = new Set(['agreed', 'repetition', 'stalemate', 'insufficient', '50move', 'timevsinsufficient']);
const TC_ICON = {
  bullet: '<svg viewBox="0 0 24 24"><path d="M6 15.5 15.5 6a4 4 0 0 1 5.6 5.6L11.6 21a1.5 1.5 0 0 1-2.1 0L6 17.6a1.5 1.5 0 0 1 0-2.1z" fill="#c9a34b"/><path d="M4 20l2.5-2.5" stroke="#c9a34b" stroke-width="2" stroke-linecap="round"/></svg>',
  blitz: '<svg viewBox="0 0 24 24"><path d="M13.5 2 5 13.5h6L9.5 22 19 10h-6.2z" fill="#f2c94c"/></svg>',
  rapid: '<svg viewBox="0 0 24 24"><circle cx="12" cy="13.5" r="7.5" fill="none" stroke="#81b64c" stroke-width="2.4"/><path d="M12 9.5v4.2l2.6 1.6M9.5 3h5" stroke="#81b64c" stroke-width="2.4" stroke-linecap="round" fill="none"/></svg>',
  daily: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4.5" fill="#f5a623"/><g stroke="#f5a623" stroke-width="2" stroke-linecap="round"><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8"/></g></svg>',
};
function gameRow(g) {
  const meWhite = g.white.username.toLowerCase() === S.user;
  const mine = meWhite ? g.white : g.black;
  const res = mine.result === 'win' ? 'win' : DRAWS.has(mine.result) ? 'draw' : 'loss';
  const score = c => (DRAWS.has(g.white.result) ? '½' : (c === 'w' ? g.white : g.black).result === 'win' ? '1' : '0');
  const moves = Math.max(0, ...[...g.pgn.matchAll(/\s(\d+)\.\s/g)].map(m => +m[1]));
  const ours = JSON.parse(localStorage.getItem('acc:' + g.url) || 'null');
  const acc = c => (ours ? ours[c].toFixed(1) : g.accuracies ? g.accuracies[c === 'w' ? 'white' : 'black'].toFixed(1) : '');
  const who = (p, c) => `<div class="pl ${p.username.toLowerCase() === S.user ? 'me' : ''}"><i class="sw ${c}"></i>${esc(p.username)} <span class="rt">(${p.rating})</span></div>`;
  const resIcon = { win: '+', loss: '−', draw: '=' }[res];
  const d = new Date(g.end_time * 1000);
  const row = document.createElement('div');
  row.className = 'tr';
  row.dataset.url = g.url;
  row.tabIndex = 0;
  row.innerHTML = `<span class="tc" title="${esc(g.time_class)}">${TC_ICON[g.time_class] || ''}</span>
    <span>${who(g.white, 'w')}${who(g.black, 'b')}</span>
    <span class="score"><span><b>${score('w')}</b><b>${score('b')}</b></span><i class="ri ${res}">${resIcon}</i></span>
    <span class="acc2"><b>${acc('w')}</b><b>${acc('b')}</b></span>
    <span class="num">${moves}</span>
    <span class="date">${d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })}</span>
    <span><button class="ghost small">Review</button></span>`;
  const open = () => openGame(g.pgn, { accuracies: g.accuracies, url: g.url });
  row.onclick = open;
  row.onkeydown = e => { if (e.key === 'Enter') open(); };
  return row;
}

// Ask the server which listed games are already fully analysed, and label them.
async function markSaved(games) {
  const payload = {};
  for (const g of games) {
    try {
      const c = new Chess(); c.loadPgn(g.pgn);
      const h = c.history({ verbose: true });
      payload[g.url] = [h.length ? h[0].before : c.fen(), ...h.map(m => m.after)];
    } catch {}
  }
  const done = await api.saved(payload, $('mode').value);
  document.querySelectorAll('.tr[data-url]').forEach(row => {
    const ok = done[row.dataset.url];
    row.classList.toggle('saved', !!ok);
    row.querySelector('.ghost').textContent = ok ? 'View' : 'Review';
  });
}
$('mode').addEventListener('change', () => { if (lastGames) markSaved(lastGames); });
let lastGames = null;

$('pgnToggle').onclick = () => { $('pgnBox').hidden = !$('pgnBox').hidden; if (!$('pgnBox').hidden) $('pgn').focus(); };
$('pgnBtn').onclick = () => {
  const pgn = $('pgn').value.trim();
  if (pgn) openGame(pgn, {});
};

// ---------------- Load + analyse ----------------
async function openGame(pgn, meta) {
  const g = new Chess();
  try { g.loadPgn(pgn); } catch (e) { alert('That PGN could not be read: ' + e.message); return; }
  const headers = g.getHeaders();
  const plies = g.history({ verbose: true });
  const fens = [plies.length ? plies[0].before : g.fen(), ...plies.map(p => p.after)];
  const comments = new Map(g.getComments().map(c => [c.fen, c.comment]));
  const clocks = plies.map(p => (comments.get(p.after) || '').match(/%clk ([\d:.]+)/)?.[1]?.replace(/^0:(?=\d)/, '').replace(/^0(?=\d:)/, '') || null);
  const opening = (headers.Opening || decodeURIComponent((headers.ECOUrl || '').split('/').pop() || '').replace(/-/g, ' '))
    .split(/\.\.\.|\s\d+\./)[0].replace(/\s+\d+$/, '').trim();
  S.game = { plies, fens, headers, clocks, opening };
  S.meta = meta;
  S.results = new Array(fens.length);
  S.review = null; S.variation = null; S.retry = null; S.sel = null; S.cur = 0;
  const u = S.user;
  S.me = u && (headers.Black || '').toLowerCase() === u ? 'b' : 'w';
  S.flipped = S.me === 'b';
  showView('review');
  setTab('report');
  renderAll();

  const ac = new AbortController();
  S.abort?.abort(); S.abort = ac;
  $('progress').hidden = false;
  let done = 0;
  try {
    await api.analyze(fens, $('mode').value, row => {
      if (S.abort !== ac) return;
      S.results[row.i] = row; done++;
      $('progFill').style.width = (100 * done / fens.length) + '%';
      $('progTxt').textContent = `Analyzing ${done}/${fens.length}`;
      renderEval();
    }, ac.signal);
  } catch (e) {
    if (e.name === 'AbortError') return;
    $('progTxt').textContent = 'Analysis failed: ' + e.message;
    return;
  }
  if (S.abort !== ac) return;
  S.review = buildReview(S.game, S.results, await loadBook());
  if (S.review.opening) S.game.opening = S.review.opening;
  if (meta.url && S.review.players.w.accuracy != null) {
    localStorage.setItem('acc:' + meta.url, JSON.stringify({ w: S.review.players.w.accuracy, b: S.review.players.b.accuracy }));
  }
  $('progress').hidden = true;
  $('startBar').hidden = S.tab !== 'report';
  renderAll();
}

// ---------------- Settings + side menu ----------------
const PIECE_SETS = ['staunty', 'tatiana', 'gioco', 'fresca', 'cardinal', 'maestro', 'california', 'kosal', 'chessnut', 'mpchess', 'cburnett'];
let pieceSet = PIECE_SETS.includes(localStorage.getItem('pieces')) ? localStorage.getItem('pieces') : 'staunty';

function renderSettings() {
  $('setPieces').innerHTML = PIECE_SETS.map(n => `<button class="setOpt ${n === pieceSet ? 'on' : ''}" data-set="${n}" title="${n}">
    <img src="./pieces/${n}/wN.svg" alt=""><img src="./pieces/${n}/bK.svg" alt=""><span>${n}</span></button>`).join('');
  $('setPieces').querySelectorAll('[data-set]').forEach(b => (b.onclick = () => {
    pieceSet = b.dataset.set; localStorage.setItem('pieces', pieceSet);
    renderSettings(); if (S.game) renderBoard(); dispatchEvent(new Event('pieces'));
  }));
  $('setSound').checked = soundOn;
}
$('navSettings').onclick = e => { e.stopPropagation(); $('settings').hidden = !$('settings').hidden; if (!$('settings').hidden) renderSettings(); };
$('settings').onclick = e => e.stopPropagation();
document.addEventListener('click', () => { $('settings').hidden = true; });
$('setSound').onchange = () => { soundOn = $('setSound').checked; localStorage.setItem('sound', soundOn ? 'on' : 'off'); $('snd').textContent = soundOn ? '🔊' : '🔇'; };
const applyCollapse = () => document.body.classList.toggle('collapsed', localStorage.getItem('collapsed') === '1');
$('navCollapse').onclick = () => { localStorage.setItem('collapsed', localStorage.getItem('collapsed') === '1' ? '0' : '1'); applyCollapse(); };
applyCollapse();

let bookPromise = null;
function loadBook() { return (bookPromise ||= fetch('./book.json').then(r => r.json()).catch(() => ({}))); }

// ---------------- Rendering ----------------
function renderAll() { renderBoard(); renderPlayers(); renderEval(); renderTab(); }

function shown() {
  if (S.retry) return { fen: S.retry.tryFen || S.game.fens[S.retry.mv.i], last: S.retry.tryMove };
  if (S.variation) { const v = S.variation.line[S.variation.k]; return { fen: v.fen, last: { from: v.uci.slice(0, 2), to: v.uci.slice(2, 4) } }; }
  const m = S.game.plies[S.cur - 1];
  return { fen: S.game.fens[S.cur], last: m };
}

function sqXY(sq) {
  const f = sq.charCodeAt(0) - 97, r = +sq[1];
  return S.flipped ? [7 - f + .5, r - 1 + .5] : [f + .5, 8 - r + .5];
}

function renderBoard() {
  const { fen, last } = shown();
  const g = new Chess(fen);
  const board = $('board');
  board.innerHTML = '';
  // On the main line, colour the move's squares with its label colour.
  const tint = !S.retry && !S.variation && S.review && S.cur > 0 ? CLASSES[S.review.moves[S.cur - 1].cls].color : null;
  const targets = S.sel ? new Set(g.moves({ square: S.sel, verbose: true }).map(m => m.to)) : new Set();
  for (let row = 0; row < 8; row++) for (let col = 0; col < 8; col++) {
    const f = S.flipped ? 7 - col : col, r = S.flipped ? row + 1 : 8 - row;
    const sq = 'abcdefgh'[f] + r;
    const d = document.createElement('div');
    d.className = 'sq ' + ((f + r) % 2 ? 'd' : 'l');
    if (last && (sq === last.from || sq === last.to)) {
      d.classList.add('hl');
      if (tint) { d.classList.add('tint'); d.style.setProperty('--tint', tint); }
    }
    if (sq === S.sel) d.classList.add('sel');
    if (targets.has(sq)) d.classList.add('dot');
    if (col === 0) d.insertAdjacentHTML('beforeend', `<span class="coord r">${r}</span>`);
    if (row === 7) d.insertAdjacentHTML('beforeend', `<span class="coord f">${'abcdefgh'[f]}</span>`);
    const p = g.get(sq);
    if (p) d.insertAdjacentHTML('beforeend', `<img class="pc" src="./pieces/${pieceSet}/${p.color}${p.type.toUpperCase()}.svg" alt="" draggable="false">`);
    d.onclick = () => clickSquare(sq);
    board.append(d);
  }

  // Badge + best-move arrow for the move just played on the main line.
  const arrows = [];
  if (!S.retry && !S.variation && S.review && S.cur > 0) {
    const mv = S.review.moves[S.cur - 1];
    const c = CLASSES[mv.cls];
    const cell = board.children[squareIndex(mv.m.to)];
    cell.insertAdjacentHTML('beforeend', `<span class="badge" style="--c:${c.color}">${c.sym}</span>`);
    if (!mv.isBest && mv.cls !== 'book' && mv.lines[0]) arrows.push([mv.lines[0].pv[0], '#81b64c']);
  }
  if (S.retry?.reveal) arrows.push([S.retry.mv.lines[0].pv[0], '#81b64c']);
  $('arrows').innerHTML = arrows.map(([u, col]) => arrow(u.slice(0, 2), u.slice(2, 4), col)).join('');
  if (S.anim) { animateMove(S.anim); S.anim = null; }
}

function squareIndex(sq) {
  const f = sq.charCodeAt(0) - 97, r = +sq[1];
  const row = S.flipped ? r - 1 : 8 - r, col = S.flipped ? 7 - f : f;
  return row * 8 + col;
}

function arrow(from, to, color) {
  const [x1, y1] = sqXY(from), [x2, y2] = sqXY(to);
  const len = Math.hypot(x2 - x1, y2 - y1), ux = (x2 - x1) / len, uy = (y2 - y1) / len;
  const hx = x2 - ux * .38, hy = y2 - uy * .38, px = -uy * .2, py = ux * .2;
  return `<g opacity=".82" fill="${color}" stroke="${color}">
    <line x1="${x1}" y1="${y1}" x2="${hx}" y2="${hy}" stroke-width=".16" stroke-linecap="round"/>
    <polygon points="${x2 - ux * .08},${y2 - uy * .08} ${hx + px * 1.6},${hy + py * 1.6} ${hx - px * 1.6},${hy - py * 1.6}" stroke="none"/></g>`;
}

function renderPlayers() {
  const h = S.game.headers;
  const info = c => {
    const name = c === 'w' ? h.White : h.Black, elo = c === 'w' ? h.WhiteElo : h.BlackElo;
    let clock = null;
    for (let k = Math.min(S.cur, S.game.plies.length) - 1; k >= 0; k--) if (S.game.plies[k].color === c) { clock = S.game.clocks[k]; break; }
    const toMove = S.game.fens[S.cur].split(' ')[1] === c;
    return `<span class="avatar ${c}">${esc((name || '?')[0].toUpperCase())}</span><span class="pname">${esc(name || (c === 'w' ? 'White' : 'Black'))}</span><span class="elo">${elo ? '(' + esc(elo) + ')' : ''}</span>${clock ? `<span class="clock ${c} ${toMove ? 'active' : ''}">${esc(clock)}</span>` : ''}`;
  };
  $('pTop').innerHTML = info(S.flipped ? 'w' : 'b');
  $('pBottom').innerHTML = info(S.flipped ? 'b' : 'w');
}

// White-view score at the shown position (falls back to raw results while analysing).
function scoreNow() {
  if (S.variation) return S.variation.score;
  const i = S.retry ? S.retry.mv.i : S.cur;
  if (S.review) return S.review.whiteScore[i];
  const l = S.results[i]?.lines?.[0];
  if (!l) return null;
  const s = l.mate != null ? { mate: l.mate } : { cp: l.cp };
  return S.game.fens[i].split(' ')[1] === 'w' ? s : (s.mate != null ? { mate: -s.mate } : { cp: -s.cp });
}

function renderEval() {
  const s = scoreNow();
  const w = !s ? 50 : s.mate != null ? (s.mate > 0 ? 100 : s.mate < 0 ? 0 : (S.game.fens[S.cur].split(' ')[1] === 'w' ? 0 : 100)) : winPct(s.cp);
  const fill = $('evalFill');
  fill.style.height = w + '%';
  fill.style.top = S.flipped ? '0' : ''; fill.style.bottom = S.flipped ? '' : '0';
  const txt = $('evalTxt');
  txt.textContent = s ? formatScore(s).replace('+', '') : '';
  const whiteAhead = w >= 50;
  const atBottom = whiteAhead !== S.flipped;
  txt.style.top = atBottom ? '' : '4px'; txt.style.bottom = atBottom ? '4px' : '';
  txt.style.color = whiteAhead ? '#222' : '#eee';
}

// ---------------- Tabs ----------------
document.querySelectorAll('.tabs button').forEach(b => (b.onclick = () => setTab(b.dataset.tab)));
function setTab(t) {
  S.tab = t;
  document.querySelectorAll('.tabs button').forEach(b => b.classList.toggle('on', b.dataset.tab === t));
  for (const id of ['report', 'moves', 'retry']) $('tab-' + id).hidden = id !== t;
  $('startBar').hidden = t !== 'report' || !S.review;
  S.variation = null; S.sel = null;
  if (t === 'retry') startRetry(0); else S.retry = null;
  if (S.game) renderAll();
}
function renderTab() {
  if (S.tab === 'report') renderReport();
  else if (S.tab === 'moves') renderMoves();
  else renderRetry();
}

function verdict(cls) {
  const l = CLASSES[cls].label.toLowerCase();
  if (cls === 'best') return 'best';
  if (cls === 'book') return 'a book move';
  if (['great', 'excellent', 'good', 'brilliant'].includes(cls)) return l === 'great' ? 'a great move' : l;
  if (cls === 'forced') return 'forced';
  return (/^[aeiou]/.test(l) ? 'an ' : 'a ') + l;
}
function mini(cls) { const c = CLASSES[cls]; return `<span class="mini" style="--c:${c.color}" title="${c.label}">${c.sym}</span>`; }
function moveLabel(i) {
  const p = S.game.plies[i];
  const no = +S.game.fens[i].split(' ')[5];
  return `${no}${p.color === 'w' ? '.' : '...'} ${p.san}`;
}

function renderReport() {
  const el = $('tab-report');
  const R = S.review, h = S.game.headers;
  if (!R) {
    el.innerHTML = coachBubble('Analyzing your game…', `Stockfish is checking every move. You can step through the game while you wait.${S.game.opening ? `<br><br>Opening: <b>${esc(S.game.opening)}</b>` : ''}`);
    return;
  }
  const W = R.players.w, B = R.players.b;
  const name = c => esc((c === 'w' ? h.White : h.Black) || (c === 'w' ? 'White' : 'Black'));
  const theirs = c => S.meta.accuracies?.[c === 'w' ? 'white' : 'black'];
  const fmt = v => (v == null ? '–' : v.toFixed(1));
  const counts = CLASS_ORDER.map(k => {
    const a = W.counts[k], b = B.counts[k];
    return `<tr class="${a + b ? '' : 'zero'}"><td class="lab">${CLASSES[k].label}</td><td class="n" style="color:${a ? CLASSES[k].color : ''}">${a}</td><td class="ic">${mini(k)}</td><td class="n" style="color:${b ? CLASSES[k].color : ''}">${b}</td></tr>`;
  }).join('');
  const ph = v => (v == null ? '–' : Math.round(v));
  const phases = ['opening', 'middlegame', 'endgame'].map(k =>
    `<tr><td class="lab">${k[0].toUpperCase() + k.slice(1)}</td><td><span class="pill">${ph(W.phase[k])}</span></td><td></td><td><span class="pill">${ph(B.phase[k])}</span></td></tr>`).join('');
  const moments = R.keyMoments.map(km => {
    const mv = R.moves[km.i];
    return `<button class="moment" data-go="${km.i + 1}">${mini(mv.cls)} <span>${esc(moveLabel(km.i))}</span>
      <small>${formatScore(R.whiteScore[km.i])} → ${formatScore(R.whiteScore[km.i + 1])}</small></button>`;
  }).join('') || '<p class="muted">No big swings. A clean game.</p>';
  el.innerHTML = `
    ${coachBubble(summaryTitle(), summaryText(), summaryMood())}
    <svg id="rgraph" class="graph" preserveAspectRatio="none"></svg>
    <table class="accTable">
      <tr><td class="lab">Players</td>
        <td><div class="avatar w">${name('w')[0]}</div><div class="pname">${name('w')}</div></td>
        <td><div class="avatar b">${name('b')[0]}</div><div class="pname">${name('b')}</div></td></tr>
      <tr><td class="lab">Accuracy</td>
        <td><span class="accBox w">${fmt(W.accuracy)}</span>${theirs('w') != null ? `<div class="cmp">chess.com: ${theirs('w').toFixed(1)}</div>` : ''}</td>
        <td><span class="accBox b">${fmt(B.accuracy)}</span>${theirs('b') != null ? `<div class="cmp">chess.com: ${theirs('b').toFixed(1)}</div>` : ''}</td></tr>
    </table>
    <div class="divider"></div>
    <table class="counts">${counts}</table>
    <div class="divider"></div>
    <table class="accTable">
      <tr><td class="lab">Game Rating</td><td><span class="rateBox">${W.rating ?? '–'}</span></td><td><span class="rateBox">${B.rating ?? '–'}</span></td></tr>
    </table>
    <table class="phase">${phases}</table>
    <h3>Key moments</h3>${moments}
    <p class="engineNote">${api.ENGINE_NAME}, depth ${R.depth}. Game rating is an estimate from average centipawn loss.${S.game.opening ? ` Opening: ${esc(S.game.opening)}.` : ''}</p>`;
  renderGraph($('rgraph'));
  el.querySelectorAll('[data-go]').forEach(b => (b.onclick = () => { setTab('moves'); go(+b.dataset.go); }));
}

function coachBubble(title, body, mood = 'neutral') {
  return `<div class="coachRow"><div class="coachAvatar">${coachSvg(mood)}</div>
    <div class="bubble"><div class="head">${title}</div><p>${body}</p></div></div>`;
}

// A short written verdict from the reviewed player's point of view.
function summaryTitle() {
  const r = S.game.headers.Result;
  const won = (r === '1-0' && S.me === 'w') || (r === '0-1' && S.me === 'b');
  const lost = (r === '1-0' && S.me === 'b') || (r === '0-1' && S.me === 'w');
  const acc = S.review.players[S.me].accuracy ?? 0;
  if (won) return acc >= 90 ? 'A great win!' : acc >= 75 ? 'A solid win.' : 'You got the win.';
  if (lost) return acc >= 85 ? 'A tough loss.' : 'Lessons to learn here.';
  return r === '1/2-1/2' ? 'A hard-fought draw.' : 'Game summary';
}
function summaryMood() {
  const acc = S.review.players[S.me].accuracy ?? 0;
  return acc >= 90 ? 'excited' : acc >= 75 ? 'happy' : acc >= 60 ? 'hmm' : 'worried';
}
function summaryText() {
  const R = S.review, P = R.players[S.me];
  const parts = [`You played with <b>${P.accuracy.toFixed(1)}%</b> accuracy, around <b>${P.rating}</b> strength.`];
  const phases = Object.entries(P.phase).filter(([, v]) => v != null).sort((a, b) => b[1] - a[1]);
  if (phases.length > 1) parts.push(`Your ${phases[0][0]} was your strongest phase; the ${phases.at(-1)[0]} cost you the most.`);
  const mine = R.moves.filter(m => m.color === S.me);
  const worst = mine.reduce((a, m) => (m.loss > (a?.loss ?? 0) ? m : a), null);
  const shine = mine.find(m => m.cls === 'brilliant') || mine.find(m => m.cls === 'great');
  if (shine) parts.push(`Highlight: <b>${esc(moveLabel(shine.i))}</b> was ${CLASSES[shine.cls].label.toLowerCase()}.`);
  if (worst && worst.loss >= 10) parts.push(`The turning point was <b>${esc(moveLabel(worst.i))}</b>. ${esc(worst.note.text.split(/(?<=\.)\s/)[0])}`);
  else parts.push('No serious mistakes. Nicely done.');
  return parts.join(' ');
}

function renderMoves() {
  const R = S.review, coach = $('coach');
  if (S.cur === 0) {
    coach.innerHTML = `<div class="head">Starting position</div><p>${S.game.opening ? 'Opening: ' + esc(S.game.opening) : 'Step forward to review each move.'}</p>`;
  } else if (!R) {
    coach.innerHTML = `<div class="head">${esc(moveLabel(S.cur - 1))}</div><p class="muted">Analysis in progress…</p>`;
  } else {
    const mv = R.moves[S.cur - 1], c = CLASSES[mv.cls];
    const lineBtns = (label, line, startIdx, kind) => line.length
      ? `<div class="line"><span class="lbl">${label}</span>${line.map((x, k) =>
        `<button data-line="${kind}" data-k="${k}" class="${S.variation?.kind === kind && S.variation.k === k ? 'on' : ''}">${esc(x.san)}</button>`).join('')}</div>` : '';
    const bad = ['inaccuracy', 'mistake', 'miss', 'blunder'].includes(mv.cls);
    coach.innerHTML = `<div class="head">${mini(mv.cls)} ${esc(mv.m.san)} is ${verdict(mv.cls)}
      <span class="ev ${evSide(R.whiteScore[S.cur])}">${formatScore(R.whiteScore[S.cur])}</span></div>
      <p>${esc(mv.note.text)}</p>
      ${!mv.isBest ? lineBtns('Best line', mv.note.bestLine, S.cur - 1, 'best') : ''}
      ${bad ? lineBtns('Their reply', mv.note.replyLine, S.cur, 'reply') : ''}
      ${S.variation ? `<div class="varBanner">Viewing an engine line. <button id="exitVar">Back to the game</button></div>` : ''}`;
    coach.querySelectorAll('[data-line]').forEach(b => (b.onclick = () => {
      const kind = b.dataset.line;
      const line = kind === 'best' ? mv.note.bestLine : mv.note.replyLine;
      const base = kind === 'best' ? S.cur - 1 : S.cur;
      const ln = kind === 'best' ? mv.lines[0] : R.moves[S.cur]?.lines?.[0];
      const turn = S.game.fens[base].split(' ')[1];
      const score = ln ? (turn === 'w' ? ln : (ln.mate != null ? { mate: -ln.mate } : { cp: -ln.cp })) : null;
      const k = +b.dataset.k, x = line[k];
      const prevK = S.variation?.kind === kind ? S.variation.k : -1;
      if (k === prevK + 1) S.anim = { from: x.uci.slice(0, 2), to: x.uci.slice(2, 4), san: x.san };
      S.variation = { kind, line, k, score };
      renderAll();
    }));
    $('exitVar')?.addEventListener('click', () => { S.variation = null; renderAll(); });
  }
  $('coachFace').innerHTML = coachSvg(R && S.cur > 0 ? MOOD[R.moves[S.cur - 1].cls] : 'neutral');
  renderCoachActions();
  renderGraph($('graph'));
  renderMoveList();
}

function evSide(s) { return (s.mate != null ? s.mate > 0 || (s.mate === 0 && S.game.fens[S.cur].split(' ')[1] === 'b') : s.cp >= 0) ? 'pos' : 'neg'; }

function renderCoachActions() {
  const el = $('coachActions'), R = S.review;
  const mv = R && S.cur > 0 ? R.moves[S.cur - 1] : null;
  const atEnd = S.cur >= S.game.plies.length && !S.variation;
  const btns = [];
  if (S.variation) btns.push('<button class="ghost" data-act="back">Back to game</button>');
  else if (mv && !mv.isBest && mv.note.bestLine.length) btns.push(`<button class="ghost" data-act="best">★ Best</button>`);
  if (mv && !S.variation && mv.color === S.me && RETRYABLE.has(mv.cls)) btns.push('<button class="ghost" data-act="retry">↻ Retry</button>');
  btns.push(`<button class="primary" data-act="next" ${atEnd ? 'disabled' : ''}>${S.cur === 0 ? 'Start' : 'Next'} ›</button>`);
  el.innerHTML = btns.join('');
  el.querySelectorAll('[data-act]').forEach(b => (b.onclick = () => {
    const a = b.dataset.act;
    if (a === 'next') step(1);
    else if (a === 'back') { S.variation = null; renderAll(); }
    else if (a === 'best') coachLine('best', 0);
    else if (a === 'retry') { const idx = retryList().indexOf(mv); setTab('retry'); startRetry(idx); renderAll(); }
  }));
}
function coachLine(kind, k) { document.querySelector(`#coach [data-line="${kind}"][data-k="${k}"]`)?.click(); }

function renderGraph(svg) {
  const R = S.review;
  const n = S.game.plies.length || 1;
  svg.setAttribute('viewBox', `0 0 ${n} 100`);
  if (!R) { svg.innerHTML = ''; return; }
  const pts = R.whiteWin.map((w, i) => `${i},${(100 - w).toFixed(2)}`).join(' ');
  const marks = R.moves.filter(m => NOTABLE.has(m.cls)).map(m =>
    `<line x1="${m.i + 1}" x2="${m.i + 1}" y1="0" y2="100" stroke="${CLASSES[m.cls].color}" stroke-width="2" vector-effect="non-scaling-stroke" opacity=".7"/>`).join('');
  svg.innerHTML = `<polygon points="0,100 ${pts} ${n},100" fill="#fff"/>
    <line x1="0" x2="${n}" y1="50" y2="50" stroke="#8b8987" stroke-width="1" vector-effect="non-scaling-stroke" opacity=".6"/>
    ${marks}
    <line x1="${S.cur}" x2="${S.cur}" y1="0" y2="100" stroke="#81b64c" stroke-width="2" vector-effect="non-scaling-stroke"/>`;
  svg.onclick = e => {
    const r = svg.getBoundingClientRect();
    go(Math.round((e.clientX - r.left) / r.width * n));
  };
}

function renderMoveList() {
  const el = $('movelist'), P = S.game.plies, R = S.review;
  let html = '';
  for (let i = 0; i < P.length; i++) {
    const no = +S.game.fens[i].split(' ')[5];
    const st = no % 2 ? '' : ' stripe';
    if (P[i].color === 'w' || i === 0) html += `<span class="no${st}">${no}.</span>`;
    if (i === 0 && P[0].color === 'b') html += `<span class="${st}"></span>`;
    const cls = R?.moves[i].cls;
    html += `<button data-go="${i + 1}" class="${S.cur === i + 1 ? 'cur' : ''}${st}">${cls && LIST_ICONS.has(cls) ? mini(cls) : ''}<span class="san">${esc(P[i].san)}</span></button>`;
    if (i === P.length - 1 && P[i].color === 'w') html += `<span class="${st}"></span>`;
  }
  el.innerHTML = html;
  el.querySelectorAll('[data-go]').forEach(b => (b.onclick = () => go(+b.dataset.go)));
  el.querySelector('.cur')?.scrollIntoView({ block: 'nearest' });
}

// ---------------- Retry mistakes ----------------
function retryList() { return S.review ? S.review.moves.filter(m => m.color === S.me && RETRYABLE.has(m.cls)) : []; }
function startRetry(idx) {
  const list = retryList();
  S.sel = null;
  if (!list.length) { S.retry = null; return; }
  idx = ((idx % list.length) + list.length) % list.length;
  S.retry = { idx, mv: list[idx], tryFen: null, tryMove: null, result: null, reveal: false };
  S.flipped = S.me === 'b';
}
function renderRetry() {
  const el = $('tab-retry');
  if (!S.review) { el.innerHTML = '<p class="muted">Available once analysis finishes.</p>'; return; }
  const list = retryList();
  if (!list.length || !S.retry) { el.innerHTML = '<p>No mistakes to retry in this game. Nicely played!</p>'; return; }
  const { mv, idx, result, reveal } = S.retry;
  const side = mv.color === 'w' ? 'White' : 'Black';
  const best = mv.note.bestLine[0]?.san;
  el.innerHTML = `<div class="retry">
    <p class="muted">Mistake ${idx + 1} of ${list.length} · move ${esc(moveLabel(mv.i).split(' ')[0])}</p>
    <p><b>Find a better move for ${side}.</b> In the game you played ${esc(mv.m.san)} ${mini(mv.cls)}.</p>
    ${result ? `<div class="result ${result.ok ? 'ok' : 'no'}">${esc(result.text)}</div>` : '<p class="muted">Click a piece, then click where it should go.</p>'}
    ${reveal ? `<div class="result">Best was <b>${esc(best)}</b>: ${esc(mv.note.bestLine.map(x => x.san).join(' '))}</div>` : ''}
    <div class="btns">
      ${result && !result.ok ? '<button class="ghost" id="rAgain">Try again</button>' : ''}
      ${!reveal ? '<button class="ghost" id="rShow">Show answer</button>' : ''}
      <button class="primary" id="rNext">${idx + 1 < list.length ? 'Next mistake' : 'Start over'}</button>
    </div></div>`;
  $('rAgain')?.addEventListener('click', () => { Object.assign(S.retry, { tryFen: null, tryMove: null, result: null }); renderAll(); });
  $('rShow')?.addEventListener('click', () => { Object.assign(S.retry, { tryFen: null, tryMove: null, reveal: true }); renderAll(); });
  $('rNext').onclick = () => { startRetry(idx + 1); renderAll(); };
}

function clickSquare(sq) {
  if (!S.retry || S.retry.result?.ok) return;
  const fen = S.game.fens[S.retry.mv.i];
  const g = new Chess(fen);
  if (S.retry.tryFen) return;
  const p = g.get(sq);
  if (S.sel && S.sel !== sq) {
    const m = g.moves({ square: S.sel, verbose: true }).find(x => x.to === sq);
    if (m) {
      const uci = m.from + m.to + (m.promotion ? 'q' : '');
      const moved = g.move({ from: m.from, to: m.to, promotion: 'q' });
      const j = judgeRetry(S.retry.mv, uci);
      const text = j.ok ? (j.top ? `Correct! ${moved.san} is the best move.` : `Good find! ${moved.san} is a strong move too.`)
        : uci === S.retry.mv.played ? `${moved.san} is what you played in the game. Try something else.`
        : `${moved.san} isn't it. Look for something stronger.`;
      Object.assign(S.retry, { tryFen: moved.after, tryMove: moved, result: { ok: j.ok, text } });
      S.sel = null;
      S.anim = moved;
      renderAll();
      return;
    }
  }
  S.sel = p && p.color === g.turn() && S.sel !== sq ? sq : null;
  renderBoard();
}

// ---------------- Motion + sound ----------------
// Slide the moved piece (and the rook when castling) from its old square.
function animateMove(m) {
  const slide = (from, to) => {
    const img = $('board').children[squareIndex(to)]?.querySelector('.pc');
    if (!img) return;
    const [x1, y1] = sqXY(from), [x2, y2] = sqXY(to);
    img.style.transition = 'none';
    img.style.transform = `translate(${(x1 - x2) * 100}%, ${(y1 - y2) * 100}%)`;
    img.style.zIndex = 6;
    img.getBoundingClientRect();
    img.style.transition = 'transform 140ms ease-out';
    img.style.transform = '';
  };
  slide(m.from, m.to);
  const r = m.to[1];
  if (m.flags?.includes('k')) slide('h' + r, 'f' + r);
  if (m.flags?.includes('q')) slide('a' + r, 'd' + r);
  playSound(/[+#]/.test(m.san) ? 'check' : (m.captured || m.san?.includes('x')) ? 'capture' : 'move');
}

let soundOn = localStorage.getItem('sound') !== 'off';

// ---------------- Navigation ----------------
function go(i) {
  if (!S.game) return;
  if (S.tab === 'retry') return;
  if (S.tab === 'report') setTab('moves');
  S.variation = null;
  const next = Math.max(0, Math.min(S.game.plies.length, i));
  if (next === S.cur + 1) S.anim = S.game.plies[S.cur];
  S.cur = next;
  renderAll();
}
function step(d) {
  if (S.variation) {
    const k = S.variation.k + d;
    if (k < 0) S.variation = null;
    else {
      const nk = Math.min(k, S.variation.line.length - 1);
      if (nk === S.variation.k + 1) { const v = S.variation.line[nk]; S.anim = { from: v.uci.slice(0, 2), to: v.uci.slice(2, 4), san: v.san }; }
      S.variation.k = nk;
    }
    return renderAll();
  }
  go(S.cur + d);
}
$('first').onclick = () => go(0);
$('prev').onclick = () => step(-1);
$('next').onclick = () => step(1);
$('last').onclick = () => go(Infinity);
$('flip').onclick = () => { S.flipped = !S.flipped; renderAll(); };
$('snd').textContent = soundOn ? '🔊' : '🔇';
$('snd').onclick = () => { soundOn = !soundOn; localStorage.setItem('sound', soundOn ? 'on' : 'off'); $('snd').textContent = soundOn ? '🔊' : '🔇'; };
$('startReview').onclick = () => { setTab('moves'); go(1); };
// Leaving a game keeps its analysis running on the server (it is saved either way).
const VIEWS = { home: 'navGames', review: 'navReview', puzzles: 'navPuzzles', coachPage: 'navCoach' };
function showView(v) {
  for (const [id, nav] of Object.entries(VIEWS)) { $(id).hidden = v !== id; $(nav).classList.toggle('on', v === id); }
  $('navReview').disabled = !S.game;
  if (v === 'puzzles') openPuzzles();
  if (v === 'coachPage') openCoach();
}
$('navPuzzles').onclick = () => showView('puzzles');
addEventListener('review-pgn', e => openGame(e.detail, {}));
$('navCoach').onclick = () => showView('coachPage');
$('back').onclick = () => showView('home');
$('navGames').onclick = () => showView('home');
$('navReview').onclick = () => { if (S.game) showView('review'); };
document.addEventListener('keydown', e => {
  if ($('review').hidden || /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
  const k = { ArrowLeft: () => step(-1), ArrowRight: () => step(1), Home: () => go(0), End: () => go(Infinity),
    f: () => $('flip').click(), Escape: () => { S.variation = null; renderAll(); } }[e.key];
  if (k) { e.preventDefault(); k(); }
});

function esc(s) { return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]); }
