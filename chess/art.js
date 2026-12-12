// Original artwork for Second Look: move-label icons and the owl coach.

// ---------- Move-label icons (24×24, white glyph drawn on the label's colour) ----------
const W = 'fill="#fff"';
const S = 'fill="none" stroke="#fff" stroke-linecap="round" stroke-linejoin="round"';
const bang = x => `<rect x="${x - 1.6}" y="4.6" width="3.2" height="10" rx="1.6" ${W}/><circle cx="${x}" cy="18.4" r="1.85" ${W}/>`;
const query = x => `<path d="M${x - 3.3} 8.6a3.4 3.4 0 1 1 5.2 2.9c-1.3.8-1.9 1.5-1.9 2.9v.4" ${S} stroke-width="3.1"/><circle cx="${x}" cy="18.4" r="1.85" ${W}/>`;

export const ICONS = {
  brilliant: `${bang(8.6)}${bang(15.4)}`,
  great: bang(12),
  best: `<path d="M12 3.6l2.5 5.3 5.8.7-4.3 4 1.1 5.7L12 16.5l-5.1 2.8 1.1-5.7-4.3-4 5.8-.7z" ${W}/>`,
  excellent: `<path d="M8.2 10.6h-2a1 1 0 0 0-1 1v6.6a1 1 0 0 0 1 1h2zM9.8 19.2h6.9c1 0 1.8-.6 2-1.6l1.1-5c.3-1.3-.7-2.5-2-2.5h-3.7l.6-3.2c.2-1.1-.6-2.1-1.7-2.1h-.2l-3 5.1z" ${W}/>`,
  good: `<path d="M6.4 12.6l3.7 3.7 7.6-8" ${S} stroke-width="3.2"/>`,
  book: `<path d="M3.5 6.2c2.9-1.3 5.7-1.2 7.6.5v12c-1.9-1.5-4.7-1.6-7.6-.4zM20.5 6.2c-2.9-1.3-5.7-1.2-7.6.5v12c1.9-1.5 4.7-1.6 7.6-.4z" ${W}/>`,
  forced: `<path d="M5.5 12h11.2M12.6 7.2l4.8 4.8-4.8 4.8" ${S} stroke-width="3"/>`,
  inaccuracy: `${query(9.2)}${bang(16.4)}`,
  mistake: query(12),
  miss: `<circle cx="12" cy="12" r="6.6" ${S} stroke-width="2.6"/><path d="M5.2 18.8 18.8 5.2" ${S} stroke-width="2.6"/>`,
  blunder: `${query(8.4)}${query(15.8)}`,
};
export const icon = key => `<svg viewBox="0 0 24 24" aria-hidden="true">${ICONS[key]}</svg>`;

// ---------- The owl coach ----------
// Moods: happy, excited, neutral, hmm, worried, shocked.
export function coachSvg(mood = 'neutral') {
  const eyeL = 22, eyeR = 42, eyeY = 30;
  let eyes = '', brows = '', extra = '', beak = '<path d="M29.4 36.4h5.2L32 40.6z" fill="#f0a93b"/>';
  const ring = `<circle cx="${eyeL}" cy="${eyeY}" r="9.2" fill="#fff"/><circle cx="${eyeR}" cy="${eyeY}" r="9.2" fill="#fff"/>`;
  const pupils = (r, dx = 0, dy = 0) => `<circle cx="${eyeL + dx}" cy="${eyeY + dy}" r="${r}" fill="#262522"/><circle cx="${eyeR + dx}" cy="${eyeY + dy}" r="${r}" fill="#262522"/>
    <circle cx="${eyeL + dx + r * .35}" cy="${eyeY + dy - r * .4}" r="${r * .32}" fill="#fff"/><circle cx="${eyeR + dx + r * .35}" cy="${eyeY + dy - r * .4}" r="${r * .32}" fill="#fff"/>`;
  const brow = (x, tilt, y = 18.5) => `<path d="M${x - 6} ${y + tilt}L${x + 6} ${y - tilt}" stroke="#2f4a1c" stroke-width="2.6" stroke-linecap="round"/>`;
  switch (mood) {
    case 'happy': // eyes smiling into arcs
      eyes = `<circle cx="${eyeL}" cy="${eyeY}" r="9.2" fill="#fff"/><circle cx="${eyeR}" cy="${eyeY}" r="9.2" fill="#fff"/>
        <path d="M${eyeL - 5} ${eyeY + 1.5}q5-6.5 10 0M${eyeR - 5} ${eyeY + 1.5}q5-6.5 10 0" fill="none" stroke="#262522" stroke-width="3" stroke-linecap="round"/>`;
      break;
    case 'excited':
      eyes = ring + pupils(5.2);
      brows = brow(eyeL, -1.5, 16.5) + brow(eyeR, 1.5, 16.5);
      extra = `<path d="M54 9l1.3 3.2 3.2 1.3-3.2 1.3L54 18l-1.3-3.2-3.2-1.3 3.2-1.3zM8.5 8l.9 2.2 2.2.9-2.2.9-.9 2.2-.9-2.2-2.2-.9 2.2-.9z" fill="#ffd34d"/>`;
      beak = '<path d="M29 36.2h6l-3 5.6z" fill="#f0a93b"/><path d="M30.6 38.4h2.8l-1.4 2.2z" fill="#b8591a"/>';
      break;
    case 'hmm':
      eyes = ring + pupils(3.6, 2.2, -1.2);
      brows = brow(eyeL, 0, 18.8) + brow(eyeR, 2.4, 17.2);
      break;
    case 'worried':
      eyes = ring + pupils(3.6, 0, 1.2);
      brows = brow(eyeL, -2.6, 18.6) + brow(eyeR, 2.6, 18.6);
      extra = '<path d="M52.5 20.5c1.6 2.4 2.4 3.9 2.4 5a2.4 2.4 0 0 1-4.8 0c0-1.1.8-2.6 2.4-5z" fill="#7cc6f2"/>';
      break;
    case 'shocked':
      eyes = ring + pupils(2.3);
      brows = brow(eyeL, -1, 15.4) + brow(eyeR, 1, 15.4);
      beak = '<ellipse cx="32" cy="39" rx="2.6" ry="3.2" fill="#b8591a"/><path d="M29.4 35.6h5.2l-1 1.6h-3.2z" fill="#f0a93b"/>';
      break;
    default:
      eyes = ring + pupils(3.8);
  }
  return `<svg viewBox="0 0 64 64" aria-hidden="true">
    <path d="M14 13 9.5 4.5l10 5.5zM50 13l4.5-8.5-10 5.5z" fill="#4e7a2f"/>
    <path d="M32 7C17 7 9 17.5 9 31.5 9 47 19 58 32 58s23-11 23-26.5C55 17.5 47 7 32 7z" fill="#6c9a3f"/>
    <path d="M32 31c-9.5 0-15 7-15 14.5C17 53 23.5 57 32 57s15-4 15-11.5C47 38 41.5 31 32 31z" fill="#cfe2a8"/>
    <path d="M25 45.5q3.5 2.4 7 0 3.5 2.4 7 0M27.5 50.5q2.25 1.8 4.5 0 2.25 1.8 4.5 0" fill="none" stroke="#a5c278" stroke-width="1.6" stroke-linecap="round"/>
    <path d="M9.3 33c-.3 6.5 1.5 12.6 5.2 16.7 1-5.8.6-11.6-1.7-16.8zM54.7 33c.3 6.5-1.5 12.6-5.2 16.7-1-5.8-.6-11.6 1.7-16.8z" fill="#4e7a2f"/>
    ${eyes}${brows}${beak}${extra}
  </svg>`;
}

// Which face the coach makes for each move label.
export const MOOD = {
  brilliant: 'excited', great: 'excited', best: 'happy', excellent: 'happy', good: 'happy',
  book: 'neutral', forced: 'neutral', inaccuracy: 'hmm', mistake: 'worried', miss: 'worried', blunder: 'shocked',
};
