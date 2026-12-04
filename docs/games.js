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

// ================================================================== shared by the board games
// Board-local 3D (the table): metres, x to the visitor's right, +z toward the road (the visitor), y up from
// the stone's top; -z is Rooken's side. 'his' is the side Rooken plays (0 moves first); a board turns so the
// pieces he starts with are on his side of the stone, and the parchment shows it as the visitor sees it.
// A game with pieces adds to the entry:
//   clicks(move)                  the points a visitor clicks to make it, in order (the panel walks them through)
//   steps(move, before, his)      his hand's path on the stone: [{ at: [x, z], pick?, take?, put?, to? }]
//   hint(pos, sel)                what the visitor's turn asks of them
//   panel.layout / xy / spot / pieces / motion   (see drawBoard)
const ease = x => x * x * (3 - 2 * x);
const clock = () => performance.now();
const lastOf = a => a[a.length - 1];

// ---- his look-ahead: negamax with alpha-beta, a pass deeper each time while there's time (the last whole
// pass counts). evaluate(pos) scores a position for the side to move; noisy(pos) asks for a few plies more
// (a capture hanging), so he doesn't stop looking in the middle of an exchange.
function lookAhead(game, pos, depth, evaluate, budget = 70) {
  const t0 = clock(), WIN = 1e5;
  let nodes = 0, out = false;
  const nega = (p, d, a, b, ply) => {
    const end = game.over(p);
    if (end) return end.winner === null ? 0 : end.winner === p.turn ? WIN - ply : ply - WIN;
    if (d <= 0 && !(d > -4 && game.noisy?.(p))) return evaluate(p);
    if (!(++nodes & 255) && clock() - t0 > budget) out = true;
    if (out) return evaluate(p);
    let best = -Infinity;
    for (const m of game.legal(p)) {
      const v = -nega(game.play(p, m), d - 1, -b, -a, ply + 1);
      if (v > best) best = v;
      if (v > a) a = v;
      if (a >= b) break;
    }
    return best;
  };
  let scored = game.legal(pos).map(m => [m, 0]);
  for (let d = 1; d <= depth; d++) {
    const next = [];
    let best = -Infinity;
    for (const [m] of scored) {      // (scores within reach of the best come out exact: a slip picks among those)
      const v = -nega(game.play(pos, m), d - 1, -Infinity, -(best - 320), 1);
      next.push([m, v]); if (v > best) best = v;
    }
    if (out && d > 1) break;
    scored = next.sort((x, y) => y[1] - x[1]);
    if (out || Math.abs(best) > WIN - 500) break;
  }
  return scored;
}
// His move, from how well he plays right now (0-1): he looks further ahead when fresh, and now and then
// (more often when tired or low) goes with a move that only looks fine: one of the next few, never one that
// loses outright.
function choose(game, pos, strength, rng, depth, evaluate) {
  const moves = game.legal(pos);
  if (moves.length === 1) return { move: moves[0], slip: false, forced: true };
  const d = Math.max(1, Math.round(depth[0] + (depth[1] - depth[0]) * strength));
  const scored = lookAhead(game, pos, d, evaluate), best = scored[0][1];
  const top = scored.filter(s => s[1] >= best - 4);
  let pick = top[Math.floor(rng() * top.length)];
  if (rng() > .45 + .55 * strength) {
    const near = scored.filter(s => s[1] < best - 4 && s[1] >= best - (40 + 260 * (1 - strength)) && s[1] > -9e4);
    if (near.length) pick = near[Math.floor(rng() * Math.min(3, near.length))];
  }
  return { move: pick[0], slip: pick[1] < best - 4, forced: false };
}
const sitsOver = (n, forced, rng) => forced ? 800 + rng() * 600 : 1500 + Math.min(n, 16) * 110 + rng() * 1800;
const memo = gen => { const seen = new WeakMap(); return p => { let v = seen.get(p); if (!v) seen.set(p, v = gen(p)); return v; }; };

// ---- moves made by clicking points in turn: { move } once the clicks so far make a whole one,
// { sel } while it's still being made (the points chosen so far; [] to start over)
export function clickPick(game, pos, sel, id) {
  if (id == null) return { sel: [] };
  if (sel.length && id === lastOf(sel)) return { sel: sel.slice(0, -1) };   // the same point again: take that pick back
  const moves = game.legal(pos);
  for (const s of [[...sel, id], [id]]) {
    const fit = moves.filter(m => { const c = game.clicks(m); return c.length >= s.length && s.every((v, i) => c[i] === v); });
    if (!fit.length) continue;
    const done = fit.find(m => game.clicks(m).length === s.length);
    if (done && s.length === 1 && sel.length) return { sel };   // (a stray click mid-move never makes a different whole move)
    return done ? { move: done } : { sel: s };
  }
  return { sel: [] };
}
export const nextClicks = (game, pos, sel) => new Set(game.legal(pos).map(m => game.clicks(m))
  .filter(c => c.length > sel.length && sel.every((v, i) => c[i] === v)).map(c => c[sel.length]));

// ---- on the parchment
function inkStone(ctx, x, y, r, color, seed, o = {}) {
  const a = o.alpha ?? 1;
  ctx.save();
  if (!o.hollow) {
    ctx.globalAlpha = a * .4; ctx.fillStyle = color;
    ctx.beginPath(); ctx.arc(x, y, r * .97, 0, Math.PI * 2); ctx.fill();
  }
  ctx.globalAlpha = a;
  inkRing(ctx, x, y, r, seed, o.hollow ? 3.2 : 2.4, color);
  if (o.king) inkRing(ctx, x, y, r * .5, seed + 5, 2.2, color);
  if (o.fox) for (const s of [-1, 1]) {   // two ears
    inkLine(ctx, x + s * r * .62, y - r * .72, x + s * r * .5, y - r * 1.38, seed + s, 2.4, color);
    inkLine(ctx, x + s * r * .5, y - r * 1.38, x + s * r * .12, y - r * .98, seed + 3 * s, 2.4, color);
  }
  ctx.restore();
}
// A board game on the parchment: the board (cached), the points the visitor may click next, the one under the
// pointer, what they've picked, and the pieces; the latest move glides along its way (ui.grow, ui.prev).
function drawBoard(game, ctx, w, h, pos, ui, paintBoard) {
  const P = game.panel, L = P.layout(w, h), his = ui.his ?? 1;
  ctx.clearRect(0, 0, w, h);
  const key = `${w}x${h}:${his}`;
  if (P.bgKey !== key) {
    P.bg = Object.assign(document.createElement('canvas'), { width: w, height: h });
    paintBoard(P.bg.getContext('2d'), L, his); P.bgKey = key;
  }
  ctx.drawImage(P.bg, 0, 0);
  const sel = ui.sel || [], r = L.r;
  if (ui.mine) {
    for (const id of nextClicks(game, pos, sel)) {
      const [x, y] = P.xy(id, L, his);
      ctx.fillStyle = id === ui.hover ? 'rgba(122,92,48,.2)' : 'rgba(122,92,48,.11)';
      ctx.beginPath(); ctx.arc(x, y, id === ui.hover ? r * 1.15 : r * .55, 0, Math.PI * 2); ctx.fill();
    }
  }
  let list = P.pieces(pos, L, his);
  if (ui.grow && ui.prev) {
    const mo = P.motion(ui.grow.cell), p = ease(ui.grow.p), before = P.pieces(ui.prev, L, his);
    for (const id of mo.gone) {
      const q = before.find(z => z.id === id);
      if (q) inkStone(ctx, q.x, q.y, r, ui.colors[q.side], q.id * 7 + 1, { ...q, alpha: 1 - p });
    }
    list = list.map(q => {
      if (q.id !== mo.to) return q;
      if (mo.from == null) return { ...q, alpha: p };
      const pts = [mo.from, ...mo.via, mo.to].map(id => P.xy(id, L, his));
      const at = (pts.length - 1) * p, i = Math.min(pts.length - 2, Math.floor(at)), u = at - i;
      return { ...q, x: pts[i][0] + (pts[i + 1][0] - pts[i][0]) * u, y: pts[i][1] + (pts[i + 1][1] - pts[i][1]) * u };
    });
  }
  for (const q of list) inkStone(ctx, q.x, q.y, r, ui.colors[q.side], q.id * 7 + 1, q);
  for (const id of sel) {
    const [x, y] = P.xy(id, L, his);
    inkRing(ctx, x, y, r * 1.38, 91 + id, 2, INK.grid);
  }
}
const nearestSpot = (P, ids, x, y, L, his, reach) => {
  let best = null, d = reach;
  for (const id of ids) { const [px, py] = P.xy(id, L, his), e = Math.hypot(px - x, py - y); if (e < d) { d = e; best = id; } }
  return best;
};

// ---- on the stone: chalk drawn on a thin transparent sheet laid on the stone
function chalkBoard(THREE, size, cz, paint, res = 1024) {
  const cv = Object.assign(document.createElement('canvas'), { width: res, height: res });
  const ctx = cv.getContext('2d'), k = res / size, r = rngOf(Math.round(size * 1e4) + res);
  const P = (x, z) => [(x + size / 2) * k, (z - cz + size / 2) * k];
  const line = (x1, z1, x2, z2, w = .0055) => {
    const [a, b] = P(x1, z1), [c, d] = P(x2, z2), j = () => (r() - .5) * w * k * .45;
    ctx.lineCap = 'round';
    for (let pass = 0; pass < 3; pass++) {
      ctx.strokeStyle = `rgba(236,232,220,${.3 + r() * .14})`; ctx.lineWidth = w * k * (.65 + r() * .5);
      ctx.beginPath(); ctx.moveTo(a + j(), b + j()); ctx.lineTo(c + j(), d + j()); ctx.stroke();
    }
  };
  const dot = (x, z, rad = .006) => {
    const [a, b] = P(x, z);
    ctx.fillStyle = 'rgba(236,232,220,.55)'; ctx.beginPath(); ctx.arc(a, b, rad * k, 0, Math.PI * 2); ctx.fill();
  };
  paint({ ctx, k, P, line, dot, r });
  ctx.globalCompositeOperation = 'destination-out';   // chalk is grainy
  for (let i = 0; i < res * 7; i++) { ctx.fillStyle = `rgba(0,0,0,${.25 + r() * .55})`; ctx.fillRect(r() * res, r() * res, 1 + r() * 2.5, 1 + r() * 2.5); }
  ctx.globalCompositeOperation = 'source-over';
  const tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 4;
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(size, size),
    new THREE.MeshStandardMaterial({ map: tex, transparent: true, roughness: 1, depthWrite: false }));
  mesh.rotation.x = -Math.PI / 2; mesh.position.set(0, .0012, cz); mesh.receiveShadow = true;
  return mesh;
}
// pieces to set on it: river pebbles, flat draughtsmen, a carved fox and geese (side 0: dark, side 1: pale)
function pieceKit(THREE) {
  const std = (color, roughness = .6) => new THREE.MeshStandardMaterial({ color, roughness });
  const M = { 0: std(0x3a3d43, .5), 1: std(0xd9d1be, .7), fox: std(0x9b4a22, .55), goose: std(0xebe6d8, .75),
              beak: std(0xc8892c), eye: std(0x1c1a18, .4) };
  const G = { pebble: new THREE.SphereGeometry(.019, 14, 9), disc: new THREE.CylinderGeometry(.021, .0215, .009, 22),
              rim: new THREE.TorusGeometry(.0165, .0016, 4, 22) };
  const mesh = (geo, mat, at = [0, 0, 0], scale = [1, 1, 1], rot = [0, 0, 0]) => {
    const m = new THREE.Mesh(geo, mat); m.position.set(...at); m.scale.set(...scale); m.rotation.set(...rot);
    m.castShadow = true; return m;
  };
  return {
    pebble(side, seed) {
      const r = rngOf(seed * 9173 + 5), g = new THREE.Group();
      g.add(mesh(G.pebble, M[side], [0, .0085, 0], [1 + r() * .12, .46 + r() * .08, .9 + r() * .12], [0, r() * 6, 0]));
      return g;
    },
    disc(side, king) {
      const g = new THREE.Group();
      for (let i = 0; i < (king ? 2 : 1); i++) {
        g.add(mesh(G.disc, M[side], [0, .0045 + i * .0092, 0]));
        g.add(mesh(G.rim, M[side], [0, .0092 + i * .0092, 0], [1, 1, 1], [Math.PI / 2, 0, 0]));
      }
      return g;
    },
    fox() {   // facing -z (turn it with rotation.y)
      const g = new THREE.Group();
      g.add(mesh(new THREE.SphereGeometry(.016, 12, 8), M.fox, [0, .014, .004], [1, .95, 1.25]));
      g.add(mesh(new THREE.SphereGeometry(.011, 12, 8), M.fox, [0, .032, -.01]));
      g.add(mesh(new THREE.ConeGeometry(.006, .016, 8), M.fox, [0, .029, -.024], [1, 1, 1], [-Math.PI / 2 - .2, 0, 0]));
      for (const s of [-1, 1]) {
        g.add(mesh(new THREE.ConeGeometry(.0045, .012, 6), M.fox, [s * .0065, .045, -.008], [1, 1, 1], [-.15, 0, s * -.3]));
        g.add(mesh(new THREE.SphereGeometry(.0017, 6, 4), M.eye, [s * .0058, .035, -.019]));
      }
      g.add(mesh(new THREE.SphereGeometry(.008, 10, 6), M.fox, [.006, .01, .022], [1, .8, 2.1], [0, .5, 0]));   // the tail curled round
      return g;
    },
    goose(seed) {   // facing -z
      const r = rngOf(seed * 31 + 7), g = new THREE.Group();
      g.add(mesh(new THREE.SphereGeometry(.0135, 12, 8), M.goose, [0, .012, .003], [1, .85, 1.35]));
      g.add(mesh(new THREE.CylinderGeometry(.0032, .0042, .022, 7), M.goose, [0, .026, -.01], [1, 1, 1], [-.25, 0, 0]));
      g.add(mesh(new THREE.SphereGeometry(.0055, 10, 7), M.goose, [0, .038, -.014]));
      g.add(mesh(new THREE.ConeGeometry(.0025, .008, 6), M.beak, [0, .037, -.022], [1, 1, 1], [-Math.PI / 2, 0, 0]));
      g.rotation.y = (r() - .5) * .3;
      return g;
    },
  };
}
// The pieces on the stone. pieces(pos, his) -> [{ key, side, kind, x, z, y?, face? }], make(kind, side, key) -> Object3D.
// When the position changes, a piece that has moved glides to its new place (paired by side with one that
// has gone), the rest go (a quick shrink) or come (a quick swell). While his hand is on a move (carry:
// { steps, k (how many points it has touched), hand: [x, y, z] }), what he has picked up follows his hand
// and what he has put down stays where he put it.
function pieceTable(THREE, { board, pieces, make }) {
  const group = new THREE.Group(), recs = new Map();
  if (board) group.add(board);
  let last = null;
  const drop = r => { group.remove(r.obj); recs.delete(r.key); };
  return {
    group,
    sync(pos, t, carry, his = 1) {
      const list = pieces(pos, his), want = new Map(list.map(p => [p.key, p]));
      if (pos !== last) {
        const first = last === null;
        last = pos;
        const gone = [...recs.values()].filter(r => !r.out && !want.has(r.key));
        for (const r of gone) r.out = t;
        for (const p of list) {
          let r = recs.get(p.key);
          if (r && !r.out) {
            if (r.kind !== p.kind) { group.remove(r.obj); r.obj = make(p.kind, p.side, p.key); r.kind = p.kind; group.add(r.obj); }
            continue;
          }
          if (r) drop(r);
          const j = first ? -1 : gone.findIndex(g => g.side === p.side);
          let from = null, obj = null;
          if (j >= 0) {
            const g = gone.splice(j, 1)[0];
            recs.delete(g.key); from = g.at.slice();
            if (g.kind === p.kind) obj = g.obj; else group.remove(g.obj);
          }
          if (!obj) { obj = make(p.kind, p.side, p.key); group.add(obj); }
          obj.scale.setScalar(1);
          const to = [p.x, p.y || 0, p.z], dist = from ? Math.hypot(to[0] - from[0], to[2] - from[2]) : 0;
          r = { key: p.key, kind: p.kind, side: p.side, obj, at: from || to, from: dist > .002 ? from : null, t0: t,
                dur: 260 + dist * 1500, born: from || first ? 0 : t, out: 0 };
          recs.set(p.key, r);
        }
      }
      let held = [];
      const put = new Map();
      if (carry) {
        let hand = [];
        for (let i = 0; i < carry.k; i++) {
          const s = carry.steps[i];
          for (const key of [].concat(s.pick ?? [], s.take ?? [])) hand.push(key);
          if (s.put) { hand.forEach((key, j) => put.set(key, s.to?.[j] || [s.at[0], j * .009, s.at[1]])); hand = []; }
        }
        held = hand;
      }
      for (const r of [...recs.values()]) {
        if (r.out) {
          const s = 1 - (t - r.out) / 260;
          if (s <= 0) drop(r); else r.obj.scale.setScalar(s);
          continue;
        }
        const p = want.get(r.key), h = held.indexOf(r.key);
        let at;
        if (h >= 0 && carry.hand) at = [carry.hand[0], carry.hand[1] + h * .01, carry.hand[2]];
        else if (put.has(r.key)) at = put.get(r.key);
        else if (r.from) {
          const u = Math.min(1, (t - r.t0) / r.dur), e = ease(u), to = [p.x, p.y || 0, p.z];
          at = r.from.map((v, i) => v + (to[i] - v) * e); at[1] += Math.sin(u * Math.PI) * .022;
          if (u >= 1) r.from = null;
        } else at = [p.x, p.y || 0, p.z];
        r.at = at; r.obj.position.set(...at);
        if (p.face !== undefined && h < 0) r.obj.rotation.y = p.face;
        if (r.born) { const s = Math.min(1, .3 + (t - r.born) / 230); r.obj.scale.setScalar(s); if (s >= 1) r.born = 0; }
      }
    },
  };
}
// little heaps beside the board: stones still to place, and what each player has taken (j: which one)
const heap = (x0, z0, dx, j, per = 3, gap = .04) => [x0 + dx * (j % per) * gap, z0 + Math.floor(j / per) * gap * Math.sign(z0)];

// ------------------------------------------------------------------ nine men's morris
const MM_AT = [[0, 0], [3, 0], [6, 0], [1, 1], [3, 1], [5, 1], [2, 2], [3, 2], [4, 2], [0, 3], [1, 3], [2, 3],
               [4, 3], [5, 3], [6, 3], [2, 4], [3, 4], [4, 4], [1, 5], [3, 5], [5, 5], [0, 6], [3, 6], [6, 6]];   // [column, row]
const MM_LINES = [[0, 1, 2], [3, 4, 5], [6, 7, 8], [9, 10, 11], [12, 13, 14], [15, 16, 17], [18, 19, 20], [21, 22, 23],
                  [0, 9, 21], [3, 10, 18], [6, 11, 15], [1, 4, 7], [16, 19, 22], [8, 12, 17], [5, 13, 20], [2, 14, 23]];
const MM_ADJ = MM_AT.map(() => []), MM_OF = MM_AT.map(() => []);
for (const l of MM_LINES) {
  for (const i of l) MM_OF[i].push(l);
  for (let k = 0; k < 2; k++) { MM_ADJ[l[k]].push(l[k + 1]); MM_ADJ[l[k + 1]].push(l[k]); }
}
const MM_ALL = [...MM_AT.keys()];
const mmCount = (b, s) => { let n = 0; for (const v of b) if (v === s) n++; return n; };
const mmInMill = (b, i) => MM_OF[i].some(l => l.every(j => b[j] === b[i]));
const mmMakes = (b, from, to, s) => MM_OF[to].some(l => l.every(j => j === to || (j !== from && b[j] === s)));
function mmSteps(b, hand, s) {     // [from (null: from the hand), to] for side s, takes aside
  const out = [];
  if (hand[s] > 0) { for (let i = 0; i < 24; i++) if (b[i] === null) out.push([null, i]); return out; }
  const fly = mmCount(b, s) === 3;
  for (let f = 0; f < 24; f++) if (b[f] === s) for (const t of fly ? MM_ALL : MM_ADJ[f]) if (b[t] === null) out.push([f, t]);
  return out;
}
const mmCloses = (p, s) => mmSteps(p.b, p.hand, s).filter(([f, t]) => mmMakes(p.b, f, t, s));
const mmGen = memo(pos => {
  const s = pos.turn, o = 1 - s, b = pos.b, out = [], enemy = [];
  for (let i = 0; i < 24; i++) if (b[i] === o) enemy.push(i);
  const free = enemy.filter(i => !mmInMill(b, i)), victims = free.length ? free : enemy;
  for (const [f, t] of mmSteps(b, pos.hand, s)) {
    const m = f === null ? { to: t } : { from: f, to: t };
    if (mmMakes(b, f, t, s) && victims.length) for (const v of victims) out.push({ ...m, take: v });
    else out.push(m);
  }
  return out;
});
const MM_S = .072, MM_Z = .02;
const mm3 = i => [(MM_AT[i][0] - 3) * MM_S, (MM_AT[i][1] - 3) * MM_S + MM_Z];
const mmReserve = (me, j) => me ? heap(-.31, -.13, -1, j) : heap(.31, .17, 1, j);       // to each player's right
const mmTaken = (me, j) => me ? heap(-.31, -.02, 1, j, 3, -.04) : heap(-.31, .17, -1, j);   // his beside his heap, the visitor's on their left
const mmTakenBy = (pos, s) => 9 - pos.hand[1 - s] - mmCount(pos.b, 1 - s);

export const morris = {
  id: 'morris', name: "Nine men's morris", marks: ['dark stones', 'pale stones'],
  rules: {
    goal: 'Make mills, three of your stones in a row along a line, to take his stones. Bring him down to two, or leave him no move.',
    how: ['Each side has nine stones. A coin decides who plays dark; dark goes first.',
          'First, take turns placing a stone on any empty point.',
          'Make a mill and you take one of his stones: any not in a mill of his own, unless all of them are.',
          'Once all are placed, take turns sliding a stone along a line to the next empty point.',
          'Down to three stones, you fly: a stone may jump to any empty point.',
          'Two stones left, or no move to make, and you lose. Fifty moves without a mill once all are placed is a draw.'],
    tip: 'A stone that can swing out of a mill and back again takes a stone every other move.',
  },
  start: () => ({ b: Array(24).fill(null), hand: [9, 9], turn: 0, n: 0, quiet: 0 }),
  legal(pos) { return this.over(pos) ? [] : mmGen(pos); },
  play(pos, m) {
    const b = pos.b.slice(), hand = pos.hand.slice(), s = pos.turn;
    if (m.from != null) b[m.from] = null; else hand[s]--;
    b[m.to] = s;
    if (m.take != null) b[m.take] = null;
    const placing = hand[0] + hand[1] > 0;
    return { b, hand, turn: 1 - s, n: pos.n + 1, quiet: m.take != null || placing ? 0 : pos.quiet + 1, last: m };
  },
  over(pos) {
    for (const side of [pos.turn, 1 - pos.turn]) if (pos.hand[side] + mmCount(pos.b, side) < 3) return { winner: 1 - side };
    if (!mmGen(pos).length) return { winner: 1 - pos.turn };
    if (pos.quiet >= 50 || pos.n >= 200) return { winner: null };
    return null;
  },
  evaluate(p) {
    const s = p.turn, o = 1 - s, b = p.b, cs = mmCount(b, s), co = mmCount(b, o);
    let v = (p.hand[s] + cs - p.hand[o] - co) * 100;
    for (const l of MM_LINES) {
      let a = 0, c = 0;
      for (const j of l) { if (b[j] === s) a++; else if (b[j] === o) c++; }
      if (a + c === 2) { if (a === 2) v += 14; else if (c === 2) v -= 14; }
      else if (a === 3) v += 6; else if (c === 3) v -= 6;
    }
    if (!p.hand[s] && !p.hand[o]) {
      const ms = Math.min(12, mmSteps(b, p.hand, s).length), mo = Math.min(12, mmSteps(b, p.hand, o).length);
      v += (ms - mo) * 5;
    }
    return v;
  },
  think(pos, strength, rng = Math.random) {
    const c = choose(this, pos, strength, rng, [2, 4], p => this.evaluate(p));
    return { move: c.move, slip: c.slip, ms: pos.n < 4 ? 1300 + rng() * 1200 : sitsOver(mmGen(pos).length, c.forced, rng) };
  },
  moment(before, m, after) {
    const s = before.turn, o = 1 - s, end = this.over(after);
    if (end) return end.winner === null ? 'draw' : 'win';
    if (m.take != null) return after.hand[o] === 0 && mmCount(after.b, o) === 3 ? 'three' : 'mill';
    if (mmCloses(before, s).length) return 'missed_mill';
    const theirs = p => new Set(mmCloses(p, o).map(([, t]) => t)), had = theirs(before), has = theirs(after);
    if ([...has].some(t => !had.has(t)) || (had.size === 1 && has.size)) return 'missed_block';   // (two at once can't both be stopped: no blame)
    if (had.has(m.to)) return 'block';
    const mine = new Set(mmCloses(after, s).map(([, t]) => t));
    return mine.size >= 2 ? 'fork' : mine.size === 1 ? 'threat' : '';
  },
  describe(pos, his) {
    const o = 1 - his, c = s => mmCount(pos.b, s);
    const how = s => pos.hand[s] ? `${c(s)} on the board and ${pos.hand[s]} still to place` : c(s) === 3 ? 'down to 3, flying' : `${c(s)} on the board`;
    return `Your stones (${this.marks[his]}): ${how(his)}. The visitor's (${this.marks[o]}): ${how(o)}.`
      + (mmCloses(pos, his).length ? ' You have a mill ready to close.' : '')
      + (mmCloses(pos, o).length ? ' The visitor has a mill ready to close.' : '');
  },
  clicks: m => [m.from, m.to, m.take].filter(v => v != null),
  hint(pos, sel) {
    const s = pos.turn, next = [...nextClicks(this, pos, sel)];
    if (sel.length && next.length && next.every(i => pos.b[i] === 1 - s)) return 'A mill! Take one of his stones.';
    if (pos.hand[s]) return `Your move: place a stone (${pos.hand[s]} in hand).`;
    if (sel.length) return mmCount(pos.b, s) === 3 ? 'Now any empty point: you fly.' : 'Now where it slides to.';
    return 'Your move: pick a stone to slide.';
  },
  steps(m, before, his) {
    const s = before.turn, me = s === his, out = [];
    if (m.from == null) { const j = before.hand[s] - 1; out.push({ at: mmReserve(me, j), pick: `r${s}-${j}` }); }
    else out.push({ at: mm3(m.from), pick: 'p' + m.from });
    out.push({ at: mm3(m.to), put: true });
    if (m.take != null) out.push({ at: mm3(m.take), take: 'p' + m.take }, { at: mmTaken(me, mmTakenBy(before, s)), put: true });
    return out;
  },
  cell: m => mm3(m.to),
  panel: {
    layout: (w, h) => { const s = Math.min(w, h) * .8, g = s / 6; return { x0: (w - s) / 2, y0: (h - s) / 2, g, r: g * .3 }; },
    xy: (i, L) => [L.x0 + MM_AT[i][0] * L.g, L.y0 + MM_AT[i][1] * L.g],
    spot(x, y, w, h, pos, his) { const L = this.layout(w, h); return nearestSpot(this, MM_ALL, x, y, L, his, L.g * .45); },
    pieces(pos, L) { const out = []; pos.b.forEach((v, i) => { if (v !== null) { const [x, y] = this.xy(i, L); out.push({ id: i, side: v, x, y }); } }); return out; },
    motion: m => ({ to: m.to, from: m.from ?? null, via: [], gone: m.take != null ? [m.take] : [] }),
    pick(x, y, w, h, pos, ui) { return clickPick(morris, pos, ui.sel || [], this.spot(x, y, w, h, pos, ui.his)); },
    draw(ctx, w, h, pos, ui) {
      drawBoard(morris, ctx, w, h, pos, ui, (c, L) => {
        for (const l of MM_LINES) inkLine(c, ...this.xy(l[0], L), ...this.xy(l[2], L), 31 + l[0] * 3 + l[2], 2.6);
        c.fillStyle = INK.grid;
        for (const i of MM_ALL) { const [x, y] = this.xy(i, L); c.beginPath(); c.arc(x, y, 3.2, 0, Math.PI * 2); c.fill(); }
      });
      // stones still in hand, along each player's edge (his at the top)
      const L = this.layout(w, h);
      for (const s of [0, 1]) for (let j = 0; j < pos.hand[s]; j++) {
        const top = s === (ui.his ?? 1), x = w / 2 + (j - (pos.hand[s] - 1) / 2) * L.r * 1.5;
        inkStone(ctx, x, top ? L.y0 * .45 : h - L.y0 * .45, L.r * .5, ui.colors[s], 200 + s * 20 + j);
      }
    },
  },
  table(THREE) {
    const kit = pieceKit(THREE);
    const board = chalkBoard(THREE, .5, MM_Z, ({ line, dot }) => {
      for (const l of MM_LINES) line(...mm3(l[0]), ...mm3(l[2]));
      for (const i of MM_ALL) dot(...mm3(i));
    });
    return pieceTable(THREE, {
      board, make: (kind, side, key) => kit.pebble(side, [...key].reduce((a, ch) => a * 31 + ch.charCodeAt(0), 7) % 9973),
      pieces(pos, his) {
        const out = [], at = (key, side, [x, z]) => out.push({ key, side, kind: 'stone', x, z });
        pos.b.forEach((v, i) => { if (v !== null) at('p' + i, v, mm3(i)); });
        for (const s of [0, 1]) {
          for (let j = 0; j < pos.hand[s]; j++) at(`r${s}-${j}`, s, mmReserve(s === his, j));
          for (let j = 0, n = mmTakenBy(pos, s); j < n; j++) at(`c${s}-${j}`, 1 - s, mmTaken(s === his, j));
        }
        return out;
      },
    });
  },
};

// ------------------------------------------------------------------ draughts (English: 8 by 8, men move forward, kings both ways)
// squares r * 8 + c; only the dark ones (r + c odd) are played. Side 0 (dark) starts on rows 5-7 and moves up.
// A square holds null or side | 2 for a king.
const DR_DIRS = [[-1, -1], [-1, 1], [1, -1], [1, 1]];
const drGen = memo(pos => {
  const b = pos.b, s = pos.turn, caps = [], steps = [], home = s === 0 ? 0 : 7;
  for (let q = 0; q < 64; q++) {
    const v = b[q];
    if (v === null || (v & 1) !== s) continue;
    const king = v & 2, dirs = king ? DR_DIRS : DR_DIRS.filter(d => d[0] === (s === 0 ? -1 : 1));
    const bb = b.slice(); bb[q] = null;
    const jump = (at, path, taken) => {
      let more = false;
      for (const [dr, dc] of dirs) {
        const r2 = (at >> 3) + 2 * dr, c2 = (at & 7) + 2 * dc;
        if (r2 < 0 || r2 > 7 || c2 < 0 || c2 > 7) continue;
        const mid = at + dr * 8 + dc, land = r2 * 8 + c2, mv = bb[mid];
        if (mv === null || (mv & 1) === s || taken.includes(mid) || bb[land] !== null) continue;
        more = true;
        if (!king && r2 === home) caps.push({ from: q, path: [...path, land], caps: [...taken, mid] });   // crowned: the move ends there
        else jump(land, [...path, land], [...taken, mid]);
      }
      if (!more && path.length) caps.push({ from: q, path, caps: taken });
    };
    jump(q, [], []);
    if (caps.length) continue;
    for (const [dr, dc] of dirs) {
      const r1 = (q >> 3) + dr, c1 = (q & 7) + dc;
      if (r1 >= 0 && r1 <= 7 && c1 >= 0 && c1 <= 7 && b[r1 * 8 + c1] === null) steps.push({ from: q, path: [r1 * 8 + c1], caps: [] });
    }
  }
  return caps.length ? caps : steps;
});
const drCount = (b, s) => { let n = 0; for (const v of b) if (v !== null && (v & 1) === s) n++; return n; };
const DR_Q = .056, DR_Z = .02;
const drView = (q, his) => his === 0 ? [7 - (q & 7), 7 - (q >> 3)] : [q & 7, q >> 3];   // [column, row] as shown: his pieces at the top
const dr3 = (q, his) => { const [c, r] = drView(q, his); return [(c - 3.5) * DR_Q, (r - 3.5) * DR_Q + DR_Z]; };
const drPile = (me, j) => [-.3 - Math.floor(j / 6) * .05, me ? -.15 : .19];   // (his to his right: he takes with his right hand)
const DR_DARK = [...Array(64).keys()].filter(q => ((q >> 3) + (q & 7)) % 2 === 1);

export const draughts = {
  id: 'draughts', name: 'Draughts', marks: ['dark', 'pale'],
  rules: {
    goal: 'Take all his pieces, or leave him without a move.',
    how: ['A coin decides who plays dark; dark moves first.',
          'A piece moves one square diagonally forward, on the dark squares.',
          'Jump an enemy piece next to you, onto the empty square beyond, to take it; keep jumping while you can. Plain pieces only jump forward. When you can take, you must.',
          'Reach the far row and your piece is crowned a king: it moves and jumps backward too.',
          'Fifty moves in a row with only kings moving and nothing taken is a draw.'],
    tip: 'Keep your back row at home as long as you can: it stops him crowning.',
  },
  start() {
    const b = Array(64).fill(null);
    for (const q of DR_DARK) { const r = q >> 3; if (r <= 2) b[q] = 1; else if (r >= 5) b[q] = 0; }
    return { b, turn: 0, n: 0, quiet: 0 };
  },
  legal(pos) { return this.over(pos) ? [] : drGen(pos); },
  play(pos, m) {
    const b = pos.b.slice(), v = b[m.from], s = v & 1, to = lastOf(m.path);
    b[m.from] = null;
    for (const c of m.caps) b[c] = null;
    b[to] = !(v & 2) && (to >> 3) === (s === 0 ? 0 : 7) ? v | 2 : v;
    return { b, turn: 1 - pos.turn, n: pos.n + 1, quiet: m.caps.length || !(v & 2) ? 0 : pos.quiet + 1, last: m };
  },
  over(pos) {
    if (!drGen(pos).length) return { winner: 1 - pos.turn };
    if (pos.quiet >= 50 || pos.n >= 300) return { winner: null };
    return null;
  },
  noisy: p => drGen(p)[0]?.caps.length > 0,
  evaluate(p) {
    const s = p.turn;
    let v = 0;
    for (const q of DR_DARK) {
      const x = p.b[q];
      if (x === null) continue;
      const side = x & 1, r = q >> 3, c = q & 7;
      let w = x & 2 ? 165 : 100 + (side === 0 ? 7 - r : r) * 3;
      if (!(x & 2) && r === (side === 0 ? 7 : 0)) w += 10;
      if (c >= 2 && c <= 5 && r >= 2 && r <= 5) w += 4;
      v += side === s ? w : -w;
    }
    return v;
  },
  think(pos, strength, rng = Math.random) {
    const c = choose(this, pos, strength, rng, [3, 7], p => this.evaluate(p));
    return { move: c.move, slip: c.slip, ms: sitsOver(drGen(pos).length, c.forced, rng) };
  },
  moment(before, m, after) {
    const end = this.over(after);
    if (end) return end.winner === null ? 'draw' : 'win';
    const v = before.b[m.from], to = lastOf(m.path);
    if (m.caps.length >= 2) return 'multi';
    if (!(v & 2) && after.b[to] & 2) return 'crown';
    if (m.caps.length) return 'capture';
    if (drGen(after)[0]?.caps.length) return 'open';
    return '';
  },
  describe(pos, his) {
    const say = s => { let men = 0, kings = 0; for (const v of pos.b) if (v !== null && (v & 1) === s) v & 2 ? kings++ : men++; return `${men + kings}${kings ? ` (${kings} king${kings > 1 ? 's' : ''})` : ''}`; };
    const jump = drGen(pos)[0]?.caps.length;
    return `Your pieces (${this.marks[his]}): ${say(his)}. The visitor's (${this.marks[1 - his]}): ${say(1 - his)}.`
      + (jump ? ` ${pos.turn === his ? 'You' : 'The visitor'} must jump next.` : '');
  },
  clicks: m => [m.from, ...m.path],
  hint(pos, sel) {
    const jumping = drGen(pos)[0]?.caps.length;
    if (sel.length > 1) return 'Keep jumping: the next square.';
    if (sel.length) return jumping ? 'Now jump: where it lands.' : 'Now where it goes.';
    return jumping ? 'Your move: you must jump. Pick the piece.' : 'Your move: pick a piece.';
  },
  steps(m, before, his) {
    const s = before.turn, me = s === his, out = [{ at: dr3(m.from, his), pick: 'q' + m.from }];
    m.path.forEach((q, i) => out.push(i === m.path.length - 1 ? { at: dr3(q, his), put: true } : { at: dr3(q, his) }));
    if (m.caps.length) {
      const j0 = 12 - drCount(before.b, 1 - s);
      for (const c of m.caps) out.push({ at: dr3(c, his), take: 'q' + c });
      const pile = m.caps.map((_, j) => { const [x, z] = drPile(me, j0 + j); return [x, ((j0 + j) % 6) * .0092, z]; });
      out.push({ at: [pile[0][0], pile[0][2]], put: true, to: pile });
    }
    return out;
  },
  cell: (m, his) => dr3(lastOf(m.path), his),
  panel: {
    layout: (w, h) => { const s = Math.min(w, h) * .92, c = s / 8; return { x0: (w - s) / 2, y0: (h - s) / 2, c, r: c * .36 }; },
    xy: (q, L, his) => { const [c, r] = drView(q, his); return [L.x0 + (c + .5) * L.c, L.y0 + (r + .5) * L.c]; },
    spot(x, y, w, h, pos, his) { const L = this.layout(w, h); return nearestSpot(this, DR_DARK, x, y, L, his, L.c * .5); },
    pieces(pos, L, his) { const out = []; for (const q of DR_DARK) { const v = pos.b[q]; if (v !== null) { const [x, y] = this.xy(q, L, his); out.push({ id: q, side: v & 1, king: !!(v & 2), x, y }); } } return out; },
    motion: m => ({ to: lastOf(m.path), from: m.from, via: m.path.slice(0, -1), gone: m.caps }),
    pick(x, y, w, h, pos, ui) { return clickPick(draughts, pos, ui.sel || [], this.spot(x, y, w, h, pos, ui.his)); },
    draw(ctx, w, h, pos, ui) {
      drawBoard(draughts, ctx, w, h, pos, ui, (c, L) => {
        const s = 8 * L.c;
        for (const q of DR_DARK) {   // the dark squares: a wash and a little hatching
          const [x, y] = this.xy(q, L, 1), x0 = x - L.c / 2, y0 = y - L.c / 2;
          c.fillStyle = 'rgba(122,92,48,.2)'; c.fillRect(x0, y0, L.c, L.c);
          for (let k = 1; k <= 2; k++) inkLine(c, x0 + L.c * k / 3, y0 + 3, x0 + 3, y0 + L.c * k / 3, q * 5 + k, 1, INK.faint);
        }
        for (let i = 0; i <= 8; i += 8) {
          inkLine(c, L.x0 + i * L.c, L.y0, L.x0 + i * L.c, L.y0 + s, 61 + i, 2.6);
          inkLine(c, L.x0, L.y0 + i * L.c, L.x0 + s, L.y0 + i * L.c, 71 + i, 2.6);
        }
      });
    },
  },
  table(THREE) {
    const kit = pieceKit(THREE);
    const board = chalkBoard(THREE, .5, DR_Z, ({ line, ctx, P, k, r }) => {
      const s = 4 * DR_Q;
      for (const e of [-s, s]) { line(e, -s + DR_Z, e, s + DR_Z); line(-s, e + DR_Z, s, e + DR_Z); }
      for (const q of DR_DARK) {   // the dark squares hatched in chalk
        const [x, z] = dr3(q, 1), h = DR_Q / 2 - .004;
        for (let i = -2; i <= 2; i++) {
          const o = i * h * 2 / 3, [a, b] = P(x - h + Math.max(0, o), z - h + Math.max(0, -o)), [c, d] = P(x + h - Math.max(0, -o), z + h - Math.max(0, o));
          ctx.strokeStyle = `rgba(236,232,220,${.16 + r() * .1})`; ctx.lineWidth = .0028 * k;
          ctx.beginPath(); ctx.moveTo(a, b); ctx.lineTo(c, d); ctx.stroke();
        }
      }
    });
    return pieceTable(THREE, {
      board, make: (kind, side) => kit.disc(side, kind === 'king'),
      pieces(pos, his) {
        const out = [];
        for (const q of DR_DARK) { const v = pos.b[q]; if (v !== null) { const [x, z] = dr3(q, his); out.push({ key: 'q' + q, side: v & 1, kind: v & 2 ? 'king' : 'man', x, z }); } }
        for (const s of [0, 1]) for (let j = 0, n = 12 - drCount(pos.b, 1 - s); j < n; j++) {
          const [x, z] = drPile(s === his, j); out.push({ key: `c${s}-${j}`, side: 1 - s, kind: 'man', x, z, y: (j % 6) * .0092 });
        }
        return out;
      },
    });
  },
};

// ------------------------------------------------------------------ fox and geese (a cross of 33 points; 13 geese, one fox)
// points r * 7 + c on the cross; side 0 = the geese (start on rows 4-6, move up or sideways), side 1 = the fox.
const FG_ON = (r, c) => r >= 0 && r < 7 && c >= 0 && c < 7 && ((r >= 2 && r <= 4) || (c >= 2 && c <= 4));
const FG_PTS = [...Array(49).keys()].filter(q => FG_ON(Math.floor(q / 7), q % 7));
const FG_DIRS = [[-1, 0], [0, -1], [0, 1], [1, 0]];
const FG_FOX_WINS = 8;   // geese left at which the fox has won: too few to hem him in
const fgGen = memo(pos => {
  const b = pos.b, out = [];
  if (pos.turn === 0) {
    for (const q of FG_PTS) if (b[q] === 0) {
      const r = Math.floor(q / 7), c = q % 7;
      for (const [dr, dc] of FG_DIRS) if (dr <= 0 && FG_ON(r + dr, c + dc) && b[q + dr * 7 + dc] === null) out.push({ from: q, path: [q + dr * 7 + dc], caps: [] });
    }
    return out;
  }
  const f = pos.fox, bb = b.slice(); bb[f] = null;
  const jump = (at, path, taken) => {
    let more = false;
    for (const [dr, dc] of FG_DIRS) {
      const r = Math.floor(at / 7), c = at % 7;
      if (!FG_ON(r + 2 * dr, c + 2 * dc)) continue;
      const mid = at + dr * 7 + dc, land = at + 2 * (dr * 7 + dc);
      if (bb[mid] !== 0 || taken.includes(mid) || bb[land] !== null) continue;
      more = true; jump(land, [...path, land], [...taken, mid]);
    }
    if (!more && path.length) out.push({ from: f, path, caps: taken });
  };
  jump(f, [], []);
  const r = Math.floor(f / 7), c = f % 7;
  for (const [dr, dc] of FG_DIRS) if (FG_ON(r + dr, c + dc) && b[f + dr * 7 + dc] === null) out.push({ from: f, path: [f + dr * 7 + dc], caps: [] });
  return out;
});
const fgGeese = b => { let n = 0; for (const v of b) if (v === 0) n++; return n; };
const FG_S = .066, FG_Z = .02;
const fgView = (q, his) => his === 0 ? [6 - q % 7, 6 - Math.floor(q / 7)] : [q % 7, Math.floor(q / 7)];
const fg3 = (q, his) => { const [c, r] = fgView(q, his); return [(c - 3) * FG_S, (r - 3) * FG_S + FG_Z]; };
const fgPile = (me, j) => heap(-.3, me ? -.16 : .2, -1, j, 3, .036);

export const foxgeese = {
  id: 'foxgeese', name: 'Fox and geese', marks: ['geese', 'fox'],
  rules: {
    goal: 'The geese win by hemming the fox in so it can’t move. The fox wins by taking five of the thirteen geese: then there are too few to hem him in.',
    how: ['A coin decides who plays the geese; the geese move first.',
          'A goose moves one point along a line, forward or sideways, never back.',
          'The fox moves one point along a line, any way. Or it jumps a goose next to it, onto the empty point beyond, and takes it; once jumping, it keeps jumping while it can.',
          'Nobody can take the fox. If the geese are left with no move at all, they lose.',
          'Fifty moves with nothing taken and no goose stepping forward is a draw.'],
    tip: 'Geese: close up as a wall and never leave a gap behind a goose. Fox: be patient and wait for a gap.',
  },
  start() {
    const b = Array(49).fill(null);
    for (const q of FG_PTS) { const r = Math.floor(q / 7); if (r >= 4) b[q] = 0; }
    b[2 * 7 + 3] = 1;
    return { b, fox: 2 * 7 + 3, turn: 0, n: 0, quiet: 0 };
  },
  legal(pos) { return this.over(pos) ? [] : fgGen(pos); },
  play(pos, m) {
    const b = pos.b.slice(), v = b[m.from], to = lastOf(m.path);
    b[m.from] = null;
    for (const c of m.caps) b[c] = null;
    b[to] = v;
    const forward = v === 0 && to < m.from - 1;
    return { b, fox: v === 1 ? to : pos.fox, turn: 1 - pos.turn, n: pos.n + 1, quiet: m.caps.length || forward ? 0 : pos.quiet + 1, last: m };
  },
  over(pos) {
    if (fgGeese(pos.b) <= FG_FOX_WINS) return { winner: 1 };
    if (!fgGen(pos).length) return { winner: 1 - pos.turn };
    if (pos.quiet >= 50 || pos.n >= 300) return { winner: null };
    return null;
  },
  noisy: p => p.turn === 1 && fgGen(p).some(m => m.caps.length),
  evaluate(p) {
    const b = p.b, f = p.fox, fr = Math.floor(f / 7), fc = f % 7;
    let v = fgGeese(b) * 100, room = 0, jumps = 0;
    for (const [dr, dc] of FG_DIRS) {
      if (!FG_ON(fr + dr, fc + dc)) continue;
      const n = f + dr * 7 + dc;
      if (b[n] === null) room++;
      else if (FG_ON(fr + 2 * dr, fc + 2 * dc) && b[n + dr * 7 + dc] === null) jumps++;
    }
    v -= room * 14 + jumps * 45;
    for (const q of FG_PTS) if (b[q] === 0) v += (6 - Math.floor(q / 7)) * 2;   // pressing on
    return p.turn === 0 ? v : -v;
  },
  think(pos, strength, rng = Math.random) {
    const c = choose(this, pos, strength, rng, [2, 6], p => this.evaluate(p));
    return { move: c.move, slip: c.slip, ms: sitsOver(fgGen(pos).length, c.forced, rng) };
  },
  moment(before, m, after) {
    const end = this.over(after);
    if (end) return end.winner === null ? 'draw' : 'win';
    if (m.caps.length >= 2) return 'multi';
    if (m.caps.length) return 'capture';
    if (before.turn === 0) {
      const fox = fgGen(after);
      if (fox.some(x => x.caps.length)) return 'open';
      if (fox.length === 1) return 'cornered';
    }
    return '';
  },
  describe(pos, his) {
    const fox = fgGen({ ...pos, turn: 1 }), jumps = fox.some(m => m.caps.length);
    return `You play the ${this.marks[his]}; the visitor plays the ${this.marks[1 - his]}. ${fgGeese(pos.b)} geese left `
      + `(the fox wins if it brings them down to ${FG_FOX_WINS}). The fox has ${fox.length} move${fox.length === 1 ? '' : 's'}`
      + (jumps ? ', and could jump a goose.' : '.');
  },
  clicks: m => [m.from, ...m.path],
  hint(pos, sel) {
    if (pos.turn === 1) return sel.length > 1 ? 'Keep jumping: the next point.' : sel.length ? 'Now where the fox goes.' : 'Your move: the fox steps, or jumps a goose.';
    return sel.length ? 'Now where it goes: forward or sideways.' : 'Your move: pick a goose.';
  },
  steps(m, before, his) {
    const fox = before.b[m.from] === 1, me = before.turn === his, out = [{ at: fg3(m.from, his), pick: 'g' + m.from }];
    m.path.forEach((q, i) => out.push(i === m.path.length - 1 ? { at: fg3(q, his), put: true } : { at: fg3(q, his) }));
    if (fox && m.caps.length) {
      const j0 = 13 - fgGeese(before.b);
      for (const c of m.caps) out.push({ at: fg3(c, his), take: 'g' + c });
      const pile = m.caps.map((_, j) => { const [x, z] = fgPile(me, j0 + j); return [x, 0, z]; });
      out.push({ at: [pile[0][0], pile[0][2]], put: true, to: pile });
    }
    return out;
  },
  cell: (m, his) => fg3(lastOf(m.path), his),
  panel: {
    layout: (w, h) => { const s = Math.min(w, h) * .86, g = s / 6; return { x0: (w - s) / 2, y0: (h - s) / 2, g, r: g * .3 }; },
    xy: (q, L, his) => { const [c, r] = fgView(q, his); return [L.x0 + c * L.g, L.y0 + r * L.g]; },
    spot(x, y, w, h, pos, his) { const L = this.layout(w, h); return nearestSpot(this, FG_PTS, x, y, L, his, L.g * .45); },
    pieces(pos, L, his) { const out = []; for (const q of FG_PTS) { const v = pos.b[q]; if (v !== null) { const [x, y] = this.xy(q, L, his); out.push({ id: q, side: v, x, y, hollow: v === 0, fox: v === 1 }); } } return out; },
    motion: m => ({ to: lastOf(m.path), from: m.from, via: m.path.slice(0, -1), gone: m.caps }),
    pick(x, y, w, h, pos, ui) { return clickPick(foxgeese, pos, ui.sel || [], this.spot(x, y, w, h, pos, ui.his)); },
    draw(ctx, w, h, pos, ui) {
      drawBoard(foxgeese, ctx, w, h, pos, ui, (c, L) => {
        for (const q of FG_PTS) {
          const r = Math.floor(q / 7), col = q % 7;
          if (FG_ON(r, col + 1)) inkLine(c, ...this.xy(q, L, 1), ...this.xy(q + 1, L, 1), q * 3 + 1, 2.4);
          if (FG_ON(r + 1, col)) inkLine(c, ...this.xy(q, L, 1), ...this.xy(q + 7, L, 1), q * 3 + 2, 2.4);
        }
        c.fillStyle = INK.grid;
        for (const q of FG_PTS) { const [x, y] = this.xy(q, L, 1); c.beginPath(); c.arc(x, y, 3, 0, Math.PI * 2); c.fill(); }
      });
      // the geese taken, beside the fox's side of the board
      const L = this.layout(w, h), taken = 13 - fgGeese(pos.b), foxTop = (ui.his ?? 1) === 1;
      for (let j = 0; j < taken; j++) inkStone(ctx, L.x0 + j * L.r * 1.4, foxTop ? L.y0 * .42 : h - L.y0 * .42, L.r * .45, ui.colors[0], 300 + j, { hollow: true, alpha: .7 });
    },
  },
  table(THREE) {
    const kit = pieceKit(THREE);
    const board = chalkBoard(THREE, .46, FG_Z, ({ line, dot }) => {
      for (const q of FG_PTS) {
        const r = Math.floor(q / 7), c = q % 7;
        if (FG_ON(r, c + 1)) line(...fg3(q, 1), ...fg3(q + 1, 1));
        if (FG_ON(r + 1, c)) line(...fg3(q, 1), ...fg3(q + 7, 1));
        dot(...fg3(q, 1));
      }
    });
    return pieceTable(THREE, {
      board, make: (kind, side, key) => kind === 'fox' ? kit.fox() : kit.goose([...key].reduce((a, ch) => a * 31 + ch.charCodeAt(0), 3) % 997),
      pieces(pos, his) {
        const out = [], up = his === 0 ? Math.PI : 0;   // geese face up the board (toward the fox's side)
        for (const q of FG_PTS) {
          const v = pos.b[q];
          if (v === null) continue;
          const [x, z] = fg3(q, his);
          out.push({ key: 'g' + q, side: v, kind: v === 1 ? 'fox' : 'goose', x, z, face: v === 1 ? up + Math.PI : up });
        }
        for (let j = 0, n = 13 - fgGeese(pos.b); j < n; j++) { const [x, z] = fgPile(his === 1, j); out.push({ key: 'c' + j, side: 0, kind: 'goose', x, z, face: his === 1 ? Math.PI / 2 : -Math.PI / 2 }); }
        return out;
      },
    });
  },
};

// ------------------------------------------------------------------ tali (Roman knucklebones; the scoring is a house game)
// Four bones, each landing on 1, 3, 4 or 6 (the broad sides, 3 and 4, most often). A turn is a run of
// throws, added up, until the player stops and banks them, or throws the dog (any 1) and loses them.
// Venus, all four sides different, beats the dog and doubles the turn's points. First to 100 banked wins.
// The throws are rolled by the server (brain/games.py), so no screen can choose them: a throw goes up as
// { a: 'throw' } and comes back as { a: 'throw', r: [four faces] }.
export const TALI_FACES = [1, 3, 4, 6], TALI_WEIGHTS = [1, 4, 4, 1], TALI_GOAL = 100;
export const taliKind = r => [...r].sort((a, b) => a - b).join() === '1,3,4,6' ? 'venus' : r.includes(1) ? 'dog' : 'plain';
const TL_NAME = { venus: 'Venus!', dog: 'The dog!' };
const tlHome = (me, j) => { const g = Math.floor(j / 5), k = j % 5; return [-.3 + g * .07 + (k < 4 ? k * .012 : .018), me ? -.17 : .3]; };   // the chalk tally (j: which stroke)
function tlLand(n) {   // where the four bones come to rest after throw n, and how they lie
  const r = rngOf(n * 7919 + 101);
  return [0, 1, 2, 3].map(i => ({ x: -.13 + i * .085 + (r() - .5) * .04, z: .03 + (r() - .5) * .11, yaw: r() * Math.PI * 2 }));
}

export const tali = {
  id: 'tali', name: 'Tali (knucklebones)', marks: null,
  rules: {
    goal: `Be the first to bank ${TALI_GOAL} points.`,
    how: ['A coin decides who throws first.',
          'On your turn, throw the four bones. Each lands on 1, 3, 4 or 6 (3 and 4 most often), and the throw adds to your turn’s points.',
          'Then throw again, or stop and bank the turn’s points.',
          'Any 1 in a throw is the dog: the turn’s points are lost and the turn passes.',
          'Venus, all four sides different (1, 3, 4 and 6), beats the dog and doubles the turn’s points.'],
    tip: 'The bones and the named throws, Venus and the dog, are Roman; the scoring is a simple house game on top. The longer you throw, the likelier the dog comes.',
  },
  start: () => ({ score: [0, 0], pts: 0, turn: 0, n: 0, throws: [], last: null }),
  rolled: m => m.a === 'throw',
  legal(pos) { return this.over(pos) ? [] : [{ a: 'throw' }, ...(pos.pts > 0 ? [{ a: 'stop' }] : [])]; },
  play(pos, m) {
    const s = pos.turn, score = pos.score.slice();
    if (m.a === 'stop') {
      score[s] += pos.pts;
      return { score, pts: 0, turn: 1 - s, n: pos.n + 1, throws: [], last: { ...pos.last, stop: true, banked: pos.pts, side: s } };
    }
    const kind = taliKind(m.r), sum = m.r.reduce((a, b) => a + b, 0);
    const last = { r: m.r, kind, sum, side: s, n: pos.n, lost: kind === 'dog' ? pos.pts : 0 };
    if (kind === 'dog') return { score, pts: 0, turn: 1 - s, n: pos.n + 1, throws: [], last };
    const pts = kind === 'venus' ? (pos.pts + sum) * 2 : pos.pts + sum;
    return { score, pts, turn: s, n: pos.n + 1, throws: [...pos.throws, { sum, kind }], last };
  },
  over(pos) { const w = pos.score.findIndex(v => v >= TALI_GOAL); return w < 0 ? null : { winner: w }; },
  // When to stop: about where one more throw stops paying (a third of throws bring the dog), stretched when
  // he's behind or they're nearly home. Tired or low, he's rasher or more timid than he means to be.
  think(pos, strength, rng = Math.random) {
    const s = pos.turn, mine = pos.score[s], theirs = pos.score[1 - s], pts = pos.pts;
    if (!pts) return { move: { a: 'throw' }, ms: 900 + rng() * 900, slip: false };
    if (mine + pts >= TALI_GOAL) return { move: { a: 'stop' }, ms: 700 + rng() * 500, slip: false };
    let hold = 28 + 8 * strength;
    if (theirs >= 80) hold = Math.max(hold, Math.min(TALI_GOAL - mine, 50));
    else if (theirs - mine > 30) hold += 8;
    else if (mine - theirs > 30) hold -= 6;
    const off = (1 - strength) * (rng() * 36 - 14), go = pts < hold + off;
    return { move: { a: go ? 'throw' : 'stop' }, ms: 1000 + rng() * 1400 + (Math.abs(pts - hold) < 7 ? 1100 : 0), slip: false };
  },
  moment: () => '',   // (the server knows the throw before anyone; it says what a throw meant)
  describe(pos, his) {
    return `Scores (first to ${TALI_GOAL}): you ${pos.score[his]}, the visitor ${pos.score[1 - his]}. `
      + `${pos.turn === his ? 'Your' : 'Their'} turn, ${pos.pts} points riding on it.`;
  },
  clicks: m => [m.a],
  hint: pos => pos.pts ? `Throw again, or stop and bank ${pos.pts}.` : 'Your turn: throw the bones.',
  steps(m, before, his) {
    const me = before.turn === his;
    if (m.a === 'stop') {
      const j = Math.min(19, Math.floor((before.score[before.turn] + before.pts) / 5) - 1);
      return [{ at: tlHome(me, Math.max(0, j)) }];
    }
    const lie = before.last ? tlLand(before.last.n) : tlLand(-1);
    const mid = lie.reduce((a, b) => [a[0] + b.x / 4, a[1] + b.z / 4], [0, 0]);
    return [{ at: mid, pick: 'bones' }, { at: [0, -.04], shake: true }];
  },
  cell: () => [0, 0],
  panel: {
    layout: (w, h) => ({ w, h, r: w * .035, btn: [[w * .14, h * .66, w * .32, h * .1], [w * .54, h * .66, w * .32, h * .1]] }),
    spot(x, y, w, h, pos) {
      const L = this.layout(w, h), ids = ['throw', 'stop'];
      for (let i = 0; i < 2; i++) { const [bx, by, bw, bh] = L.btn[i]; if (x >= bx && x <= bx + bw && y >= by && y <= by + bh && (i === 0 || pos.pts > 0)) return ids[i]; }
      return null;
    },
    pick(x, y, w, h, pos, ui) { return clickPick(tali, pos, [], this.spot(x, y, w, h, pos)); },
    draw(ctx, w, h, pos, ui) {
      const L = this.layout(w, h), his = ui.his ?? 1, font = n => `${n}px VT323, monospace`;
      ctx.clearRect(0, 0, w, h);
      ctx.textBaseline = 'middle';
      // the two tallies: his at the top, the visitor's at the bottom
      for (const [side, y] of [[his, h * .1], [1 - his, h * .9]]) {
        const color = ui.colors[side], strokes = Math.min(20, Math.floor(pos.score[side] / 5));
        ctx.fillStyle = color; ctx.font = font(30); ctx.textAlign = 'left';
        ctx.fillText(side === his ? 'Rooken' : ui.you || 'You', w * .05, y);
        ctx.textAlign = 'right'; ctx.fillText(`${pos.score[side]}`, w * .95, y);
        for (let j = 0; j < strokes; j++) {
          const g = Math.floor(j / 5), k = j % 5, x0 = w * .3 + g * w * .11;
          if (k < 4) inkLine(ctx, x0 + k * w * .018, y - 13, x0 + k * w * .018 + 2, y + 13, side * 50 + j, 2.4, color);
          else inkLine(ctx, x0 - w * .01, y + 10, x0 + w * .065, y - 10, side * 50 + j, 2.4, color);
        }
        if (pos.turn === side && !tali.over(pos)) inkLine(ctx, w * .02, y + 18, w * .21, y + 18, 400 + side, 2, color);   // whose turn
      }
      // the last throw
      const last = pos.last, p = ui.grow ? ease(ui.grow.p) : 1;
      if (last?.r) {
        const color = ui.colors[last.side];
        ctx.save(); ctx.globalAlpha = p;
        last.r.forEach((f, i) => taliBone(ctx, w * (.2 + i * .2), h * .33 - (1 - p) * 14, w * .075, f, color, last.n * 4 + i));
        ctx.restore();
        ctx.textAlign = 'center'; ctx.fillStyle = color; ctx.font = font(30);
        const said = last.stop ? `${last.side === his ? 'Rooken banks' : ui.you === 'You' ? 'You bank' : `${ui.you} banks`} ${last.banked}`
          : last.kind === 'dog' ? `The dog! ${last.lost ? `${last.lost} lost` : ''}`
          : last.kind === 'venus' ? 'Venus! Doubled' : `+${last.sum}`;
        ctx.fillText(said.trim(), w / 2, h * .47);
      } else { ctx.textAlign = 'center'; ctx.fillStyle = INK.grid; ctx.font = font(26); ctx.fillText('Four bones, waiting', w / 2, h * .33); }
      ctx.fillStyle = INK.grid; ctx.font = font(26); ctx.textAlign = 'center';
      if (pos.pts || pos.throws.length) ctx.fillText(`This turn: ${pos.pts}  (${pos.throws.map(t => t.kind === 'venus' ? 'Venus' : t.sum).join(' · ')})`, w / 2, h * .56);
      if (ui.mine) {   // two inked buttons on the parchment
        ['Throw', pos.pts ? `Stop · bank ${pos.pts}` : ''].forEach((label, i) => {
          if (!label) return;
          const [bx, by, bw, bh] = L.btn[i], id = i ? 'stop' : 'throw';
          if (ui.hover === id) { ctx.fillStyle = 'rgba(122,92,48,.16)'; ctx.fillRect(bx, by, bw, bh); }
          inkLine(ctx, bx, by, bx + bw, by, 501 + i, 2.2); inkLine(ctx, bx + bw, by, bx + bw, by + bh, 503 + i, 2.2);
          inkLine(ctx, bx + bw, by + bh, bx, by + bh, 505 + i, 2.2); inkLine(ctx, bx, by + bh, bx, by, 507 + i, 2.2);
          ctx.fillStyle = INK.grid; ctx.font = font(28); ctx.fillText(label, bx + bw / 2, by + bh / 2);
        });
      }
    },
  },
  table(THREE) {
    const g = new THREE.Group();
    const bone = new THREE.MeshStandardMaterial({ color: 0xe6dbc1, roughness: .75 }), pip = new THREE.MeshStandardMaterial({ color: 0x2a2018, roughness: .9 });
    const chalk = new THREE.MeshStandardMaterial({ color: 0xe9e4d6, roughness: 1 });
    const boneGeo = new THREE.CapsuleGeometry(.0085, .016, 4, 10), pipGeo = new THREE.CylinderGeometry(.0017, .0017, .001, 8);
    const PIPS = { 1: [[0, 0]], 3: [[-.008, 0], [0, 0], [.008, 0]], 4: [[-.005, -.0045], [.005, -.0045], [-.005, .0045], [.005, .0045]],
                   6: [[-.008, -.0045], [0, -.0045], [.008, -.0045], [-.008, .0045], [0, .0045], [.008, .0045]] };
    const bones = [0, 1, 2, 3].map(() => {
      const b = new THREE.Group(), body = new THREE.Mesh(boneGeo, bone);
      body.rotation.z = Math.PI / 2; body.scale.set(.85, 1, 1.2); body.position.y = .0075; body.castShadow = true;
      const pips = new THREE.Group(); pips.position.y = .0146;
      b.add(body, pips); g.add(b);
      return { b, pips, face: 0 };
    });
    const showFace = (k, f) => {
      if (bones[k].face === f) return;
      bones[k].face = f; bones[k].pips.clear();
      for (const [x, z] of PIPS[f] || []) { const m = new THREE.Mesh(pipGeo, pip); m.position.set(x, 0, z); bones[k].pips.add(m); }
    };
    const strokes = [0, 1].map(me => Array.from({ length: 20 }, (_, j) => {
      const m = new THREE.Mesh(new THREE.BoxGeometry(.0035, .002, j % 5 === 4 ? .042 : .03), chalk);
      const [x, z] = tlHome(me === 1, j);
      m.position.set(x, .001, z); m.rotation.y = j % 5 === 4 ? 1.05 : (j * .37 % .1) - .05;
      m.visible = false; g.add(m);
      return { m, since: 0 };
    }));
    let lastN = null, fly = null, hand = null;
    return {
      group: g,
      sync(pos, t, carry, his = 1) {
        const last = pos.last, n = last?.r ? last.n : -1, lie = tlLand(n);
        if (carry?.hand) hand = carry.hand.slice();
        if (n !== lastN) {
          const first = lastN === null;
          lastN = n;
          if (!first && last?.r) fly = { t0: t, from: last.side === his && hand ? hand : [0, .05, .45] };
          if (last?.r) last.r.forEach((f, k) => showFace(k, f)); else bones.forEach((_, k) => showFace(k, [3, 4, 3, 6][k]));
        }
        bones.forEach((o, k) => {
          const to = lie[k];
          if (carry && carry.k >= 1 && carry.hand) {        // gathered in his hand (and shaken)
            o.b.position.set(carry.hand[0] + (k % 2 - .5) * .016, carry.hand[1] - .02 + (k >> 1) * .012, carry.hand[2] + ((k >> 1) - .5) * .012);
            o.b.rotation.set(t * .01 + k, t * .007 * (k + 1), 0);
            return;
          }
          if (fly) {
            const u = Math.min(1, (t - fly.t0 - k * 40) / 620), e = 1 - (1 - Math.max(0, u)) ** 2;
            const bounce = u < .75 ? Math.sin(u / .75 * Math.PI) * .09 : Math.sin((u - .75) / .25 * Math.PI) * .012;
            o.b.position.set(fly.from[0] + (to.x - fly.from[0]) * e, Math.max(0, (fly.from[1] - .02) * (1 - e)) + bounce, fly.from[2] + (to.z - fly.from[2]) * e);
            const spin = (1 - e) * (7 + k);
            o.b.rotation.set(spin * 1.3, to.yaw + spin, spin * .7);
            return;
          }
          o.b.position.set(to.x, 0, to.z); o.b.rotation.set(0, to.yaw, 0);
        });
        if (fly && t - fly.t0 > 620 + 3 * 40) fly = null;
        for (const side of [0, 1]) {
          const shown = Math.min(20, Math.floor(pos.score[side] / 5)), row = strokes[side === his ? 1 : 0];
          row.forEach((s, j) => {
            if (j >= shown) { s.m.visible = false; s.since = 0; return; }
            if (!s.since) s.since = t;
            s.m.visible = true; s.m.scale.set(1, 1, Math.min(1, .15 + (t - s.since - (j % 5) * 60) / 300));
          });
        }
      },
    };
  },
};
// a knucklebone on the parchment: a waisted bone with its face's marks
function taliBone(ctx, x, y, s, face, color, seed) {
  const r = rngOf(seed * 13 + 1), tilt = (r() - .5) * .5;
  ctx.save(); ctx.translate(x, y); ctx.rotate(tilt);
  ctx.strokeStyle = color; ctx.lineWidth = 2.6; ctx.fillStyle = 'rgba(240,228,200,.9)';
  ctx.beginPath();
  ctx.moveTo(-s, -s * .5);
  ctx.bezierCurveTo(-s * .4, -s * .62, -s * .3, -s * .3, 0, -s * .36);
  ctx.bezierCurveTo(s * .3, -s * .3, s * .4, -s * .62, s, -s * .48);
  ctx.bezierCurveTo(s * 1.18, -s * .2, s * 1.18, s * .2, s, s * .5);
  ctx.bezierCurveTo(s * .4, s * .62, s * .3, s * .3, 0, s * .36);
  ctx.bezierCurveTo(-s * .3, s * .3, -s * .4, s * .62, -s, s * .48);
  ctx.bezierCurveTo(-s * 1.18, s * .2, -s * 1.18, -s * .2, -s, -s * .5);
  ctx.fill(); ctx.stroke();
  ctx.fillStyle = color;
  const at = { 1: [[0, 0]], 3: [[-.5, 0], [0, 0], [.5, 0]], 4: [[-.35, -.18], [.35, -.18], [-.35, .18], [.35, .18]],
               6: [[-.55, -.18], [0, -.18], [.55, -.18], [-.55, .18], [0, .18], [.55, .18]] }[face] || [];
  for (const [px, py] of at) { ctx.beginPath(); ctx.arc(px * s, py * s, s * .1, 0, Math.PI * 2); ctx.fill(); }
  ctx.restore();
}

export const GAMES = { tictactoe, morris, draughts, foxgeese, tali };
