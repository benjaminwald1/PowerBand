// A clickable board for Puzzles and Coach (the review keeps its own), plus the move sounds every page shares.
import { Chess } from './vendor/chess.js';

const pieceSet = () => localStorage.getItem('pieces') || 'staunty';

export class Board {
  // el: an empty element. onMove(from, to) is called for a legal move by the side `movable` allows.
  constructor(el, onMove) {
    el.innerHTML = '<div class="board"></div><svg class="arrows" viewBox="0 0 8 8"></svg>';
    el.classList.add('boardBox');
    this.grid = el.firstChild; this.svg = el.lastChild; this.onMove = onMove;
    this.state = { fen: new Chess().fen(), flipped: false, last: null, arrows: [], tint: null, badge: null, movable: null };
    this.sel = null;
    addEventListener('pieces', () => this.render());
  }
  set(s) { Object.assign(this.state, s); this.sel = null; this.render(); }
  xy(sq) { const f = sq.charCodeAt(0) - 97, r = +sq[1]; return this.state.flipped ? [7 - f + .5, r - 1 + .5] : [f + .5, 8 - r + .5]; }
  index(sq) { const f = sq.charCodeAt(0) - 97, r = +sq[1]; return (this.state.flipped ? r - 1 : 8 - r) * 8 + (this.state.flipped ? 7 - f : f); }

  render() {
    const { fen, flipped, last, arrows, tint, badge } = this.state;
    const g = new Chess(fen), set = pieceSet();
    const targets = this.sel ? new Set(g.moves({ square: this.sel, verbose: true }).map(m => m.to)) : new Set();
    this.grid.innerHTML = '';
    for (let row = 0; row < 8; row++) for (let col = 0; col < 8; col++) {
      const f = flipped ? 7 - col : col, r = flipped ? row + 1 : 8 - row, sq = 'abcdefgh'[f] + r;
      const d = document.createElement('div');
      d.className = 'sq ' + ((f + r) % 2 ? 'd' : 'l');
      if (last && (sq === last.from || sq === last.to)) { d.classList.add('hl'); if (tint) { d.classList.add('tint'); d.style.setProperty('--tint', tint); } }
      if (sq === this.sel) d.classList.add('sel');
      if (targets.has(sq)) d.classList.add('dot');
      if (col === 0) d.insertAdjacentHTML('beforeend', `<span class="coord r">${r}</span>`);
      if (row === 7) d.insertAdjacentHTML('beforeend', `<span class="coord f">${'abcdefgh'[f]}</span>`);
      const p = g.get(sq);
      if (p) d.insertAdjacentHTML('beforeend', `<img class="pc" src="./pieces/${set}/${p.color}${p.type.toUpperCase()}.svg" alt="" draggable="false">`);
      if (badge && badge.sq === sq) d.insertAdjacentHTML('beforeend', `<span class="badge" style="--c:${badge.color}">${badge.html}</span>`);
      d.onclick = () => this.click(sq, g);
      this.grid.append(d);
    }
    this.svg.innerHTML = arrows.map(([u, c]) => this.arrow(u.slice(0, 2), u.slice(2, 4), c)).join('');
  }

  click(sq, g) {
    if (!this.state.movable || g.turn() !== this.state.movable) return;
    if (this.sel && this.sel !== sq && g.moves({ square: this.sel, verbose: true }).some(m => m.to === sq)) {
      const from = this.sel; this.sel = null; this.onMove(from, sq); return;
    }
    const p = g.get(sq);
    this.sel = p && p.color === g.turn() && this.sel !== sq ? sq : null;
    this.render();
  }

  arrow(from, to, color) {
    const [x1, y1] = this.xy(from), [x2, y2] = this.xy(to);
    const len = Math.hypot(x2 - x1, y2 - y1), ux = (x2 - x1) / len, uy = (y2 - y1) / len;
    const hx = x2 - ux * .38, hy = y2 - uy * .38, px = -uy * .2, py = ux * .2;
    return `<g opacity=".82" fill="${color}" stroke="${color}"><line x1="${x1}" y1="${y1}" x2="${hx}" y2="${hy}" stroke-width=".16" stroke-linecap="round"/>
      <polygon points="${x2 - ux * .08},${y2 - uy * .08} ${hx + px * 1.6},${hy + py * 1.6} ${hx - px * 1.6},${hy - py * 1.6}" stroke="none"/></g>`;
  }

  // Slide a just-played move's piece (and the castling rook) in from its old square, with its sound.
  animate(m) {
    const slide = (from, to) => {
      const img = this.grid.children[this.index(to)]?.querySelector('.pc');
      if (!img) return;
      const [x1, y1] = this.xy(from), [x2, y2] = this.xy(to);
      img.style.transition = 'none'; img.style.transform = `translate(${(x1 - x2) * 100}%, ${(y1 - y2) * 100}%)`; img.style.zIndex = 6;
      img.getBoundingClientRect();
      img.style.transition = 'transform 140ms ease-out'; img.style.transform = '';
    };
    slide(m.from, m.to);
    const r = m.to[1];
    if (m.flags?.includes('k')) slide('h' + r, 'f' + r);
    if (m.flags?.includes('q')) slide('a' + r, 'd' + r);
    playSound(/[+#]/.test(m.san) ? 'check' : m.captured ? 'capture' : 'move');
  }
}

// Small synthesized wood-knock sounds (no audio files).
let actx = null;
export function playSound(kind) {
  if (localStorage.getItem('sound') === 'off') return;
  try {
    actx ||= new AudioContext();
    const t = actx.currentTime;
    const knock = (when, freq, vol) => {
      const n = Math.floor(0.07 * actx.sampleRate);
      const buf = actx.createBuffer(1, n, actx.sampleRate), d = buf.getChannelData(0);
      for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / n) ** 5;
      const src = actx.createBufferSource(); src.buffer = buf;
      const bp = actx.createBiquadFilter(); bp.type = 'bandpass'; bp.frequency.value = freq; bp.Q.value = 2.5;
      const g = actx.createGain(); g.gain.value = vol;
      src.connect(bp).connect(g).connect(actx.destination); src.start(when);
    };
    if (kind === 'capture') { knock(t, 950, 2.2); knock(t + 0.045, 650, 1.6); }
    else knock(t, 1150, 2);
    if (kind === 'check' || kind === 'win') {
      const o = actx.createOscillator(), g = actx.createGain();
      o.type = 'sine'; o.frequency.value = kind === 'win' ? 880 : 1320;
      g.gain.setValueAtTime(0.05, t + 0.02); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.22);
      o.connect(g).connect(actx.destination); o.start(t + 0.02); o.stop(t + 0.24);
    }
  } catch {}
}
