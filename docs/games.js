// Games at the game stone (the low south wall of the courtyard): Rooken plays visitors over the wall.
// Loaded by keep.html when a game is on. Everything a game needs lives in its entry in GAMES:
//   start()                      the opening position (side 0 moves first)
//   legal(pos)                   the moves the side to move may make
//   play(pos, move)              the position after a move (pure: pos is never changed)
//   over(pos)                    null while it goes on; { winner: 0 | 1 | null (a draw), line? } at the end
//   think(pos, strength, rng)    Rooken's move: { move, ms (how long he sits over it), slip (he knows a better one) }
//   moment(before, move, after)  what a move meant, for his voice ('' when nothing much): see MOMENTS
//   describe(pos, his)           the board in words, for his voice ('his' = the side he plays)
//   panel.draw / panel.pick      the parchment board over the keep (2D canvas), and which move a click means
//   table(THREE)                 the same position on the stone in 3D: { group, sync(pos, now), cell(move) }
// The server only keeps the list of moves; every screen replays them, so all of them agree.
// Strength (0-1) comes from the server: his skill at the game, his rest and his mood.

const rngOf = seed => () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
export const replay = (game, moves) => moves.reduce((p, m) => game.play(p, m), game.start());

// What a move can mean (for his voice; the server decides whether it is worth a line)
export const MOMENTS = {
  win: 'won the game', draw: 'the game ended in a draw', fork: 'made two threats at once',
  block: 'blocked a line just in time', missed_block: 'left a line open that wins next move',
  missed_win: 'had a winning move and did not take it', threat: 'threatens to win next move',
};

// ------------------------------------------------------------------ ink on parchment (the panel)
export const INK = { visitor: '#24324e', rooken: '#7a2c1a', grid: '#3b2a1a', faint: 'rgba(59,42,26,.25)' };
// a hand-drawn line: a slight bow and a pen that swells a little in the middle
export function inkLine(ctx, x1, y1, x2, y2, seed, width = 3, color = INK.grid, p = 1) {
  const r = rngOf(seed * 7919 + 13);
  const mx = (x1 + x2) / 2, my = (y1 + y2) / 2, len = Math.hypot(x2 - x1, y2 - y1) || 1;
  const bow = (r() - .5) * len * .05, nx = -(y2 - y1) / len, ny = (x2 - x1) / len;
  const cx = mx + nx * bow, cy = my + ny * bow;
  const steps = Math.max(2, Math.ceil(len / 6 * p));
  ctx.strokeStyle = color; ctx.lineCap = 'round';
  let px = x1, py = y1;
  for (let i = 1; i <= steps; i++) {
    const t = i / steps * p, u = 1 - t;
    const x = u * u * x1 + 2 * u * t * cx + t * t * x2, y = u * u * y1 + 2 * u * t * cy + t * t * y2;
    ctx.lineWidth = width * (.75 + .45 * Math.sin(Math.PI * t));
    ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(x, y); ctx.stroke();
    px = x; py = y;
  }
}
export function inkRing(ctx, x, y, rad, seed, width = 3, color = INK.grid, p = 1) {
  const r = rngOf(seed * 104729 + 7), a0 = r() * Math.PI * 2, sweep = Math.PI * 2.12 * p;
  const squash = .9 + r() * .15, steps = Math.max(3, Math.ceil(sweep * rad / 5));
  ctx.strokeStyle = color; ctx.lineCap = 'round';
  let px, py;
  for (let i = 0; i <= steps; i++) {
    const a = a0 + sweep * i / steps, rr = rad * (1 + .04 * Math.sin(a * 3 + seed));
    const qx = x + Math.cos(a) * rr, qy = y + Math.sin(a) * rr * squash;
    if (i) { ctx.lineWidth = width * (.7 + .5 * Math.sin(Math.PI * i / steps)); ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(qx, qy); ctx.stroke(); }
    px = qx; py = qy;
  }
}

// ------------------------------------------------------------------ tic-tac-toe
const LINES = [[0, 1, 2], [3, 4, 5], [6, 7, 8], [0, 3, 6], [1, 4, 7], [2, 5, 8], [0, 4, 8], [2, 4, 6]];
const tttWinner = b => { for (const l of LINES) if (b[l[0]] !== null && b[l[0]] === b[l[1]] && b[l[1]] === b[l[2]]) return { winner: b[l[0]], line: l }; return null; };
// cells where `side` would complete a line right now
const tttThreats = (b, side) => [...Array(9).keys()].filter(i => b[i] === null && LINES.some(l => l.includes(i) && l.every(j => j === i || b[j] === side)));
// perfect-play value of the position for the side to move: +1 win, 0 draw, -1 loss (sooner wins score higher)
const tttMemo = new Map();
function tttValue(b, turn) {
  const key = b.map(v => v === null ? '.' : v).join('') + turn;
  if (tttMemo.has(key)) return tttMemo.get(key);
  const w = tttWinner(b);
  let v;
  if (w) v = w.winner === turn ? 1 : -1;
  else if (b.every(x => x !== null)) v = 0;
  else {
    v = -2;
    for (let i = 0; i < 9; i++) if (b[i] === null) {
      b[i] = turn; v = Math.max(v, -tttValue(b, 1 - turn) * .95); b[i] = null;
    }
  }
  tttMemo.set(key, v);
  return v;
}

export const tictactoe = {
  id: 'tictactoe', name: 'Tic-tac-toe', marks: ['X', 'O'],
  rules: {
    goal: 'Get three of your marks in a row: across, down or corner to corner.',
    how: ['Whoever goes first draws X; the other draws O.', 'Take turns marking one empty square.',
          'Three in a row wins. A full board with no row is a draw.'],
    tip: 'With careful play on both sides it is always a draw, so it comes down to who slips first.',
  },
  start: () => ({ b: Array(9).fill(null), turn: 0, n: 0 }),
  legal: pos => tttWinner(pos.b) ? [] : [...Array(9).keys()].filter(i => pos.b[i] === null),
  play(pos, m) { const b = pos.b.slice(); b[m] = pos.turn; return { b, turn: 1 - pos.turn, n: pos.n + 1, last: m }; },
  over(pos) { return tttWinner(pos.b) || (pos.b.every(x => x !== null) ? { winner: null } : null); },
  // He sees the whole game, but a tired or low knight slips: with chance (1 - strength) he goes with a
  // move that only looks fine (a slip). A win on the board he nearly always sees; he misses one only when very weary.
  think(pos, strength, rng = Math.random) {
    const moves = this.legal(pos), side = pos.turn;
    const score = m => { const b = pos.b.slice(); b[m] = side; return -tttValue(b, 1 - side) * .95; };
    const scored = moves.map(m => [m, score(m)]).sort((a, b) => b[1] - a[1]);
    const best = scored[0][1], top = scored.filter(s => s[1] >= best - 1e-6);
    const wins = tttThreats(pos.b, side);
    let move;
    if (wins.length && rng() < .55 + .45 * Math.max(strength, .8)) move = wins[Math.floor(rng() * wins.length)];
    else if (rng() < strength || top.length === scored.length) move = top[Math.floor(rng() * top.length)][0];
    else { const rest = scored.filter(s => s[1] < best - 1e-6); move = rest[Math.floor(rng() * rest.length)][0]; }
    const empty = pos.b.filter(x => x === null).length;
    const ms = pos.n === 0 ? 1400 + rng() * 900 : 1600 + empty * 260 + rng() * 1500;
    return { move, ms, slip: score(move) < best - 1e-6 };
  },
  moment(before, m, after) {
    const side = before.turn, other = 1 - side, end = this.over(after);
    if (end) return end.winner === null ? 'draw' : 'win';
    const hadWin = tttThreats(before.b, side), theyHad = tttThreats(before.b, other);
    if (hadWin.length && !hadWin.includes(m)) return 'missed_win';
    if (theyHad.length && theyHad.includes(m) && theyHad.length === 1) return 'block';
    if (theyHad.length && !theyHad.includes(m)) return 'missed_block';
    const now = tttThreats(after.b, side);
    if (now.length >= 2) return 'fork';
    if (now.length === 1) return 'threat';
    return '';
  },
  describe(pos, his) {
    const mark = s => this.marks[s];
    const rows = [0, 1, 2].map(r => ' ' + [0, 1, 2].map(c => { const v = pos.b[r * 3 + c]; return v === null ? '.' : mark(v); }).join(' | '));
    return `${rows.join('\n')}\n(You draw ${mark(his)}, the visitor draws ${mark(1 - his)}. The top row is the one nearest you.)`;
  },
  moveText: m => ['top left', 'top middle', 'top right', 'middle left', 'centre', 'middle right', 'bottom left', 'bottom middle', 'bottom right'][m],
  panel: {
    // square board; top row = his side of the stone (the panel shows it as the visitor sees it)
    layout: (w, h) => { const s = Math.min(w, h) * .86, x0 = (w - s) / 2, y0 = (h - s) / 2; return { s, x0, y0, c: s / 3 }; },
    draw(ctx, w, h, pos, ui) {
      const { x0, y0, c } = this.layout(w, h), s = 3 * c;
      ctx.clearRect(0, 0, w, h);
      for (let i = 1; i < 3; i++) {
        inkLine(ctx, x0 + c * i + (i - 1.5) * 2, y0 + 6, x0 + c * i - (i - 1.5) * 3, y0 + s - 4, 11 + i, 3.2);
        inkLine(ctx, x0 + 4, y0 + c * i - (i - 1.5) * 3, x0 + s - 6, y0 + c * i + (i - 1.5) * 2, 23 + i, 3.2);
      }
      if (ui.hover != null && pos.b[ui.hover] === null) {
        ctx.fillStyle = 'rgba(122,92,48,.12)';
        ctx.fillRect(x0 + (ui.hover % 3) * c + 8, y0 + Math.floor(ui.hover / 3) * c + 8, c - 16, c - 16);
      }
      for (let i = 0; i < 9; i++) {
        const v = pos.b[i];
        if (v === null) continue;
        const cx = x0 + (i % 3 + .5) * c, cy = y0 + (Math.floor(i / 3) + .5) * c, r = c * .3;
        const color = ui.colors[v], p = ui.grow?.cell === i ? ui.grow.p : 1, seed = i * 31 + v * 7 + 3;
        if (v === 0) {
          inkLine(ctx, cx - r, cy - r, cx + r, cy + r, seed, 4, color, Math.min(1, p * 2));
          if (p > .5) inkLine(ctx, cx + r, cy - r, cx - r, cy + r, seed + 1, 4, color, (p - .5) * 2);
        } else inkRing(ctx, cx, cy, r * 1.05, seed, 4, color, p);
      }
      const end = tictactoe.over(pos);
      if (end?.line && ui.strike != null) {
        const [a, , b] = end.line, at = k => [x0 + (k % 3 + .5) * c, y0 + (Math.floor(k / 3) + .5) * c];
        const [ax, ay] = at(a), [bx, by] = at(b), dx = (bx - ax) * .16, dy = (by - ay) * .16;
        inkLine(ctx, ax - dx, ay - dy, bx + dx, by + dy, 77, 5, ui.colors[end.winner], ui.strike);
      }
    },
    pick(x, y, w, h, pos) {
      const { x0, y0, c } = this.layout(w, h);
      const col = Math.floor((x - x0) / c), row = Math.floor((y - y0) / c);
      if (col < 0 || col > 2 || row < 0 || row > 2) return null;
      const i = row * 3 + col;
      return pos.b[i] === null ? i : null;
    },
  },
  // On the stone: a chalk grid, chalk crosses and rings. Board-local: +z toward the road (the visitor),
  // x to the visitor's right; row 0 (the top of the panel) is the row nearest Rooken.
  CELL: .12,
  cell(m) { return [((m % 3) - 1) * this.CELL, (Math.floor(m / 3) - 1) * this.CELL]; },
  table(THREE) {
    const g = new THREE.Group(), C = this.CELL;
    const chalk = new THREE.MeshStandardMaterial({ color: 0xe9e4d6, roughness: 1 });
    const stroke = (len, w = .009) => new THREE.Mesh(new THREE.BoxGeometry(len, .004, w), chalk);
    for (const i of [-.5, .5]) {
      const a = stroke(C * 3.05); a.position.set(0, .002, i * C); a.rotation.y = i * .02; g.add(a);
      const b = stroke(C * 3.05); b.rotation.y = Math.PI / 2 + i * .025; b.position.set(i * C, .002, 0); g.add(b);
    }
    const marks = [];
    for (let m = 0; m < 9; m++) {
      const [x, z] = this.cell(m), cross = new THREE.Group(), ring = new THREE.Mesh(new THREE.TorusGeometry(C * .3, .0055, 4, 18), chalk);
      for (const s of [1, -1]) { const k = stroke(C * .78, .011); k.rotation.y = s * Math.PI / 4; cross.add(k); }
      ring.rotation.x = -Math.PI / 2;
      for (const o of [cross, ring]) { o.position.set(x, .003, z); o.visible = false; o.scale.setScalar(.001); g.add(o); }
      marks.push({ cross, ring, since: 0 });
    }
    return {
      group: g,
      sync(pos, now) {
        for (let m = 0; m < 9; m++) {
          const k = marks[m], v = pos.b[m];
          if (v === null) { k.cross.visible = k.ring.visible = false; k.since = 0; continue; }
          if (!k.since) k.since = now;
          const o = v === 0 ? k.cross : k.ring;
          (v === 0 ? k.ring : k.cross).visible = false;
          o.visible = true; o.scale.setScalar(Math.min(1, .2 + (now - k.since) / 350));
        }
      },
    };
  },
};

export const GAMES = { tictactoe };
