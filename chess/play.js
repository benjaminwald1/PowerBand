// Puzzles (made by Stockfish from real games, server: puzzles.js) and Coach (play Stockfish at a chosen strength,
// with every move of yours labelled and explained by the same review logic as Game Review).
import { Chess } from './vendor/chess.js';
import * as api from './api.js';
import { Board, playSound } from './board.js';
import { coachSvg, MOOD } from './art.js';
import { buildReview, CLASSES, formatScore, winPct } from './review.js';

const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const wait = ms => new Promise(r => setTimeout(r, ms));
const bubble = (title, body, mood = 'neutral') =>
  `<div class="coachRow"><div class="coachAvatar">${coachSvg(mood)}</div><div class="bubble"><div class="head">${title}</div>${body ? `<p>${body}</p>` : ''}</div></div>`;
const mini = cls => { const c = CLASSES[cls]; return `<span class="mini" style="--c:${c.color}" title="${c.label}">${c.sym}</span>`; };
const uciMove = (g, u) => g.move({ from: u.slice(0, 2), to: u.slice(2, 4), promotion: u[4] || 'q' });
let book = null;
const loadBook = () => (book ||= fetch('./book.json').then(r => r.json()).catch(() => ({})));

// Stockfish's lines for a list of positions (the review's endpoint; saved positions come back at once).
async function analyse(fens, mode = 'fast') {
  const out = [];
  await api.analyze(fens, mode, x => { out[x.i] = x; });
  return out;
}

// ======================= Puzzles =======================
const P = { board: null, p: null, g: null, k: 0, me: 'w', failed: false, settled: false, done: false, msg: null, ready: 0, busy: false, wrong: null };
const rating = () => Number(localStorage.getItem('puzzleRating') || 1200);

export function openPuzzles() {
  if (!P.board) {
    P.board = new Board($('pzBoard'), (from, to) => puzzleMove(from, to));
    $('pzNext').onclick = () => nextPuzzle();
    $('pzHint').onclick = () => { if (!P.p || P.done) return; settle(false); P.board.set({ arrows: [[P.p.moves[P.k], '#81b64c']] }); };
    $('pzRetry').onclick = () => { if (P.p) startPuzzle(P.p, true); };
  }
  if (!P.p) nextPuzzle(); else renderPuzzle();
}

async function nextPuzzle() {
  if (P.busy) return;
  P.busy = true; P.p = null;
  P.msg = { title: 'Finding a puzzle…', body: '', mood: 'neutral' };
  renderPuzzle();
  try {
    for (let tries = 0; ; tries++) {
      const user = localStorage.getItem('user') || '';
      const r = await api.puzzle(rating(), user);
      if (r.puzzle) { P.ready = r.ready; startPuzzle(r.puzzle); break; }
      P.msg = { title: 'Stockfish is making puzzles…', body: `It's scanning real games for positions with one winning move. The first ones take a minute or two; after that a stock is kept ready.${tries > 20 ? ' Still looking — this is slower while a game review is running.' : ''}`, mood: 'hmm' };
      renderPuzzle();
      await wait(4000);
      if ($('puzzles').hidden) return;
    }
  } finally { P.busy = false; }
}

async function startPuzzle(p, again = false) {
  Object.assign(P, { p, g: new Chess(p.fen), k: 0, done: false, wrong: null, ...(again ? {} : { failed: false, settled: false }) });
  P.me = P.g.turn() === 'w' ? 'b' : 'w';
  P.msg = { title: `${P.me === 'w' ? 'White' : 'Black'} to move`, body: p.mate ? `Find mate in ${(p.mate + 1) / 2}.` : 'Find the best move.', mood: 'neutral' };
  P.board.set({ fen: P.g.fen(), flipped: P.me === 'b', last: null, arrows: [], tint: null, badge: null, movable: null });
  renderPuzzle();
  await wait(600);
  opponent();
}
function opponent() {
  const m = uciMove(P.g, P.p.moves[P.k++]);
  P.board.set({ fen: P.g.fen(), last: m, arrows: [], badge: null, tint: null, movable: P.me });
  P.board.animate(m);
}

// The first slip (a wrong move or a hint) counts the puzzle as failed for the rating; a clean solve is a win.
function settle(won) {
  if (P.settled) return;
  P.settled = true;
  const r = rating(), exp = 1 / (1 + 10 ** ((P.p.rating - r) / 400));
  const nr = Math.round(r + 24 * ((won ? 1 : 0) - exp));
  localStorage.setItem('puzzleRating', nr);
  P.delta = nr - r;
  if (!won) P.failed = true;
}

function puzzleMove(from, to) {
  if (P.done || P.wrong) return;
  const want = P.p.moves[P.k];
  const trial = new Chess(P.g.fen());
  const m = trial.move({ from, to, promotion: 'q' });
  // the expected move, or any other move that mates at once
  if (from + to === want.slice(0, 4) || trial.isCheckmate()) {
    uciMove(P.g, from + to + (m.promotion ? (want[4] || 'q') : ''));
    P.k++;
    const last = P.k >= P.p.moves.length || trial.isCheckmate();
    P.board.set({ fen: P.g.fen(), last: m, arrows: [], tint: CLASSES.best.color, badge: { sq: to, color: CLASSES.best.color, html: CLASSES.best.sym }, movable: null });
    P.board.animate(m);
    if (last) {
      P.done = true;
      if (!P.failed) settle(true);
      playSound('win');
      P.msg = { title: P.failed ? 'Solved' : 'Correct!', body: `${P.failed ? 'You got there.' : 'Clean solve.'} Puzzle rating ${P.p.rating}.`, mood: P.failed ? 'happy' : 'excited' };
    } else {
      P.msg = { title: 'Best move!', body: 'Keep going.', mood: 'happy' };
      setTimeout(opponent, 450);
    }
  } else {
    settle(false);
    P.wrong = true;
    P.board.set({ fen: trial.fen(), last: m, tint: CLASSES.blunder.color, badge: { sq: to, color: CLASSES.blunder.color, html: CLASSES.blunder.sym }, movable: null, arrows: [] });
    P.board.animate(m);
    P.msg = { title: `${m.san} isn't it`, body: 'Try again, or ask for a hint.', mood: 'worried' };
    setTimeout(() => { P.wrong = null; P.board.set({ fen: P.g.fen(), last: null, tint: null, badge: null, movable: P.me }); }, 700);
  }
  renderPuzzle();
}

function renderPuzzle() {
  const r = rating(), d = P.delta;
  $('pzRating').innerHTML = `${r}${d ? ` <small class="${d > 0 ? 'up' : 'down'}">${d > 0 ? '+' : ''}${d}</small>` : ''}`;
  $('pzCoach').innerHTML = P.msg ? bubble(esc(P.msg.title), esc(P.msg.body), P.msg.mood) : '';
  $('pzInfo').innerHTML = P.p ? `Puzzle rating ${P.p.rating}${P.p.mate ? ' · mate' : ''} · from <a href="${esc(P.p.game)}" target="_blank" rel="noopener">a real game</a>${P.ready ? ` · ${P.ready} more ready` : ''}` : '';
  $('pzHint').disabled = $('pzRetry').disabled = !P.p || P.done;
  $('pzNext').textContent = P.done ? 'Next puzzle ›' : 'Skip ›';
  P.delta = 0;
}

// ======================= Coach =======================
const C = { board: null, g: null, plies: [], fens: [], results: [], me: 'w', elo: 1200, thinking: false, review: null, over: null, hint: false };

export function openCoach() {
  if (!C.board) {
    C.board = new Board($('coBoard'), (from, to) => coachMove(from, to));
    $('coElo').value = localStorage.getItem('coachElo') || 1200;
    $('coElo').oninput = () => { $('coEloTxt').textContent = $('coElo').value; localStorage.setItem('coachElo', $('coElo').value); };
    $('coEloTxt').textContent = $('coElo').value;
    $('coNew').onclick = () => newGame();
    $('coHint').onclick = () => { C.hint = true; renderCoach(); };
    $('coBack').onclick = () => takeBack();
    $('coReview').onclick = () => dispatchEvent(new CustomEvent('review-pgn', { detail: pgn() }));
    newGame();
  } else renderCoach();
}

async function newGame() {
  const side = $('coSide').value;
  C.me = side === 'random' ? (Math.random() < .5 ? 'w' : 'b') : side;
  C.elo = +$('coElo').value;
  C.g = new Chess(); C.plies = []; C.fens = [C.g.fen()]; C.results = []; C.review = null; C.over = null; C.hint = false;
  renderCoach();
  C.results = await analyse(C.fens);
  if (C.me === 'b') await engineMove(); else renderCoach();
}

function push(m) { C.plies.push(m); C.fens.push(m.after); }

async function coachMove(from, to) {
  if (C.thinking || C.over) return;
  const m = C.g.move({ from, to, promotion: 'q' });
  push(m); C.hint = false; C.thinking = true;
  C.board.set({ fen: C.g.fen(), last: m, arrows: [], badge: null, tint: null, movable: null });
  C.board.animate(m);
  renderCoach();
  try {
    const r = await analyse([C.fens.at(-1)]);
    C.results[C.fens.length - 1] = r[0];
    C.review = buildReview({ plies: C.plies, fens: C.fens }, C.results, await loadBook());
    renderCoach();
    if (!gameOver()) { await wait(350); await engineMove(); }
  } finally { C.thinking = false; renderCoach(); }
}

async function engineMove() {
  C.thinking = true; renderCoach();
  const move = await api.play(C.g.fen(), C.elo);
  if (move) {
    const m = uciMove(C.g, move);
    push(m);
    const lastMine = C.review?.moves.at(-1);
    C.board.set({ fen: C.g.fen(), last: m, arrows: [], badge: null, tint: null, movable: null });
    C.board.animate(m);
    const r = await analyse([C.fens.at(-1)]);
    C.results[C.fens.length - 1] = r[0];
    if (lastMine) C.review = buildReview({ plies: C.plies, fens: C.fens }, C.results, await loadBook());
  }
  C.thinking = false;
  gameOver();
  renderCoach();
}

function gameOver() {
  const g = C.g;
  if (!g.isGameOver()) return false;
  C.over = g.isCheckmate() ? (g.turn() === C.me ? 'Stockfish won by checkmate.' : 'Checkmate. You won!') : g.isStalemate() ? 'Stalemate. A draw.' : 'A draw.';
  return true;
}

function takeBack() {
  if (C.thinking) return;
  // back to your last turn: undo Stockfish's reply and your move
  do { if (!C.plies.length) break; C.g.undo(); C.plies.pop(); C.fens.pop(); C.results.length = C.fens.length; } while (C.g.turn() !== C.me);
  C.over = null; C.hint = false; C.review = null;
  loadBook().then(b => { if (C.plies.length) C.review = buildReview({ plies: C.plies, fens: C.fens }, C.results, b); renderCoach(); });
  C.board.set({ fen: C.g.fen(), last: C.plies.at(-1) || null, badge: null, tint: null, arrows: [] });
  renderCoach();
}

function pgn() {
  const g = new Chess();
  g.header('White', C.me === 'w' ? 'You' : `Stockfish ${C.elo}`, 'Black', C.me === 'b' ? 'You' : `Stockfish ${C.elo}`, 'Event', 'Coach game');
  for (const m of C.plies) g.move(m.san);
  return g.pgn();
}

function renderCoach() {
  const R = C.review, myIdx = C.plies.map(p => p.color).lastIndexOf(C.me), mv = R && myIdx >= 0 ? R.moves[myIdx] : null;
  const top = C.results[C.fens.length - 1]?.lines?.[0];
  // the board: your last move labelled, the hint arrow when asked
  const yourTurn = !C.thinking && !C.over && C.g.turn() === C.me;
  const arrows = C.hint && yourTurn && top ? [[top.pv[0], '#81b64c']] : [];
  const lastIsMine = mv && myIdx === C.plies.length - 1;
  C.board.set({ flipped: C.me === 'b', movable: yourTurn ? C.me : null, arrows,
    ...(lastIsMine ? { tint: CLASSES[mv.cls].color, badge: { sq: mv.m.to, color: CLASSES[mv.cls].color, html: CLASSES[mv.cls].sym } } : {}) });
  // eval bar (White's view)
  const turn = C.fens.at(-1).split(' ')[1];
  const s = top ? (top.mate != null ? { mate: turn === 'w' ? top.mate : -top.mate } : { cp: turn === 'w' ? top.cp : -top.cp }) : null;
  const w = !s ? 50 : s.mate != null ? (s.mate > 0 ? 100 : s.mate < 0 ? 0 : (turn === 'w' ? 0 : 100)) : winPct(s.cp);
  $('coEvalFill').style.height = w + '%';
  $('coEvalFill').style.top = C.me === 'b' ? '0' : ''; $('coEvalFill').style.bottom = C.me === 'b' ? '' : '0';
  $('coEvalTxt').textContent = s ? formatScore(s).replace('+', '') : '';
  $('coEvalTxt').style.color = w >= 50 ? '#222' : '#eee';
  const atBottom = (w >= 50) !== (C.me === 'b');
  $('coEvalTxt').style.top = atBottom ? '' : '4px'; $('coEvalTxt').style.bottom = atBottom ? '4px' : '';
  // the coach
  let html;
  if (C.over) html = bubble(esc(C.over), 'Open it in Game Review to see the whole game move by move.', /You won/.test(C.over) ? 'excited' : 'neutral');
  else if (mv) {
    const best = mv.note.bestLine[0]?.san;
    const l = CLASSES[mv.cls].label.toLowerCase(), says = { best: 'best', book: 'a book move', excellent: 'excellent', good: 'good', forced: 'forced', brilliant: 'brilliant', great: 'a great move' }[mv.cls] || (/^[aeiou]/.test(l) ? 'an ' : 'a ') + l;
    html = bubble(`${mini(mv.cls)} ${esc(mv.m.san)} is ${says}`,
      esc(mv.note.text) + (!mv.isBest && best && mv.cls !== 'book' && !mv.note.text.includes(best) ? ` Best was <b>${esc(best)}</b>.` : ''), MOOD[mv.cls]);
  } else html = bubble(C.me === 'w' ? "You're White. Your move." : "You're Black.", `Stockfish is playing at about ${C.elo}. After each of your moves I'll tell you how it was.`, 'happy');
  if (C.hint && yourTurn && top) html += `<p class="muted coHintTxt">Hint: the green arrow is Stockfish's best move here.</p>`;
  $('coCoach').innerHTML = html;
  $('coStatus').textContent = C.over ? '' : C.thinking ? (C.g.turn() === C.me ? 'Checking your move…' : 'Stockfish is thinking…') : yourTurn ? 'Your move' : '';
  $('coHint').disabled = !yourTurn || !top;
  $('coBack').disabled = C.thinking || !C.plies.some(p => p.color === C.me);
  $('coReview').disabled = !C.plies.length;
  // the move list, your moves labelled
  let list = '';
  C.plies.forEach((p, i) => {
    if (i % 2 === 0 || i === 0) list += `<span class="no">${(+C.fens[i].split(' ')[5])}.</span>`;
    if (i === 0 && p.color === 'b') list += '<span></span>';
    const cls = p.color === C.me && R?.moves[i] ? R.moves[i].cls : null;
    list += `<button disabled>${cls && cls !== 'best' && cls !== 'excellent' && cls !== 'good' ? mini(cls) : ''}<span class="san">${esc(p.san)}</span></button>`;
  });
  $('coMoves').innerHTML = list;
  $('coMoves').scrollTop = 1e6;
}
