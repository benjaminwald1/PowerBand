// Turns raw Stockfish output into a game review: classifications, accuracy,
// phase scores, key moments and plain-English coach notes.
import { Chess } from './vendor/chess.js';
import { icon } from './art.js';

export const VALUES = { p: 1, n: 3, b: 3, r: 5, q: 9, k: 0 };
export const NAMES = { p: 'pawn', n: 'knight', b: 'bishop', r: 'rook', q: 'queen', k: 'king' };

export const CLASSES = {
  brilliant:  { label: 'Brilliant',  sym: icon('brilliant'), color: '#26c2a3' },
  great:      { label: 'Great',      sym: icon('great'),  color: '#749bbf' },
  best:       { label: 'Best',       sym: icon('best'),  color: '#81b64c' },
  excellent:  { label: 'Excellent',  sym: icon('excellent'),  color: '#96bc4b' },
  good:       { label: 'Good',       sym: icon('good'),  color: '#95b776' },
  book:       { label: 'Book',       sym: icon('book'), color: '#a88865' },
  forced:     { label: 'Forced',     sym: icon('forced'),  color: '#97a3a6' },
  inaccuracy: { label: 'Inaccuracy', sym: icon('inaccuracy'), color: '#f7c631' },
  mistake:    { label: 'Mistake',    sym: icon('mistake'),  color: '#ffa459' },
  miss:       { label: 'Miss',       sym: icon('miss'),  color: '#ff7769' },
  blunder:    { label: 'Blunder',    sym: icon('blunder'), color: '#fa412d' },
};
export const CLASS_ORDER = Object.keys(CLASSES);

export const winPct = cp => 50 + 50 * (2 / (1 + Math.exp(-0.00368208 * cp)) - 1);
const scoreWin = s => (s.mate != null ? (s.mate > 0 ? 100 : 0) : winPct(s.cp));
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const uciOf = m => m.from + m.to + (m.promotion || '');
const other = c => (c === 'w' ? 'b' : 'w');

export function formatScore(s) {
  if (s.mate != null) return s.mate === 0 ? '#' : (s.mate > 0 ? '+' : '-') + 'M' + Math.abs(s.mate);
  const v = s.cp / 100;
  return (v > 0 ? '+' : '') + v.toFixed(Math.abs(v) >= 10 ? 0 : 1);
}
const flip = s => (s.mate != null ? { mate: -s.mate } : { cp: -s.cp });

function material(g, color) {
  let m = 0;
  for (const row of g.board()) for (const p of row) if (p) m += (p.color === color ? 1 : -1) * VALUES[p.type];
  return m;
}
function nonPawnMaterial(g) {
  let m = 0;
  for (const row of g.board()) for (const p of row) if (p && p.type !== 'p') m += VALUES[p.type];
  return m;
}
function playUci(g, u) {
  try { return g.move({ from: u.slice(0, 2), to: u.slice(2, 4), promotion: u[4] }); } catch { return null; }
}
export function pvToSan(fen, pv, n = 6) {
  const g = new Chess(fen);
  const out = [];
  for (const u of pv.slice(0, n)) {
    const m = playUci(g, u);
    if (!m) break;
    out.push({ san: m.san, uci: u, fen: m.after, color: m.color });
  }
  return out;
}

// Material change for the side to move at `fen` after following `pv`,
// measured at a quiet point (not in the middle of an exchange).
function lineOutcome(fen, pv) {
  const g = new Chess(fen);
  const me = g.turn();
  const start = material(g, me);
  const moves = [];
  let delta = 0;
  for (let k = 0; k < Math.min(pv.length, 10); k++) {
    const m = playUci(g, pv[k]);
    if (!m) break;
    moves.push(m);
    if (g.isCheckmate()) return { moves, delta: 99, mate: true };
    const next = pv[k + 1];
    const nextIsCapture = next && g.get(next.slice(2, 4));
    if (k >= 1 && k % 2 === 1 && !nextIsCapture) { delta = material(g, me) - start; if (k >= 3) break; }
    else if (!next) delta = material(g, me) - start;
  }
  return { moves, delta, mate: false };
}

// The moved piece is left where it can be taken for a real material loss.
function isSacrifice(fenAfter, move) {
  const v = VALUES[move.promotion || move.piece];
  if (v < 3) return false;
  const g = new Chess(fenAfter);
  const opp = g.turn();
  const att = g.attackers(move.to, opp);
  if (!att.length) return false;
  const defended = g.attackers(move.to, move.color).length > 0;
  const vals = att.map(sq => { const t = g.get(sq).type; return t === 'k' ? (defended ? Infinity : 0) : VALUES[t]; });
  const minAtt = Math.min(...vals);
  if (!isFinite(minAtt)) return false;
  const gained = move.captured ? VALUES[move.captured] : 0;
  return (defended ? v - minAtt : v) - gained >= 2;
}

// Pieces the moved piece attacks that are worth more than it, undefended, or the king.
function forkTargets(fenAfter, move) {
  const g = new Chess(fenAfter);
  const opp = g.turn();
  const myVal = VALUES[move.promotion || move.piece];
  if (g.attackers(move.to, opp).length && !g.attackers(move.to, move.color).length && myVal > 1) return null;
  const targets = [];
  for (const row of g.board()) for (const p of row) {
    if (!p || p.color !== opp || p.type === 'p') continue;
    if (!g.attackers(p.square, move.color).includes(move.to)) continue;
    const defended = g.attackers(p.square, opp).length > 0;
    if (p.type === 'k' || VALUES[p.type] > myVal || !defended) targets.push(p);
  }
  return targets.length >= 2 ? targets : null;
}

const materialWord = d =>
  d >= 9 ? "a queen's worth of material" : d >= 5 ? "a rook's worth of material" : d >= 3 ? 'a piece' : d >= 2 ? 'two pawns' : 'a pawn';
const listPieces = ps => ps.map(p => (p.type === 'k' ? 'king' : `${NAMES[p.type]} on ${p.square}`)).join(' and ');
const lineText = moves => moves.map(m => m.san).join(' ');

// ---------- main ----------
// game: { plies: chess.js verbose moves, fens: [start, ...after each ply] }
// results: Stockfish output per fen: { depth, lines: [{cp|mate, pv}] } (side-to-move view)
// book: { positionKey: openingName | "" } for every position along a known opening line.
export function buildReview(game, results, book = {}) {
  const { plies, fens } = game;
  const n = plies.length;
  const posKey = fen => fen.split(' ').slice(0, 4).join(' ');
  // Moves stay "book" only while every move so far has stayed in known theory.
  let bookPlies = 0, opening = '';
  while (bookPlies < n && posKey(fens[bookPlies + 1]) in book) {
    opening = book[posKey(fens[bookPlies + 1])] || opening;
    bookPlies++;
  }

  // Side-to-move score for every position, with terminal positions filled in.
  const top = fens.map((fen, i) => {
    const l = results[i]?.lines?.[0];
    if (l) return l.mate != null ? { mate: l.mate } : { cp: l.cp };
    const g = new Chess(fen);
    return g.isCheckmate() ? { mate: 0 } : { cp: 0 };
  });
  const stmWin = top.map(scoreWin);
  const turnAt = fens.map(f => f.split(' ')[1]);
  const whiteScore = top.map((s, i) => (turnAt[i] === 'w' ? s : flip(s)));
  const whiteWin = stmWin.map((w, i) => (turnAt[i] === 'w' ? w : 100 - w));
  // Centipawns from White's view, capped at ±10; mate 0 means the side to move is mated.
  const whiteCp = whiteScore.map((s, i) =>
    s.mate == null ? clamp(s.cp, -1000, 1000)
      : s.mate === 0 ? (turnAt[i] === 'w' ? -1000 : 1000)
      : Math.sign(s.mate) * 1000);

  const moves = [];
  for (let i = 0; i < n; i++) {
    const m = plies[i];
    const lines = results[i]?.lines || [];
    const played = uciOf(m);
    const legal = new Chess(fens[i]).moves().length;
    const bestWin = stmWin[i];
    const k = lines.findIndex(l => l.pv[0] === played);
    let after = k >= 0 ? scoreWin(lines[k]) : 100 - stmWin[i + 1];
    if (k === 0) after = bestWin;
    after = Math.min(after, bestWin);
    const loss = Math.max(0, bestWin - after);
    const acc = clamp(103.1668100711649 * Math.exp(-0.04354415386753951 * loss) - 3.166924740191411 + 1, 0, 100);
    const gap = lines.length > 1 ? scoreWin(lines[0]) - scoreWin(lines[1]) : 100;
    const cpLoss = (() => {
      const before = turnAt[i] === 'w' ? whiteCp[i] : -whiteCp[i];
      const aft = turnAt[i] === 'w' ? whiteCp[i + 1] : -whiteCp[i + 1];
      return k === 0 ? 0 : clamp(before - aft, 0, 1000);
    })();
    moves.push({ i, m, played, lines, bestWin, after, loss, acc, gap, legal, isBest: k === 0, cpLoss, color: m.color });
  }

  // Classification (needs neighbours, so a second pass).
  for (const mv of moves) {
    const prev = moves[mv.i - 1];
    const sac = isSacrifice(fens[mv.i + 1], mv.m);
    let cls;
    if (mv.i < bookPlies) cls = 'book';
    else if (mv.legal === 1) cls = 'forced';
    else if ((mv.isBest || mv.loss < 2) && sac && mv.bestWin < 97 && mv.after >= 45) cls = 'brilliant';
    else if (mv.isBest && mv.gap >= 15 && mv.bestWin > 15 && mv.bestWin < 97) cls = 'great';
    else if (mv.isBest && prev && prev.loss >= 15 && mv.gap >= 8 && mv.bestWin < 97) cls = 'great';
    // a miss lets the opponent off the hook; a move that also leaves you worse off (like hanging your queen) is a mistake or blunder
    else if (prev && prev.loss >= 10 && mv.loss >= 10 && mv.bestWin >= 60 && mv.after >= 40) cls = 'miss';
    else if (mv.isBest) cls = 'best';
    else if (mv.loss < 2) cls = 'excellent';
    else if (mv.loss < 5) cls = 'good';
    else if (mv.loss < 10) cls = 'inaccuracy';
    else if (mv.loss < 20) cls = 'mistake';
    else cls = 'blunder';
    // Already-decided positions: being slightly less crushing isn't a real error.
    if (['inaccuracy', 'mistake'].includes(cls) && mv.after >= 92) cls = 'good';
    mv.cls = cls;
    mv.sac = sac;
  }

  for (const mv of moves) {
    mv.note = mv.cls === 'book'
      ? { text: `A known opening move${opening ? `, part of the ${opening}` : ''}.`, bestLine: [], replyLine: [] }
      : coachNote(mv, moves, fens);
  }

  // Accuracy: Lichess-style volatility-weighted mean + harmonic mean.
  const win = size => {
    const w = [];
    for (let i = 0; i < n; i++) {
      const lo = clamp(i - size + 1, 0, Math.max(0, whiteWin.length - size));
      const slice = whiteWin.slice(lo, lo + size);
      const mean = slice.reduce((a, b) => a + b, 0) / slice.length;
      w.push(clamp(Math.sqrt(slice.reduce((a, b) => a + (b - mean) ** 2, 0) / slice.length), 0.5, 12));
    }
    return w;
  };
  const weights = win(clamp(Math.floor(n / 10), 2, 8));
  const players = {};
  for (const c of ['w', 'b']) {
    const mine = moves.filter(x => x.color === c);
    const counts = Object.fromEntries(CLASS_ORDER.map(k => [k, 0]));
    mine.forEach(x => counts[x.cls]++);
    let accuracy = null, acpl = null, rating = null;
    if (mine.length) {
      const ws = mine.map(x => weights[x.i]);
      const wMean = mine.reduce((a, x, j) => a + x.acc * ws[j], 0) / ws.reduce((a, b) => a + b, 0);
      const hMean = mine.length / mine.reduce((a, x) => a + 1 / Math.max(x.acc, 1), 0);
      accuracy = (wMean + hMean) / 2;
      acpl = mine.reduce((a, x) => a + x.cpLoss, 0) / mine.length;
      rating = Math.round(clamp(3100 * Math.exp(-0.01 * acpl), 400, 3200) / 50) * 50;
    }
    const phase = {};
    for (const ph of ['opening', 'middlegame', 'endgame']) {
      const xs = mine.filter(x => phaseOf(fens[x.i], x.i) === ph);
      phase[ph] = xs.length ? xs.reduce((a, x) => a + x.acc, 0) / xs.length : null;
    }
    players[c] = { accuracy, acpl, rating, counts, phase };
  }

  // Key moments: the biggest swings in the evaluation.
  const keyMoments = moves
    .map(x => ({ i: x.i, swing: Math.abs(whiteWin[x.i + 1] - whiteWin[x.i]), cls: x.cls }))
    .filter(x => x.swing >= 12 || x.cls === 'brilliant' || x.cls === 'great')
    .sort((a, b) => b.swing - a.swing)
    .slice(0, 6)
    .sort((a, b) => a.i - b.i);

  return { moves, whiteWin, whiteScore, players, keyMoments, opening, bookPlies, depth: Math.min(...results.map(r => r?.depth || 99)) };
}

function phaseOf(fen, ply) {
  const g = new Chess(fen);
  const np = nonPawnMaterial(g);
  if (np <= 26) return 'endgame';
  return ply < 20 ? 'opening' : 'middlegame';
}

// ---------- coach notes ----------
function coachNote(mv, moves, fens) {
  const { m, cls } = mv;
  const before = fens[mv.i], after = fens[mv.i + 1];
  const best = mv.lines[0];
  const bestLine = best ? pvToSan(before, best.pv, 6) : [];
  const reply = moves[mv.i + 1]?.lines?.[0];
  const replyLine = reply ? pvToSan(after, reply.pv, 6) : [];
  const parts = [];
  const g = new Chess(after);

  if (g.isCheckmate()) return { text: `${m.san} is checkmate.`, bestLine, replyLine };
  if (cls === 'forced') return { text: 'The only legal move.', bestLine, replyLine };

  const playedOutcome = reply ? lineOutcome(before, [mv.played, ...reply.pv]) : null;
  const fork = forkTargets(after, m);

  if (['brilliant', 'great', 'best', 'excellent', 'good'].includes(cls)) {
    if (cls === 'brilliant') parts.push(`A real sacrifice: your ${NAMES[m.promotion || m.piece]} can be taken, but the engine agrees it's the best way to play.`);
    else if (cls === 'great') {
      const prev = moves[mv.i - 1];
      parts.push(prev && prev.loss >= 15
        ? 'This punishes your opponent\'s mistake. Most other moves let the chance slip away.'
        : `The only move that holds. The next-best option drops about ${Math.round(mv.gap)}% of your winning chances.`);
    } else if (cls === 'best') parts.push('The engine\'s top choice.');
    else if (cls === 'excellent') parts.push('Almost as good as the best move.');
    else parts.push('A solid move, though there was something a little better.');
    if (fork) parts.push(`It attacks your opponent's ${listPieces(fork)} at once.`);
    if (g.isCheck() && !fork) parts.push('It gives check.');
    if (playedOutcome && !playedOutcome.mate && playedOutcome.delta >= 2) parts.push(`It wins ${materialWord(playedOutcome.delta)}: ${lineText(playedOutcome.moves)}.`);
    if (best && best.mate > 0) parts.push(`Mate in ${best.mate} is on the board.`);
    if (!mv.isBest && bestLine.length) parts.push(`${bestLine[0].san} was best.`);
    return { text: parts.join(' '), bestLine, replyLine };
  }

  // Inaccuracy / mistake / blunder / miss: explain what went wrong.
  const bestOutcome = best ? lineOutcome(before, best.pv) : null;
  if (best && best.mate > 0 && !(reply && reply.mate < 0)) {
    parts.push(`You had mate in ${best.mate}: ${lineText(bestLine.slice(0, best.mate * 2 - 1))}.`);
  } else if (reply && reply.mate > 0) {
    parts.push(`This allows mate in ${reply.mate}: ${lineText(replyLine.slice(0, reply.mate * 2 - 1))}.`);
  } else {
    const opp = reply ? lineOutcome(after, reply.pv) : null;
    const replyFirst = replyLine[0] && new Chess(after).move(replyLine[0].san);
    const replyFork = replyFirst ? forkTargets(replyFirst.after, replyFirst) : null;
    if (replyFork) parts.push(`After ${replyFirst.san}, your ${listPieces(replyFork)} are both attacked.`);
    else if (opp && opp.delta >= 2 && replyFirst?.captured && opp.moves.length <= 2) parts.push(`This leaves your ${NAMES[replyFirst.captured]} on ${replyFirst.to} hanging: ${replyFirst.san} just takes it.`);
    else if (opp && opp.delta >= 2) parts.push(`This loses ${materialWord(opp.delta)} after ${lineText(opp.moves)}.`);
    if (cls === 'miss' || (bestOutcome && bestOutcome.delta >= 2 && (!playedOutcome || playedOutcome.delta < bestOutcome.delta))) {
      if (bestOutcome && bestOutcome.delta >= 2) parts.push(`${cls === 'miss' ? 'Your opponent\'s last move was an error. ' : ''}${bestLine[0].san} would have won ${materialWord(bestOutcome.delta)}: ${lineText(bestOutcome.moves)}.`);
      else if (cls === 'miss') parts.push('Your opponent\'s last move was an error, and this lets them off the hook.');
    }
    if (!parts.length) parts.push(`Your winning chances drop from ${Math.round(mv.bestWin)}% to ${Math.round(mv.after)}%.`);
  }
  if (bestLine.length && !parts.some(p => p.includes(bestLine[0].san + ' would'))) {
    parts.push(`Better was ${bestLine[0].san} (${formatScore(best)}).`);
  }
  return { text: parts.join(' '), bestLine, replyLine };
}

// Retry: is `uci` (from position i) good enough compared with the best move?
export function judgeRetry(mv, uci) {
  const k = mv.lines.findIndex(l => l.pv[0] === uci);
  if (k < 0) return { ok: false };
  const loss = scoreWin(mv.lines[0]) - scoreWin(mv.lines[k]);
  return { ok: loss < 4, top: k === 0, loss };
}
