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
  if (o.crown) {   // a small crown of three points
    const k = r * .52, pts = [[-k, k * .5], [-k, -k * .35], [-k * .5, k * .08], [0, -k * .62], [k * .5, k * .08], [k, -k * .35], [k, k * .5]];
    ctx.strokeStyle = color; ctx.lineWidth = 2; ctx.lineJoin = 'round';
    ctx.beginPath(); pts.forEach(([a, b], i) => i ? ctx.lineTo(x + a, y + b) : ctx.moveTo(x + a, y + b)); ctx.closePath(); ctx.stroke();
  }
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
    const mo = P.motion(ui.grow.cell, ui.prev), p = ease(ui.grow.p), before = P.pieces(ui.prev, L, his);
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
// The pieces on the stone. pieces(pos, his) -> [{ key, side, kind, x, z, y?, face?, off?, fall? }],
// make(kind, side, key) -> Object3D. off: a piece taken, standing in a heap beside the board. fall: [dx, dz],
// this piece has lost the game (a king mated or captured): it rocks, then tips over that way.
// When the position changes, a piece that has moved goes to its new place (paired by side with one that has
// gone): it slides along the stone, or hops (hop(p, pos): how high; a knight, a jump). What it took waits for
// it to arrive, then (tall pieces) is knocked over, lies a moment and is lifted off to the heap, righting
// itself on the way; the rest go (a quick shrink) or come (a quick swell). While his hand is on a move (carry:
// { steps, k (how many points it has touched), hand: [x, y, z] }), what he has picked up follows his hand and
// what he has put down stays where he put it; a piece he takes, he first tips over with his fingers.
// size: the pieces a little bigger than they're made (the board stays); foot: their foot's radius as made.
const LIE = Math.PI / 2 - .2, TOPPLE = 320;   // (lying, a piece rests on its foot's rim and its head)
function pieceTable(THREE, { board, pieces, make, size = 1.2, tall = false, foot = .014, hop = () => .004 }) {
  const group = new THREE.Group(), recs = new Map(), fading = [];
  if (board) group.add(board);
  let last = null;
  const Y = new THREE.Vector3(0, 1, 0), ax = new THREE.Vector3(), qy = new THREE.Quaternion();
  const unit = (x, z) => { const l = Math.hypot(x, z); return l > 1e-4 ? [x / l, z / l] : null; };
  const born = (p, obj) => { obj.scale.setScalar(size); return obj; };
  const grip = (tall ? .034 : .007) * size;   // (where his fingers hold a piece: up its stem, or a disc's rim)
  // how far over a piece leans just now: knocked over (a take), rocking then falling (the end), or righting itself
  const tilt = (r, t) => {
    if (r.rightAt != null && t >= r.rightAt) return LIE * (1 - ease(Math.min(1, (t - r.rightAt) / r.rightDur)));
    if (r.fallAt == null || t < r.fallAt) return 0;
    const e = t - r.fallAt;
    if (r.fallKind === 'end') {
      if (e < 700) return Math.sin(e / 700 * Math.PI * 2) * .08;
      const u = Math.min(1, (e - 700) / 480); return LIE * u * u;
    }
    const u = Math.min(1, e / TOPPLE); return LIE * u * u;
  };
  const place = (r, at, a) => {
    r.obj.position.set(at[0], at[1] + Math.abs(Math.sin(Math.min(a, 1.5))) * foot * size, at[2]);
    qy.setFromAxisAngle(Y, r.yaw);
    if (a) { ax.set(r.dir[1], 0, -r.dir[0]); r.obj.quaternion.setFromAxisAngle(ax, a).multiply(qy); }   // (tipping toward dir)
    else r.obj.quaternion.copy(qy);
  };
  return {
    group, grip,
    sync(pos, t, carry, his = 1) {
      const list = pieces(pos, his), want = new Map(list.map(p => [p.key, p]));
      if (pos !== last) {
        const first = last === null;
        last = pos;
        // what has left its place (gone, or the other side's piece stands there now: a capture in chess) is paired
        // with a newcomer of its side, the same kind if there is one, which goes from where it was; the rest fade
        const gone = [], fresh = [];
        for (const r of [...recs.values()]) { const p = want.get(r.key); if (!p || p.side !== r.side) { gone.push(r); recs.delete(r.key); } }
        for (const p of list) {
          let r = recs.get(p.key);
          if (r) {
            if (r.kind !== p.kind) { group.remove(r.obj); r.obj = born(p, make(p.kind, p.side, p.key)); r.kind = p.kind; group.add(r.obj); }
            continue;
          }
          let j = first ? -1 : gone.findIndex(g => g.side === p.side && g.kind === p.kind);
          if (j < 0 && !first) j = gone.findIndex(g => g.side === p.side);
          let from = null, obj = null, yaw = null;
          if (j >= 0) {
            const g = gone.splice(j, 1)[0];
            from = g.at.slice();
            if (g.kind === p.kind) { obj = g.obj; yaw = g.yaw; } else group.remove(g.obj);
          }
          if (!obj) { obj = make(p.kind, p.side, p.key); group.add(obj); }
          born(p, obj);
          const to = [p.x, (p.y || 0) * size, p.z], dist = from ? Math.hypot(to[0] - from[0], to[2] - from[2]) : 0;
          r = { key: p.key, kind: p.kind, side: p.side, obj, at: from || to, from: dist > .002 ? from : null, t0: t,
                dur: 260 + dist * 1500, born: from || first ? 0 : t, out: 0, lift: 0, off: !!p.off, yaw: yaw ?? obj.rotation.y, dir: [0, 1] };
          recs.set(p.key, r);
          if (r.from) fresh.push(r);
        }
        // the pieces that moved arrive first; what they took goes after them
        const movers = fresh.filter(r => !r.off), arrive = Math.max(0, ...movers.map(r => r.dur));
        for (const r of movers) r.lift = hop(want.get(r.key), pos);
        for (const r of fresh) if (r.off) {
          const m = movers.map(m => [m, Math.hypot(m.from[0] - r.from[0], m.from[2] - r.from[2])]), to = movers.map(m => { const p = want.get(m.key); return [p.x, p.z]; });
          let k = 0, best = Infinity;
          to.forEach(([x, z], i) => { const d = Math.hypot(x - r.from[0], z - r.from[2]); if (d < best) { best = d; k = i; } });
          // knocked away from the piece that took it (from where it landed; in chess it lands on the very square, so from where it came)
          r.dir = (movers.length && (unit(r.from[0] - to[k][0], r.from[2] - to[k][1]) || unit(r.from[0] - m[k][0].from[0], r.from[2] - m[k][0].from[2]))) || [0, 1];
          r.lift = .04;
          if (tall) { r.fallAt = t + arrive * .8; r.fallKind = 'take'; r.t0 = r.fallAt + TOPPLE + 280; r.rightAt = r.t0; r.rightDur = r.dur; }
          else r.t0 = t + arrive * .85;
        }
        for (const r of recs.values()) {   // the end of the game: the loser's king goes over
          const p = want.get(r.key);
          if (p.fall && r.fallAt == null) { r.fallAt = first ? -1e9 : t + arrive + 250; r.fallKind = 'end'; r.dir = unit(...p.fall) || [0, 1]; }
          else if (!p.fall && r.fallKind === 'end') r.fallAt = r.fallKind = null;
        }
        for (const g of gone) { g.out = t; fading.push(g); }
      }
      let held = [];
      const put = new Map(), takes = new Set();
      if (carry) {
        let hand = [];
        for (let i = 0; i < carry.k; i++) {
          const s = carry.steps[i];
          for (const key of [].concat(s.pick ?? [])) hand.push(key);
          for (const key of [].concat(s.take ?? [])) { hand.push(key); takes.add(key); }
          if (s.put) { hand.forEach((key, j) => { const q = s.to?.[j] || [s.at[0], j * .009, s.at[1]]; put.set(key, [q[0], q[1] * size, q[2]]); }); hand = []; }
        }
        held = hand;
      }
      for (let i = fading.length - 1; i >= 0; i--) {
        const r = fading[i], s = 1 - (t - r.out) / 260;
        if (s <= 0) { group.remove(r.obj); fading.splice(i, 1); } else r.obj.scale.setScalar(s * size);
      }
      for (const r of recs.values()) {
        const p = want.get(r.key), h = held.indexOf(r.key);
        let at, a = null;
        if (h >= 0 && carry.hand) {
          const inHand = [carry.hand[0], Math.max(0, carry.hand[1] - grip) + h * .01 * size, carry.hand[2]];   // (pinched near its top)
          if (tall && takes.has(r.key)) {   // his fingers tip it over where it stands, then he lifts it, righting it
            r.takeAt ??= t; r.dir = [0, -1];
            const e = t - r.takeAt;
            if (e < TOPPLE + 120) { at = r.at; a = LIE * Math.min(1, e / TOPPLE) ** 2; }
            else { at = inHand; a = LIE * (1 - ease(Math.min(1, (e - TOPPLE - 120) / 320))); }
          } else at = inHand;
        } else if (put.has(r.key)) { at = put.get(r.key); a = 0; }
        else if (r.from) {
          if (t < r.t0) at = r.from;   // (taken: waiting for the piece that took it)
          else {
            const u = Math.min(1, (t - r.t0) / r.dur), e = ease(u), to = [p.x, (p.y || 0) * size, p.z];
            at = r.from.map((v, i) => v + (to[i] - v) * e); at[1] += Math.sin(u * Math.PI) * r.lift;
            if (u >= 1) { r.from = null; if (r.fallKind === 'take') r.fallAt = r.rightAt = r.fallKind = null; }
          }
        } else at = [p.x, (p.y || 0) * size, p.z];
        if (h < 0) r.takeAt = null;
        if (p.face !== undefined && h < 0) r.yaw = p.face;
        r.at = at; place(r, at, a ?? tilt(r, t));
        if (r.born) { const s = Math.min(1, .3 + (t - r.born) / 230); r.obj.scale.setScalar(s * size); if (s >= 1) r.born = 0; }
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
      hop: (p, pos) => pos.last?.from == null || (mmCount(pos.b, p.side) === 3 && !pos.hand[p.side]) ? .03 : .004,   // (placed, or flying: over the others)
      pieces(pos, his) {
        const out = [], at = (key, side, [x, z]) => out.push({ key, side, kind: 'stone', x, z });
        pos.b.forEach((v, i) => { if (v !== null) at('p' + i, v, mm3(i)); });
        for (const s of [0, 1]) {
          for (let j = 0; j < pos.hand[s]; j++) at(`r${s}-${j}`, s, mmReserve(s === his, j));
          for (let j = 0, n = mmTakenBy(pos, s); j < n; j++) { at(`c${s}-${j}`, 1 - s, mmTaken(s === his, j)); out.at(-1).off = true; }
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
// the eight-by-eight board (draughts and chess): on the parchment, the dark squares washed and hatched in ink...
function inkChequer(c, L) {
  const s = 8 * L.c;
  for (const q of DR_DARK) {
    const x0 = L.x0 + (q & 7) * L.c, y0 = L.y0 + (q >> 3) * L.c;
    c.fillStyle = 'rgba(122,92,48,.2)'; c.fillRect(x0, y0, L.c, L.c);
    for (let k = 1; k <= 2; k++) inkLine(c, x0 + L.c * k / 3, y0 + 3, x0 + 3, y0 + L.c * k / 3, q * 5 + k, 1, INK.faint);
  }
  for (let i = 0; i <= 8; i += 8) {
    inkLine(c, L.x0 + i * L.c, L.y0, L.x0 + i * L.c, L.y0 + s, 61 + i, 2.6);
    inkLine(c, L.x0, L.y0 + i * L.c, L.x0 + s, L.y0 + i * L.c, 71 + i, 2.6);
  }
}
// ...and on the stone, hatched in chalk (the dark squares are the same either way round)
function chalkChequer({ line, ctx, P, k, r }) {
  const s = 4 * DR_Q;
  for (const e of [-s, s]) { line(e, -s + DR_Z, e, s + DR_Z); line(-s, e + DR_Z, s, e + DR_Z); }
  for (const q of DR_DARK) {
    const [x, z] = dr3(q, 1), h = DR_Q / 2 - .004;
    for (let i = -2; i <= 2; i++) {
      const o = i * h * 2 / 3, [a, b] = P(x - h + Math.max(0, o), z - h + Math.max(0, -o)), [c, d] = P(x + h - Math.max(0, -o), z + h - Math.max(0, o));
      ctx.strokeStyle = `rgba(236,232,220,${.16 + r() * .1})`; ctx.lineWidth = .0028 * k;
      ctx.beginPath(); ctx.moveTo(a, b); ctx.lineTo(c, d); ctx.stroke();
    }
  }
}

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
      drawBoard(draughts, ctx, w, h, pos, ui, (c, L) => inkChequer(c, L));
    },
  },
  table(THREE) {
    const kit = pieceKit(THREE);
    const board = chalkBoard(THREE, .5, DR_Z, chalkChequer);
    return pieceTable(THREE, {
      board, make: (kind, side) => kit.disc(side, kind === 'king'), size: 1.08,
      hop: (p, pos) => pos.last?.caps?.length ? .035 : .004,
      pieces(pos, his) {
        const out = [];
        for (const q of DR_DARK) { const v = pos.b[q]; if (v !== null) { const [x, z] = dr3(q, his); out.push({ key: 'q' + q, side: v & 1, kind: v & 2 ? 'king' : 'man', x, z }); } }
        for (const s of [0, 1]) for (let j = 0, n = 12 - drCount(pos.b, 1 - s); j < n; j++) {
          const [x, z] = drPile(s === his, j); out.push({ key: `c${s}-${j}`, side: 1 - s, kind: 'man', x, z, y: (j % 6) * .0092, off: true });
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
      tall: true, foot: .012, hop: (p, pos) => p.kind === 'fox' && pos.last?.caps?.length ? .045 : .004,
      pieces(pos, his) {
        const out = [], up = his === 0 ? Math.PI : 0;   // geese face up the board (toward the fox's side)
        for (const q of FG_PTS) {
          const v = pos.b[q];
          if (v === null) continue;
          const [x, z] = fg3(q, his);
          out.push({ key: 'g' + q, side: v, kind: v === 1 ? 'fox' : 'goose', x, z, face: v === 1 ? up + Math.PI : up });
        }
        for (let j = 0, n = 13 - fgGeese(pos.b); j < n; j++) { const [x, z] = fgPile(his === 1, j); out.push({ key: 'c' + j, side: 0, kind: 'goose', x, z, face: his === 1 ? Math.PI / 2 : -Math.PI / 2, off: true }); }
        return out;
      },
    });
  },
};

// ------------------------------------------------------------------ chess
// Squares r * 8 + c: row 0 is the eighth rank (black's back row), column 0 the a-file. Side 0 = white (moves
// first, starts on rows 6-7 and moves up the rows), side 1 = black. A square holds 0 (empty) or the piece's
// type + 8 * its side: 1 pawn, 2 knight, 3 bishop, 4 rook, 5 queen, 6 king.
// A move is { from, to }, + promo ('q' | 'r' | 'b' | 'n') for a pawn reaching the far row. Castling is the
// king's two-square step; en passant is the pawn's step onto the square behind the pawn it takes.
// His look-ahead is chess's own (the shared lookAhead copies a whole position at every step, far too slow
// here): moves as numbers, made and unmade on one board; a hash of every position, so a repeat counts as the
// draw it is; and at the end of each line, captures followed until the exchange is over.
const CH_NAMES = ['', 'pawn', 'knight', 'bishop', 'rook', 'queen', 'king'];
const CH_VAL = [0, 100, 320, 330, 500, 900, 0];
const CH_PROMO = { n: 2, b: 3, r: 4, q: 5 }, CH_LETTER = ['', '', 'n', 'b', 'r', 'q'];
const chSq = q => 'abcdefgh'[q & 7] + (8 - (q >> 3));
const CH_DIRS = [[-1, 0], [1, 0], [0, -1], [0, 1], [-1, -1], [-1, 1], [1, -1], [1, 1]];   // 0-3 straight, 4-7 diagonal
const CH_KN = [], CH_KG = [], CH_RAY = [];   // where a knight and a king reach from each square, and the eight rays out of it
for (let q = 0; q < 64; q++) {
  const r = q >> 3, c = q & 7, on = (a, b) => a >= 0 && a < 8 && b >= 0 && b < 8;
  CH_KN.push([[-2, -1], [-2, 1], [-1, -2], [-1, 2], [1, -2], [1, 2], [2, -1], [2, 1]].filter(([a, b]) => on(r + a, c + b)).map(([a, b]) => (r + a) * 8 + c + b));
  CH_KG.push(CH_DIRS.filter(([a, b]) => on(r + a, c + b)).map(([a, b]) => (r + a) * 8 + c + b));
  CH_RAY.push(CH_DIRS.map(([a, b]) => { const out = []; for (let k = 1; on(r + a * k, c + b * k); k++) out.push((r + a * k) * 8 + c + b * k); return out; }));
}
// castling rights: 1, 2 white's king and queen side, 4, 8 black's; a right goes once its king or rook moves (or is taken)
const CH_KEEP = Array(64).fill(15);
CH_KEEP[60] = 12; CH_KEEP[63] = 14; CH_KEEP[56] = 13; CH_KEEP[4] = 3; CH_KEEP[7] = 11; CH_KEEP[0] = 7;
const chMix = i => { let x = Math.imul(i + 1, 0x9e3779b1) >>> 0; x ^= x >>> 16; x = Math.imul(x, 0x85ebca6b); x ^= x >>> 13; x = Math.imul(x, 0xc2b2ae35); x ^= x >>> 16; return x >>> 0; };
const CH_Z = { p: Array.from({ length: 15 }, (_, v) => Array.from({ length: 64 }, (_, q) => chMix(v * 64 + q))),
               side: chMix(5000), castle: Array.from({ length: 16 }, (_, k) => chMix(5100 + k)), ep: Array.from({ length: 8 }, (_, k) => chMix(5200 + k)) };
function chHash(p) {
  let h = 0;
  for (let q = 0; q < 64; q++) if (p.b[q]) h ^= CH_Z.p[p.b[q]][q];
  if (p.turn) h ^= CH_Z.side;
  h ^= CH_Z.castle[p.castle];
  if (p.ep >= 0) h ^= CH_Z.ep[p.ep & 7];
  return h >>> 0;
}
// is square q attacked by side `by`?
function chAttacked(b, q, by) {
  const o = by << 3, r = q >> 3, c = q & 7, pr = by ? r - 1 : r + 1;   // (a white pawn takes up the board: it sits a row below)
  if (pr >= 0 && pr < 8 && ((c > 0 && b[pr * 8 + c - 1] === o + 1) || (c < 7 && b[pr * 8 + c + 1] === o + 1))) return true;
  for (const x of CH_KN[q]) if (b[x] === o + 2) return true;
  for (const x of CH_KG[q]) if (b[x] === o + 6) return true;
  const rays = CH_RAY[q];
  for (let d = 0; d < 8; d++) {
    const ray = rays[d], slider = d < 4 ? o + 4 : o + 3;
    for (let i = 0; i < ray.length; i++) {
      const v = b[ray[i]];
      if (!v) continue;
      if (v === slider || v === o + 5) return true;
      break;
    }
  }
  return false;
}
// the moves as numbers: from | to << 6 | promoted type << 12 | kind << 15 (1 en passant, 2 castling, 3 a pawn's double step).
// Pseudo-legal: whether it leaves the mover's own king in check is tried after making it. caps: only captures and queening.
function chGen(S, out, caps) {
  const b = S.b, s = S.turn, o = s << 3, ep = S.ep;
  for (let q = 0; q < 64; q++) {
    const v = b[q];
    if (!v || (v >> 3) !== s) continue;
    const t = v & 7;
    if (t === 1) {
      const up = s ? 8 : -8, one = q + up, c = q & 7, far = (one >> 3) === (s ? 7 : 0);
      if (!b[one]) {
        if (far) { out.push(q | one << 6 | 5 << 12); if (!caps) out.push(q | one << 6 | 4 << 12, q | one << 6 | 3 << 12, q | one << 6 | 2 << 12); }
        else if (!caps) { out.push(q | one << 6); if ((q >> 3) === (s ? 1 : 6) && !b[one + up]) out.push(q | (one + up) << 6 | 3 << 15); }
      }
      for (let k = 0; k < 2; k++) {
        if (k ? c === 7 : c === 0) continue;
        const to = one + (k ? 1 : -1), w = b[to];
        if (w && (w >> 3) !== s) {
          if (far) { out.push(q | to << 6 | 5 << 12); if (!caps) out.push(q | to << 6 | 4 << 12, q | to << 6 | 3 << 12, q | to << 6 | 2 << 12); }
          else out.push(q | to << 6);
        } else if (!w && to === ep) out.push(q | to << 6 | 1 << 15);
      }
      continue;
    }
    if (t === 2 || t === 6) {
      for (const to of (t === 2 ? CH_KN : CH_KG)[q]) { const w = b[to]; if (w ? (w >> 3) !== s : !caps) out.push(q | to << 6); }
      if (t === 6 && !caps && q === (s ? 4 : 60) && S.castle & (s ? 12 : 3)) {
        const them = 1 - s;
        if (S.castle & (s ? 4 : 1) && !b[q + 1] && !b[q + 2] && b[q + 3] === o + 4 && !chAttacked(b, q, them) && !chAttacked(b, q + 1, them)) out.push(q | (q + 2) << 6 | 2 << 15);
        if (S.castle & (s ? 8 : 2) && !b[q - 1] && !b[q - 2] && !b[q - 3] && b[q - 4] === o + 4 && !chAttacked(b, q, them) && !chAttacked(b, q - 1, them)) out.push(q | (q - 2) << 6 | 2 << 15);
      }
      continue;
    }
    const rays = CH_RAY[q], d1 = t === 4 ? 4 : 8;
    for (let d = t === 3 ? 4 : 0; d < d1; d++) for (const to of rays[d]) {
      const w = b[to];
      if (!w) { if (!caps) out.push(q | to << 6); continue; }
      if ((w >> 3) !== s) out.push(q | to << 6);
      break;
    }
  }
  return out;
}
const chState = p => ({ b: p.b.slice(), turn: p.turn, castle: p.castle, ep: p.ep, half: p.half, hash: p.hash,
                        kings: [p.b.indexOf(6), p.b.indexOf(14)], hist: p.hist.slice(), stack: [] });
function chMake(S, m) {
  const b = S.b, from = m & 63, to = (m >> 6) & 63, promo = (m >> 12) & 7, kind = m >> 15, v = b[from], s = S.turn;
  const u = { m, cap: b[to], at: to, castle: S.castle, ep: S.ep, half: S.half, hash: S.hash };
  let h = S.hash ^ CH_Z.p[v][from] ^ CH_Z.castle[S.castle];
  if (S.ep >= 0) h ^= CH_Z.ep[S.ep & 7];
  if (kind === 1) { u.at = to + (s ? -8 : 8); u.cap = b[u.at]; }
  if (u.cap) { h ^= CH_Z.p[u.cap][u.at]; b[u.at] = 0; }
  b[from] = 0;
  const put = promo ? (s << 3) + promo : v;
  b[to] = put; h ^= CH_Z.p[put][to];
  if (kind === 2) { const rf = to > from ? from + 3 : from - 4, rt = to > from ? from + 1 : from - 1; b[rt] = b[rf]; b[rf] = 0; h ^= CH_Z.p[b[rt]][rf] ^ CH_Z.p[b[rt]][rt]; }
  if ((v & 7) === 6) S.kings[s] = to;
  S.castle &= CH_KEEP[from] & CH_KEEP[to];
  h ^= CH_Z.castle[S.castle];
  S.ep = -1;
  if (kind === 3) {   // (the square behind counts for en passant only when an enemy pawn stands ready to take there)
    const en = ((1 - s) << 3) + 1, c = to & 7;
    if ((c > 0 && b[to - 1] === en) || (c < 7 && b[to + 1] === en)) { S.ep = (from + to) >> 1; h ^= CH_Z.ep[S.ep & 7]; }
  }
  S.half = u.cap || (v & 7) === 1 ? 0 : S.half + 1;
  S.turn = 1 - s; h ^= CH_Z.side;
  S.hash = h >>> 0;
  S.stack.push(u); S.hist.push(S.hash);
  return u;
}
function chUnmake(S) {
  const u = S.stack.pop(), b = S.b, m = u.m, from = m & 63, to = (m >> 6) & 63, s = 1 - S.turn;
  S.hist.pop();
  const v = (m >> 12) & 7 ? (s << 3) + 1 : b[to];
  b[from] = v; b[to] = 0;
  if (u.cap) b[u.at] = u.cap;
  if (m >> 15 === 2) { const rf = to > from ? from + 3 : from - 4, rt = to > from ? from + 1 : from - 1; b[rf] = b[rt]; b[rt] = 0; }
  if ((v & 7) === 6) S.kings[s] = from;
  S.turn = s; S.castle = u.castle; S.ep = u.ep; S.half = u.half; S.hash = u.hash;
}
const chInCheck = S => chAttacked(S.b, S.kings[S.turn], 1 - S.turn);
function chLegalInts(S) {
  const out = [], s = S.turn;
  for (const m of chGen(S, [], false)) { chMake(S, m); if (!chAttacked(S.b, S.kings[s], 1 - s)) out.push(m); chUnmake(S); }
  return out;
}
const chObj = m => { const o = { from: m & 63, to: (m >> 6) & 63 }, p = (m >> 12) & 7; if (p) o.promo = CH_LETTER[p]; return o; };
function chInt(p, m) {   // a move as the engine numbers it
  const t = p.b[m.from] & 7, d = Math.abs(m.to - m.from);
  const kind = t === 1 && (m.from & 7) !== (m.to & 7) && m.to === p.ep && !p.b[m.to] ? 1 : t === 6 && d === 2 ? 2 : t === 1 && d === 16 ? 3 : 0;
  return m.from | m.to << 6 | (CH_PROMO[m.promo] || 0) << 12 | kind << 15;
}
const chLegal = memo(p => chLegalInts(chState(p)).map(chObj));
// a repeat of a position since the last capture or pawn move (in his look-ahead, one repeat is as good as the draw)
const chRepeats = S => { const h = S.hist, n = h.length - 1; for (let i = n - 4; i >= 0 && i >= n - S.half; i -= 2) if (h[i] === h[n]) return true; return false; };
function chBare(b) {   // too few pieces left for anyone to mate: kings alone, or with one knight or bishop between them
  let minor = 0;
  for (const v of b) { const t = v & 7; if (t === 1 || t === 4 || t === 5) return false; if (t === 2 || t === 3) minor++; }
  return minor <= 1;
}
// ---- how good a position looks: material, where each piece stands (tables drawn from white's side; black reads them
// upside down), the king tucked away while queens are about and stepping out once they're gone, the two bishops
// together, and with a big lead in the endgame, the losing king driven to the edge (so he can actually mate)
const CH_PST = [null,
  [0, 0, 0, 0, 0, 0, 0, 0, 50, 50, 50, 50, 50, 50, 50, 50, 10, 10, 20, 30, 30, 20, 10, 10, 5, 5, 10, 25, 25, 10, 5, 5,
   0, 0, 0, 20, 20, 0, 0, 0, 5, -5, -10, 0, 0, -10, -5, 5, 5, 10, 10, -20, -20, 10, 10, 5, 0, 0, 0, 0, 0, 0, 0, 0],
  [-50, -40, -30, -30, -30, -30, -40, -50, -40, -20, 0, 0, 0, 0, -20, -40, -30, 0, 10, 15, 15, 10, 0, -30, -30, 5, 15, 20, 20, 15, 5, -30,
   -30, 0, 15, 20, 20, 15, 0, -30, -30, 5, 10, 15, 15, 10, 5, -30, -40, -20, 0, 5, 5, 0, -20, -40, -50, -40, -30, -30, -30, -30, -40, -50],
  [-20, -10, -10, -10, -10, -10, -10, -20, -10, 0, 0, 0, 0, 0, 0, -10, -10, 0, 5, 10, 10, 5, 0, -10, -10, 5, 5, 10, 10, 5, 5, -10,
   -10, 0, 10, 10, 10, 10, 0, -10, -10, 10, 10, 10, 10, 10, 10, -10, -10, 5, 0, 0, 0, 0, 5, -10, -20, -10, -10, -10, -10, -10, -10, -20],
  [0, 0, 0, 0, 0, 0, 0, 0, 5, 10, 10, 10, 10, 10, 10, 5, -5, 0, 0, 0, 0, 0, 0, -5, -5, 0, 0, 0, 0, 0, 0, -5,
   -5, 0, 0, 0, 0, 0, 0, -5, -5, 0, 0, 0, 0, 0, 0, -5, -5, 0, 0, 0, 0, 0, 0, -5, 0, 0, 0, 5, 5, 0, 0, 0],
  [-20, -10, -10, -5, -5, -10, -10, -20, -10, 0, 0, 0, 0, 0, 0, -10, -10, 0, 5, 5, 5, 5, 0, -10, -5, 0, 5, 5, 5, 5, 0, -5,
   0, 0, 5, 5, 5, 5, 0, -5, -10, 5, 5, 5, 5, 5, 0, -10, -10, 0, 5, 0, 0, 0, 0, -10, -20, -10, -10, -5, -5, -10, -10, -20]];
const CH_KMID = [-30, -40, -40, -50, -50, -40, -40, -30, -30, -40, -40, -50, -50, -40, -40, -30, -30, -40, -40, -50, -50, -40, -40, -30,
  -30, -40, -40, -50, -50, -40, -40, -30, -20, -30, -30, -40, -40, -30, -30, -20, -10, -20, -20, -20, -20, -20, -20, -10,
  20, 20, -10, -20, -20, -10, 20, 20, 20, 30, 10, 0, 0, 10, 30, 20];   // (a king stepping up in the middle gives up castling: not for nothing)
const CH_KEND = [-50, -40, -30, -20, -20, -30, -40, -50, -30, -20, -10, 0, 0, -10, -20, -30, -30, -10, 20, 30, 30, 20, -10, -30,
  -30, -10, 30, 40, 40, 30, -10, -30, -30, -10, 30, 40, 40, 30, -10, -30, -30, -10, 20, 30, 30, 20, -10, -30,
  -30, -30, 0, 0, 0, 0, -30, -30, -50, -30, -30, -30, -30, -30, -30, -50];
const CH_PHASE = [0, 0, 1, 1, 2, 4, 0];
function chEval(b, turn) {   // for the side to move, in hundredths of a pawn
  let v = 0, phase = 0, kMid = 0, kEnd = 0;
  const mat = [0, 0], bish = [0, 0], king = [0, 0];
  for (let q = 0; q < 64; q++) {
    const x = b[q];
    if (!x) continue;
    const s = x >> 3, t = x & 7, i = s ? q ^ 56 : q, sign = s ? -1 : 1;
    if (t === 6) { king[s] = q; kMid += sign * CH_KMID[i]; kEnd += sign * CH_KEND[i]; continue; }
    v += sign * (CH_VAL[t] + CH_PST[t][i]);
    mat[s] += CH_VAL[t]; phase += CH_PHASE[t];
    if (t === 3) bish[s]++;
  }
  phase = Math.min(24, phase);
  v += (kMid * phase + kEnd * (24 - phase)) / 24;
  if (bish[0] >= 2) v += 30;
  if (bish[1] >= 2) v -= 30;
  const lead = mat[0] - mat[1];
  if (phase <= 8 && Math.abs(lead) >= 300) {
    const w = lead > 0 ? 0 : 1, l = king[1 - w], kr = l >> 3, kc = l & 7;
    const edge = Math.max(3 - kr, kr - 4) + Math.max(3 - kc, kc - 4);
    const near = 14 - Math.abs((king[0] >> 3) - (king[1] >> 3)) - Math.abs((king[0] & 7) - (king[1] & 7));
    v += (w ? -1 : 1) * (edge * 12 + near * 4);
  }
  return turn ? -v : v;
}
// ---- his look-ahead: negamax with alpha-beta, a pass deeper each time while there's time (the last whole pass
// counts); checks looked at a ply further; at the end of a line, captures only, until the exchange is done.
// Moves tried best-first: the biggest piece taken by the smallest, queening, then a quiet move that cut off
// a line at the same depth before. Scores within `margin` of the best come out exact (a slip picks among them).
const CH_WIN = 1e5;
function chSearch(S, depth, budget, margin = 250) {
  const t0 = clock(), killers = [];
  let nodes = 0, out = false;
  const order = (ms, ply) => {
    const b = S.b, k = killers[ply];
    const sc = ms.map(m => {
      const cap = b[(m >> 6) & 63] & 7, p = (m >> 12) & 7;
      return (cap ? 1000 + CH_VAL[cap] * 10 - (b[m & 63] & 7) : m >> 15 === 1 ? 1990 : m === k ? 500 : 0) + (p ? CH_VAL[p] : 0);
    });
    return ms.map((_, i) => i).sort((x, y) => sc[y] - sc[x]).map(i => ms[i]);
  };
  const tick = () => { if (!(++nodes & 1023) && clock() - t0 > budget) out = true; return out; };
  const quiet = (a, b, ply) => {
    const stand = chEval(S.b, S.turn);
    if (stand >= b || ply > 40 || tick()) return stand;
    if (stand > a) a = stand;
    const s = S.turn;
    for (const m of order(chGen(S, [], true), ply)) {
      chMake(S, m);
      if (chAttacked(S.b, S.kings[s], 1 - s)) { chUnmake(S); continue; }
      const v = -quiet(-b, -a, ply + 1);
      chUnmake(S);
      if (v >= b) return v;
      if (v > a) a = v;
    }
    return a;
  };
  const nega = (d, a, b, ply) => {
    if (S.half >= 100 || chRepeats(S)) return 0;
    const s = S.turn, check = chInCheck(S);
    if (check && ply < 20) d++;
    if (d <= 0) return quiet(a, b, ply);
    if (tick()) return chEval(S.b, s);
    let best = -Infinity, any = false;
    for (const m of order(chGen(S, [], false), ply)) {
      chMake(S, m);
      if (chAttacked(S.b, S.kings[s], 1 - s)) { chUnmake(S); continue; }
      any = true;
      const v = -nega(d - 1, -b, -a, ply + 1);
      chUnmake(S);
      if (v > best) best = v;
      if (v > a) a = v;
      if (a >= b) { if (!S.b[(m >> 6) & 63]) killers[ply] = m; break; }
    }
    if (!any) return check ? ply - CH_WIN : 0;
    return best;
  };
  let scored = chLegalInts(S).map(m => [m, 0]);
  if (scored.length < 2) return { scored, depth: 0, nodes };
  let reached = 0;
  for (let d = 1; d <= depth; d++) {
    const next = [];
    let best = -Infinity;
    for (const [m] of scored) {
      if (out && d > 1) break;
      chMake(S, m);
      const v = -nega(d - 1, -Infinity, -(best - margin), 1);
      chUnmake(S);
      next.push([m, v]); if (v > best) best = v;
    }
    if (out && d > 1) break;
    scored = next.sort((x, y) => y[1] - x[1]); reached = d;
    if (Math.abs(best) > CH_WIN - 500) break;
  }
  return { scored, depth: reached, nodes, ms: clock() - t0 };
}
function chMateIn1(p) {
  const S = chState(p), s = S.turn;
  for (const m of chLegalInts(S)) {
    chMake(S, m);
    const mate = chAttacked(S.b, S.kings[1 - s], s) && !chLegalInts(S).length;
    chUnmake(S);
    if (mate) return true;
  }
  return false;
}
// the squares a piece on q attacks
function chHits(b, q) {
  const v = b[q], t = v & 7, s = v >> 3;
  if (t === 1) { const r = (q >> 3) + (s ? 1 : -1), c = q & 7; return r < 0 || r > 7 ? [] : [c - 1, c + 1].filter(x => x >= 0 && x < 8).map(x => r * 8 + x); }
  if (t === 2) return CH_KN[q];
  if (t === 6) return CH_KG[q];
  const out = [];
  for (let d = t === 3 ? 4 : 0; d < (t === 4 ? 4 : 8); d++) for (const x of CH_RAY[q][d]) { out.push(x); if (b[x]) break; }
  return out;
}
// a fork: the piece just moved attacks two worth taking at once (the king, or more than it's worth, or left unguarded)
function chFork(b, q) {
  const s = b[q] >> 3, mine = CH_VAL[b[q] & 7] || 1e4;
  return chHits(b, q).filter(x => { const v = b[x], t = v & 7; return v && (v >> 3) !== s && t > 1 && (t === 6 || CH_VAL[t] > mine || !chAttacked(b, x, 1 - s)); }).length >= 2;
}
// left something to be taken: once the captures that follow the move are played out (each side taking only
// when it pays), the mover is a piece's worth or more down on what he had before it. A fair trade comes out even.
const chMaterial = (b, turn) => { let v = 0; for (const x of b) if (x) v += (x >> 3 ? -1 : 1) * CH_VAL[x & 7]; return turn ? -v : v; };
function chTrade(S, a, b, ply) {
  const stand = chMaterial(S.b, S.turn);
  if (stand >= b || ply > 14) return stand;
  if (stand > a) a = stand;
  const s = S.turn, ms = chGen(S, [], true).sort((x, y) => (S.b[(y >> 6) & 63] & 7) - (S.b[(x >> 6) & 63] & 7));
  for (const m of ms) {
    chMake(S, m);
    if (chAttacked(S.b, S.kings[s], 1 - s)) { chUnmake(S); continue; }
    const v = -chTrade(S, -b, -a, ply + 1);
    chUnmake(S);
    if (v >= b) return v;
    if (v > a) a = v;
  }
  return a;
}
const chHangs = (before, after) => chMaterial(before.b, before.turn) + chTrade(chState(after), -Infinity, Infinity, 0) >= 250;
const chTaken = (b, s) => {   // what side s has left, by type
  const n = [0, 0, 0, 0, 0, 0, 0];
  for (const v of b) if (v && (v >> 3) === s) n[v & 7]++;
  return n;
};
function chSay(last, his) {
  const mine = last.side === his, whose = mine ? 'your' : 'their', other = mine ? 'their' : 'your';
  let s = last.castle ? `${whose} king castled on the ${last.to > last.from ? "king's" : "queen's"} side`
    : `${whose} ${CH_NAMES[last.piece]} from ${chSq(last.from)} to ${chSq(last.to)}`;
  if (last.cap) s += `, taking ${other} ${CH_NAMES[last.cap]}`;
  if (last.promo) s += `, and it became a ${CH_NAMES[last.promo]}`;
  return s;
}
const CH_BUDGET = 100;   // ms his look-ahead may take on the player's screen (the page holds still meanwhile: he sits thinking)

export const chess = {
  id: 'chess', name: 'Chess', marks: ['white', 'black'],
  rules: {
    goal: 'Checkmate his king: attack it so that no move can save it.',
    how: ['A coin decides who plays white; white moves first.',
          'King: one square any way. Queen: as far as it likes in a straight line or diagonally. Rook: straight. Bishop: diagonally. Knight: an L, two squares then one to the side, jumping over anything in the way. Pawn: one square forward (two from its starting square), and it takes one square diagonally forward.',
          'Move onto an enemy piece to take it. Only the knight jumps; the others stop at the first piece in their way.',
          'An attacked king is in check: get it out at once, and never move into check. In check with no way out is checkmate.',
          'Castling: the king steps two squares toward a rook, and the rook hops over to its other side. Only if neither has moved, nothing stands between them, and the king is not in check, crossing an attacked square or landing on one.',
          'En passant: a pawn that steps two squares and lands beside an enemy pawn can be taken by it as if it had stepped one, on the very next move only.',
          'A pawn reaching the far row becomes a queen, rook, bishop or knight: your choice.',
          'Draws: no legal move while not in check (stalemate), the same position three times, fifty moves each without a capture or a pawn move, or too few pieces left to mate.'],
    tip: 'Bring your knights and bishops out early and castle. Before every move, ask what his last move attacks.',
  },
  start() {
    const b = Array(64).fill(0), back = [4, 2, 3, 5, 6, 3, 2, 4];
    for (let c = 0; c < 8; c++) { b[c] = 8 + back[c]; b[8 + c] = 9; b[48 + c] = 1; b[56 + c] = back[c]; }
    const p = { b, turn: 0, castle: 15, ep: -1, half: 0, n: 0, last: null, taken: [[], []] };
    p.hash = chHash(p); p.hist = [p.hash];
    return p;
  },
  legal(pos) { return this.over(pos) ? [] : chLegal(pos); },
  play(pos, m) {
    const S = chState(pos), int = chInt(pos, m), v = pos.b[m.from], u = chMake(S, int), s = pos.turn;
    const taken = pos.taken.map(t => t.slice());
    if (u.cap) taken[s].push(u.cap & 7);
    const last = { from: m.from, to: m.to, side: s, piece: v & 7, cap: u.cap & 7, at: u.at, promo: CH_PROMO[m.promo] || 0, castle: int >> 15 === 2 };
    return { b: S.b, turn: S.turn, castle: S.castle, ep: S.ep, half: S.half, hash: S.hash, hist: S.half ? [...pos.hist, S.hash] : [S.hash],
             n: pos.n + 1, last, taken };
  },
  over(pos) {
    if (!chLegal(pos).length) return chInCheck(chState(pos)) ? { winner: 1 - pos.turn, why: 'checkmate' } : { winner: null, why: 'stalemate' };
    if (pos.half >= 100) return { winner: null, why: 'fifty moves without a capture or a pawn move' };
    if (pos.hist.filter(h => h === pos.hash).length >= 3) return { winner: null, why: 'the same position three times' };
    if (chBare(pos.b)) return { winner: null, why: 'too few pieces left to mate' };
    if (pos.n >= 400) return { winner: null, why: 'a very long game' };
    return null;
  },
  // He looks 2 to 4 moves ahead (more when fresh), captures followed to the end. Early on he varies his opening
  // among moves about as good as each other; now and then (more when tired or low) he goes with one that only
  // looks fine: up to a pawn or two worse, never one that walks into mate.
  think(pos, strength, rng = Math.random) {
    const depth = strength < .45 ? 2 : strength < .8 ? 3 : 4;
    const { scored } = chSearch(chState(pos), depth, CH_BUDGET);
    if (scored.length === 1) return { move: chObj(scored[0][0]), slip: false, ms: 900 + rng() * 700 };
    const best = scored[0][1], top = scored.filter(s => s[1] >= best - (pos.n < 10 ? 12 : 6));
    let pick = top[Math.floor(rng() * top.length)];
    if (rng() > .45 + .55 * strength) {
      const near = scored.filter(s => s[1] < best - 6 && s[1] >= best - (30 + 170 * (1 - strength)) && s[1] > -9e4);
      if (near.length) pick = near[Math.floor(rng() * Math.min(3, near.length))];
    }
    const ms = pos.n < 6 ? 1200 + rng() * 1300 : 1800 + Math.min(scored.length, 30) * 60 + rng() * 2400 + (Math.abs(best) < 120 ? 700 : 0);
    return { move: chObj(pick[0]), slip: pick[1] < best - 6, ms };
  },
  moment(before, m, after) {
    const end = this.over(after);
    if (end) return end.winner === null ? 'draw' : 'win';
    const last = after.last;
    if (chMateIn1(before)) return 'missed_mate';
    if (last.promo) return 'promote';
    if (last.cap === 5) return 'queen';
    if (chFork(after.b, m.to)) return 'fork';
    if (chHangs(before, after) && chLegal(before).some(x => !chHangs(before, this.play(before, x)))) return 'hang';   // (only when it could have been helped)
    if (chInCheck(chState(after))) return 'check';
    if (last.cap >= 2) return 'capture';
    if (last.castle) return 'castle';
    return '';
  },
  describe(pos, his) {
    const list = s => { const n = chTaken(pos.b, s); return [5, 4, 3, 2, 1].filter(t => n[t]).map(t => n[t] > 1 ? `${n[t]} ${CH_NAMES[t]}s` : `a ${CH_NAMES[t]}`).join(', ') || 'nothing'; };
    const pts = s => { const n = chTaken(pos.b, s); return n[1] + 3 * (n[2] + n[3]) + 5 * n[4] + 9 * n[5]; };
    const d = pts(his) - pts(1 - his);
    let out = `You play ${this.marks[his]}. Besides the kings, you have ${list(his)}; the visitor has ${list(1 - his)}. `
      + (d ? `You are ${Math.abs(d)} point${Math.abs(d) === 1 ? '' : 's'} ${d > 0 ? 'ahead' : 'behind'} in material (pawn 1, knight or bishop 3, rook 5, queen 9).` : 'Material is even.');
    if (pos.last) {
      const L = pos.last, mine = L.side === his, hits = chHits(pos.b, L.to).filter(x => pos.b[x] && (pos.b[x] >> 3) !== L.side && (pos.b[x] & 7) > 1);
      out += ` Last move: ${chSay(L, his)}.`;
      if (hits.length) out += ` That ${CH_NAMES[pos.b[L.to] & 7]} now attacks ${hits.map(x => `${mine ? 'their' : 'your'} ${CH_NAMES[pos.b[x] & 7]} on ${chSq(x)}`).join(' and ')}.`;
    }
    if (chInCheck(chState(pos))) out += pos.turn === his ? ' Your king is in check.' : ' Their king is in check.';
    return out;
  },
  clicks: m => m.promo ? [m.from, m.to, m.promo] : [m.from, m.to],
  hint(pos, sel) {
    if (sel.length === 2) return 'Your pawn is through! Pick what it becomes.';
    if (sel.length) return 'Now where it goes.';
    return chInCheck(chState(pos)) ? 'Check! Your move: get your king out of it.' : 'Your move: pick a piece.';
  },
  steps(m, before, his) {
    const s = before.turn, me = s === his, kind = chInt(before, m) >> 15, out = [];
    const at = kind === 1 ? m.to + (s ? -8 : 8) : before.b[m.to] ? m.to : -1;
    if (at >= 0) {   // what he takes comes off first, to his heap on his right
      const [x, z] = chPile(me, before.taken[s].length);
      out.push({ at: dr3(at, his), take: 'q' + at }, { at: [x, z], put: true, to: [[x, 0, z]] });
    }
    out.push({ at: dr3(m.from, his), pick: 'q' + m.from }, { at: dr3(m.to, his), put: true });
    if (kind === 2) {
      const rf = m.to > m.from ? m.from + 3 : m.from - 4, rt = m.to > m.from ? m.from + 1 : m.from - 1;
      out.push({ at: dr3(rf, his), pick: 'q' + rf }, { at: dr3(rt, his), put: true });
    }
    return out;
  },
  cell: (m, his) => dr3(m.to, his),
  panel: {
    layout: (w, h) => { const s = Math.min(w, h) * .84, c = s / 8; return { x0: (w - s) / 2, y0: (h - s) / 2, c, r: c * .4 }; },
    xy: (q, L, his) => { const [c, r] = drView(q, his); return [L.x0 + (c + .5) * L.c, L.y0 + (r + .5) * L.c]; },
    // the four pieces a pawn can become, in a row by the square it reached
    picker(L, to, his) {
      const [x, y] = this.xy(to, L, his), cx = Math.min(Math.max(x, L.x0 + 2 * L.c), L.x0 + 6 * L.c);
      const cy = y + (y < L.y0 + 4 * L.c ? 1.05 : -1.05) * L.c;
      return ['q', 'r', 'b', 'n'].map((id, i) => [id, cx + (i - 1.5) * L.c, cy]);
    },
    spot(x, y, w, h, pos, his, sel = []) {
      const L = this.layout(w, h);
      if (sel.length === 2) {
        for (const [id, bx, by] of this.picker(L, sel[1], his)) if (Math.abs(x - bx) < L.c / 2 && Math.abs(y - by) < L.c * .55) return id;
        return null;
      }
      const col = Math.floor((x - L.x0) / L.c), row = Math.floor((y - L.y0) / L.c);
      if (col < 0 || col > 7 || row < 0 || row > 7) return null;
      return his === 0 ? (7 - row) * 8 + 7 - col : row * 8 + col;
    },
    pick(x, y, w, h, pos, ui) { return clickPick(chess, pos, ui.sel || [], this.spot(x, y, w, h, pos, ui.his, ui.sel || [])); },
    draw(ctx, w, h, pos, ui) {
      const P = this, L = P.layout(w, h), his = ui.his ?? 1, c = L.c, sel = ui.sel || [];
      const at = q => P.xy(q, L, his), paper = '#f6ecd4';
      ctx.clearRect(0, 0, w, h);
      const key = `${w}x${h}:${his}`;
      if (P.bgKey !== key) {   // the board, with the files and ranks in faint ink in the edge squares
        P.bg = Object.assign(document.createElement('canvas'), { width: w, height: h });
        const g = P.bg.getContext('2d');
        inkChequer(g, L);
        g.fillStyle = 'rgba(59,42,26,.55)'; g.font = `${Math.round(c * .26)}px VT323, monospace`;
        for (let i = 0; i < 8; i++) {
          const file = his === 0 ? 7 - i : i, rank = his === 0 ? i + 1 : 8 - i;
          g.textAlign = 'right'; g.textBaseline = 'bottom'; g.fillText('abcdefgh'[file], L.x0 + (i + 1) * c - 3, L.y0 + 8 * c - 1);
          g.textAlign = 'left'; g.textBaseline = 'top'; g.fillText(String(rank), L.x0 + 3, L.y0 + i * c + 2);
        }
        P.bgKey = key;
      }
      ctx.drawImage(P.bg, 0, 0);
      const last = pos.last;
      if (last) for (const q of [last.from, last.to]) { const [x, y] = at(q); ctx.fillStyle = 'rgba(190,140,60,.2)'; ctx.fillRect(x - c / 2 + 2, y - c / 2 + 2, c - 4, c - 4); }
      const S = chState(pos);
      if (chInCheck(S)) { const [x, y] = at(S.kings[pos.turn]); inkRing(ctx, x, y, c * .47, 700 + S.kings[pos.turn], 2.8, '#a3271b'); }
      if (ui.mine && sel.length < 2) for (const id of nextClicks(chess, pos, sel)) {   // where the visitor may click next
        const [x, y] = at(id), big = id === ui.hover;
        ctx.fillStyle = big ? 'rgba(122,92,48,.24)' : 'rgba(122,92,48,.14)';
        if (sel.length && pos.b[id]) { ctx.lineWidth = c * .07; ctx.strokeStyle = ctx.fillStyle; ctx.beginPath(); ctx.arc(x, y, c * .44, 0, Math.PI * 2); ctx.stroke(); }
        else if (sel.length || big) { ctx.beginPath(); ctx.arc(x, y, big ? c * .3 : c * .14, 0, Math.PI * 2); ctx.fill(); }
      }
      if (sel.length) { const [x, y] = at(sel[0]); ctx.fillStyle = 'rgba(122,92,48,.22)'; ctx.fillRect(x - c / 2 + 1, y - c / 2 + 1, c - 2, c - 2); }
      // the pieces: the latest move glides home, what it took fades, a castling rook hops over with it
      const g = ui.grow && ui.prev && last ? ui.grow : null, p = g ? ease(g.p) : 1, moving = new Map();
      const lerp = (a, b) => [a[0] + (b[0] - a[0]) * p, a[1] + (b[1] - a[1]) * p - Math.sin(p * Math.PI) * c * .12];
      if (g) {
        moving.set(last.to, lerp(at(last.from), at(last.to)));
        if (last.castle) { const rf = last.to > last.from ? last.from + 3 : last.from - 4, rt = last.to > last.from ? last.from + 1 : last.from - 1; moving.set(rt, lerp(at(rf), at(rt))); }
        if (last.cap) { const v = ui.prev.b[last.at], [x, y] = at(last.at); chGlyph(ctx, x, y, c * .84, v & 7, v >> 3, ui.colors[v >> 3], paper, 1 - p); }
      }
      const draw = q => {
        const v = pos.b[q], [x, y] = moving.get(q) || at(q), t = g && q === last.to && last.promo && p < 1 ? 1 : v & 7;
        chGlyph(ctx, x, y, c * .84, t, v >> 3, ui.colors[v >> 3], paper, 1);
      };
      for (let q = 0; q < 64; q++) if (pos.b[q] && !moving.has(q)) draw(q);
      for (const q of moving.keys()) draw(q);
      // what each has taken, along their own edge (his at the top)
      for (const s of [0, 1]) {
        const list = pos.taken[s].slice().sort((a, b) => b - a), top = s === his, y = top ? L.y0 / 2 : h - L.y0 / 2;
        list.forEach((t, j) => chGlyph(ctx, L.x0 + c * .3 + j * c * .42, y, c * .52, t, 1 - s, ui.colors[1 - s], paper, .85));
      }
      if (sel.length === 2) {   // a pawn through: what it becomes
        const cells = P.picker(L, sel[1], his), s = pos.turn;
        const x0 = cells[0][1] - c / 2 - 4, y0 = cells[0][2] - c * .55;
        ctx.fillStyle = 'rgba(244,233,208,.97)'; ctx.fillRect(x0, y0, 4 * c + 8, c * 1.1);
        inkLine(ctx, x0, y0, x0 + 4 * c + 8, y0, 801, 2.2); inkLine(ctx, x0 + 4 * c + 8, y0, x0 + 4 * c + 8, y0 + c * 1.1, 802, 2.2);
        inkLine(ctx, x0 + 4 * c + 8, y0 + c * 1.1, x0, y0 + c * 1.1, 803, 2.2); inkLine(ctx, x0, y0 + c * 1.1, x0, y0, 804, 2.2);
        for (const [id, x, y] of cells) {
          if (id === ui.hover) { ctx.fillStyle = 'rgba(122,92,48,.18)'; ctx.fillRect(x - c / 2 + 2, y - c / 2, c - 4, c); }
          chGlyph(ctx, x, y, c * .84, CH_PROMO[id], s, ui.colors[s], paper, 1);
        }
      }
    },
  },
  table(THREE) {
    const make = chessKit(THREE);
    return pieceTable(THREE, {
      board: chalkBoard(THREE, .5, DR_Z, chalkChequer), make, tall: true, foot: .016,
      hop: (p, pos) => p.kind === 'knight' || (p.kind === 'rook' && pos.last?.castle) ? .05 : .004,
      pieces(pos, his) {
        const out = [], mated = pos.last && chess.over(pos)?.why === 'checkmate' ? pos.turn : -1;
        for (let q = 0; q < 64; q++) {
          const v = pos.b[q];
          if (!v) continue;
          const s = v >> 3, [x, z] = dr3(q, his);
          const p = { key: 'q' + q, side: s, kind: CH_NAMES[v & 7], x, z, face: s === his ? Math.PI / 2 : -Math.PI / 2 };   // (knights look across the board)
          if (s === mated && (v & 7) === 6) { const [mx, mz] = dr3(pos.last.to, his); p.fall = [x - mx, z - mz]; }   // (away from the piece that mated it)
          out.push(p);
        }
        for (const s of [0, 1]) pos.taken[s].forEach((t, j) => {
          const [x, z] = chPile(s === his, j);
          out.push({ key: `c${s}-${j}`, side: 1 - s, kind: CH_NAMES[t], x, z, face: 0, off: true });
        });
        return out;
      },
    });
  },
};
// what each has taken, standing in rows of three to their right of the board
const chPile = (me, j) => [-.285 - (j % 3) * .034, me ? -.05 - Math.floor(j / 3) * .036 : .09 + Math.floor(j / 3) * .036];

// ---- the pieces in ink: plain carved shapes (no crosses or mitres: the king wears a crown with a ball on it, the
// bishop a tall pointed cap). Drawn part by part, back to front, so each part's outline shows like a carved joint.
// White pieces are paper with an ink outline, black ones solid ink; the ink is each player's own colour.
const CH_PARTS = (() => {
  const base = c => { c.moveTo(-.31, .43); c.lineTo(.31, .43); c.quadraticCurveTo(.33, .31, .22, .3); c.lineTo(-.22, .3); c.quadraticCurveTo(-.33, .31, -.31, .43); c.closePath(); };
  const collar = (y, rx) => c => c.ellipse(0, y, rx, .04, 0, 0, Math.PI * 2);
  const body = (w0, w1, y1) => c => { c.moveTo(-w0, .32); c.quadraticCurveTo(-w1 * 1.6, (y1 + .32) / 2, -w1, y1); c.lineTo(w1, y1); c.quadraticCurveTo(w1 * 1.6, (y1 + .32) / 2, w0, .32); c.closePath(); };
  const ball = (x, y, r) => c => { c.moveTo(x + r, y); c.arc(x, y, r, 0, Math.PI * 2); };
  return [null,
    [body(.2, .06, -.04), collar(-.05, .14), ball(0, -.19, .12), base],                         // pawn
    [c => {                                                                                      // knight, looking left
      c.moveTo(.24, .32); c.quadraticCurveTo(.3, 0, .19, -.2); c.quadraticCurveTo(.13, -.33, .05, -.41); c.lineTo(-.01, -.31);
      c.quadraticCurveTo(-.16, -.29, -.25, -.13); c.quadraticCurveTo(-.35, -.02, -.29, .05); c.quadraticCurveTo(-.22, .09, -.13, .03);
      c.quadraticCurveTo(-.07, .01, -.03, .07); c.quadraticCurveTo(-.16, .19, -.2, .32); c.closePath();
    }, base],
    [body(.19, .065, 0), c => {                                                                  // bishop: a tall pointed cap
      c.moveTo(0, -.37); c.quadraticCurveTo(.21, -.2, .13, -.07); c.quadraticCurveTo(0, -.01, -.13, -.07); c.quadraticCurveTo(-.21, -.2, 0, -.37); c.closePath();
    }, collar(-.01, .15), ball(0, -.41, .045), base],
    [c => { c.moveTo(-.2, .32); c.lineTo(-.17, -.15); c.lineTo(.17, -.15); c.lineTo(.2, .32); c.closePath(); },   // rook
     c => { const pts = [[-.25, -.12], [-.25, -.4], [-.15, -.4], [-.15, -.31], [-.05, -.31], [-.05, -.4], [.05, -.4], [.05, -.31], [.15, -.31], [.15, -.4], [.25, -.4], [.25, -.12]];
            c.moveTo(...pts[0]); for (const p of pts.slice(1)) c.lineTo(...p); c.closePath(); }, base],
    [body(.22, .09, -.08), c => {                                                                // queen: a coronet of five points
      const pts = [[-.16, -.06], [-.27, -.3], [-.19, -.18], [-.14, -.36], [-.07, -.19], [0, -.41], [.07, -.19], [.14, -.36], [.19, -.18], [.27, -.3], [.16, -.06]];
      c.moveTo(...pts[0]); for (const p of pts.slice(1)) c.lineTo(...p); c.closePath();
    }, c => { for (const [x, y] of [[-.27, -.3], [-.14, -.36], [0, -.41], [.14, -.36], [.27, -.3]]) ball(x, y, .036)(c); }, collar(-.06, .16), base],
    [body(.22, .1, -.06), c => {                                                                 // king: a crown with a ball on top
      c.moveTo(-.2, -.06); c.lineTo(-.25, -.27); c.quadraticCurveTo(-.18, -.32, -.11, -.25); c.quadraticCurveTo(0, -.36, .11, -.25);
      c.quadraticCurveTo(.18, -.32, .25, -.27); c.lineTo(.2, -.06); c.closePath();
    }, ball(0, -.385, .06), ball(0, -.465, .026), collar(-.06, .17), base],
  ];
})();
const CH_DETAIL = { 2: c => { c.moveTo(-.07, -.19); c.arc(-.09, -.19, .025, 0, Math.PI * 2); },   // the knight's eye and mane
                    6: c => { c.moveTo(-.22, -.17); c.quadraticCurveTo(0, -.12, .22, -.17); } };
function chGlyph(ctx, x, y, size, t, side, ink, paper, alpha) {
  if (alpha <= 0 || !CH_PARTS[t]) return;
  ctx.save(); ctx.globalAlpha = alpha; ctx.translate(x, y); ctx.scale(size, size);
  ctx.lineJoin = 'round'; ctx.lineCap = 'round'; ctx.lineWidth = 2.2 / size;
  ctx.fillStyle = side ? ink : paper; ctx.strokeStyle = ink;
  for (const part of CH_PARTS[t]) { ctx.beginPath(); part(ctx); ctx.fill(); ctx.stroke(); }
  if (CH_DETAIL[t]) {
    ctx.beginPath(); CH_DETAIL[t](ctx);
    if (side) ctx.strokeStyle = paper;
    ctx.lineWidth = 1.6 / size; ctx.stroke();
    if (t === 2) { ctx.fillStyle = side ? paper : ink; ctx.fill(); }
  }
  ctx.restore();
}
// ---- the pieces on the stone: turned wood (pale birch and dark walnut), the knight's head cut from the same outline as the ink one
function chessKit(THREE) {
  const mats = [new THREE.MeshStandardMaterial({ color: 0xdccca6, roughness: .55 }), new THREE.MeshStandardMaterial({ color: 0x3b2a20, roughness: .45 })];
  const V = (r, y) => new THREE.Vector2(r, y), lathe = pts => new THREE.LatheGeometry(pts.map(p => V(...p)), 20);
  const foot = (r = .0158) => [[0, 0], [r, 0], [r + .0003, .003], [r - .0033, .0055]];
  const sphere = r => new THREE.SphereGeometry(r, 14, 10);
  const head = (() => {   // the knight's outline (as in CH_PARTS), raised and cut out: it looks along -x
    const sh = new THREE.Shape(), P = (x, y) => [x * .05, .009 + (.32 - y) * .05];
    sh.moveTo(...P(.24, .32)); sh.quadraticCurveTo(...P(.3, 0), ...P(.19, -.2)); sh.quadraticCurveTo(...P(.13, -.33), ...P(.05, -.41)); sh.lineTo(...P(-.01, -.31));
    sh.quadraticCurveTo(...P(-.16, -.29), ...P(-.25, -.13)); sh.quadraticCurveTo(...P(-.35, -.02), ...P(-.29, .05)); sh.quadraticCurveTo(...P(-.22, .09), ...P(-.13, .03));
    sh.quadraticCurveTo(...P(-.07, .01), ...P(-.03, .07)); sh.quadraticCurveTo(...P(-.16, .19), ...P(-.2, .32)); sh.closePath();
    const g = new THREE.ExtrudeGeometry(sh, { depth: .009, bevelEnabled: true, bevelThickness: .0018, bevelSize: .0014, bevelSegments: 2, curveSegments: 6 });
    g.translate(0, 0, -.0045);
    return g;
  })();
  const merlon = new THREE.BoxGeometry(.0052, .0046, .0048);
  const PARTS = {
    pawn: [[lathe([...foot(), [.0082, .0105], [.0055, .017], [.0085, .0182], [.0085, .0196], [.0045, .0205], [0, .0205]])], [sphere(.0062), 0, .0258, 0]],
    knight: [[lathe([...foot(), [.011, .008], [0, .0085]])], [head]],
    bishop: [[lathe([...foot(), [.0082, .012], [.0052, .022], [.0085, .0235], [.0085, .0255], [.0055, .0265], [.0072, .0295], [.0078, .0335], [.0062, .0385], [.003, .042], [0, .0435]])],
             [sphere(.0028), 0, .0455, 0]],
    rook: [[lathe([...foot(), [.0105, .009], [.0098, .025], [.0125, .027], [.0125, .032], [0, .032]])],
           ...[0, 1, 2, 3].map(k => [merlon, Math.cos(k * Math.PI / 2 + Math.PI / 4) * .0094, .0342, Math.sin(k * Math.PI / 2 + Math.PI / 4) * .0094, -(k * Math.PI / 2 + Math.PI / 4)])],
    queen: [[lathe([...foot(), [.0088, .013], [.006, .027], [.0098, .0285], [.0098, .0305], [.0065, .0315], [.0085, .039], [.0105, .0435], [.0088, .0445], [0, .041]])],
            [sphere(.0036), 0, .0445, 0], ...[0, 1, 2, 3, 4, 5, 6].map(k => [sphere(.0021), Math.cos(k * Math.PI * 2 / 7) * .0097, .0452, Math.sin(k * Math.PI * 2 / 7) * .0097])],
    king: [[lathe([...foot(.0165), [.0092, .014], [.0068, .03], [.0105, .0315], [.0105, .0335], [.0072, .0345], [.0088, .043], [.0102, .0475], [.0085, .0485], [0, .049]])],
           [sphere(.004), 0, .0528, 0], [sphere(.0019), 0, .0578, 0]],
  };
  return (kind, side) => {
    const g = new THREE.Group();
    for (const [geo, x = 0, y = 0, z = 0, yaw = 0] of PARTS[kind] || PARTS.pawn) {
      const m = new THREE.Mesh(geo, mats[side]); m.position.set(x, y, z); m.rotation.y = yaw; m.castShadow = true; g.add(m);
    }
    return g;
  };
}

// ------------------------------------------------------------------ hnefatafl (11 by 11; the king escapes to a corner)
// Squares r * 11 + c: row 0 is the far row as the board lies (rank 11), column 0 the a-file. Side 0 = the attackers
// (24, round the edges; they move first), side 1 = the defenders (12) and their king, on the throne in the middle.
// A square holds 0 (empty), 1 (an attacker), 2 (a defender) or 3 (the king). Every piece moves like a rook in chess.
// Only the king may stop on the throne or a corner; any piece may pass over the empty throne.
// A piece is taken when the mover closes it in between two of his own along a row or column (the king helps his
// side take), or between one of his own and a corner, or the empty throne. Moving in between two is safe.
// The king is taken when attackers close him in on all four sides, or on three and the empty throne; on the board's
// edge he can't be. He wins on reaching a corner. A side left without a move loses.
const TF_THRONE = 60, TF_CORNERS = [0, 10, 110, 120];
const tfOn = (r, c) => r >= 0 && r < 11 && c >= 0 && c < 11;
const TF_ADJ = [], TF_FAR = [], TF_RAY = [];   // per square, per direction (up, down, left, right): the next square, the one after, the whole line
for (let q = 0; q < 121; q++) {
  const r = Math.floor(q / 11), c = q % 11, dirs = [[-1, 0], [1, 0], [0, -1], [0, 1]];
  TF_ADJ.push(dirs.map(([dr, dc]) => tfOn(r + dr, c + dc) ? q + dr * 11 + dc : -1));
  TF_FAR.push(dirs.map(([dr, dc]) => tfOn(r + 2 * dr, c + 2 * dc) ? q + 2 * (dr * 11 + dc) : -1));
  TF_RAY.push(dirs.map(([dr, dc]) => { const out = []; for (let k = 1; tfOn(r + k * dr, c + k * dc); k++) out.push(q + k * (dr * 11 + dc)); return out; }));
}
const tfCorner = q => q === 0 || q === 10 || q === 110 || q === 120;
const tfSide = v => v === 1 ? 0 : 1;
const tfSq = q => 'abcdefghijk'[q % 11] + (11 - Math.floor(q / 11));
const tfKey = (b, turn) => turn + b.join('');
const tfCount = b => { const n = [0, 0]; for (const v of b) if (v === 1) n[0]++; else if (v === 2) n[1]++; return n; };
const tfCornerDist = q => { const r = Math.floor(q / 11), c = q % 11; return Math.min(r, 10 - r) + Math.min(c, 10 - c); };
const TF_GUARD = [2, 12, 22, 8, 20, 32, 88, 100, 112, 98, 108, 118];   // the three squares across each corner's way in
const TF_BY_CORNER = [1, 11, 9, 21, 99, 111, 109, 119];                 // right beside a corner: an attacker there is easily taken
// what closes a piece of side `victim` in from square f: a piece of the other side, a corner, or the throne standing empty
const tfHostile = (b, f, victim) => b[f] ? tfSide(b[f]) !== victim : tfCorner(f) || f === TF_THRONE;
function tfKingTaken(b, k) {
  for (const n of TF_ADJ[k]) if (n < 0 || !(b[n] === 1 || (n === TF_THRONE && !b[n]))) return false;   // (the edge: never)
  return true;
}
// how close the attackers are round the king: how many of his four sides are shut (an attacker, or the empty throne); -1 on the edge
function tfNear(b, k) {
  let n = 0;
  for (const x of TF_ADJ[k]) { if (x < 0) return -1; if (b[x] === 1 || (x === TF_THRONE && !b[x])) n++; }
  return n;
}
// the king's roads: [corners he could reach this move, roads to a corner he could open this move (by reaching an edge
// square with the way along it clear), and sure ones: edge squares he could reach from which the attackers couldn't
// shut him out next move (both ways open, or the one way with no square an attacker can reach: right by a corner).
// `sure` is looked for only when asked (it costs a little).
function tfRoads(b, k, sure = false) {
  let one = 0, two = 0, safe = 0;
  for (let d = 0; d < 4; d++) {
    const ray = TF_RAY[k][d];
    if (!ray.length || ray.some(x => b[x])) continue;
    const e = ray[ray.length - 1];
    if (tfCorner(e)) { one++; continue; }
    let open = 0, road = null;
    for (const dd of d < 2 ? [2, 3] : [0, 1]) if (!TF_RAY[e][dd].some(x => b[x])) { open++; road = TF_RAY[e][dd]; }
    two += open;
    if (sure && (open === 2 || (open === 1 && !tfReach(b, road.slice(0, -1))))) safe++;
  }
  return [one, two, safe];
}
// can an attacker step onto any of these squares this move?
function tfReach(b, squares) {
  for (const x of squares) for (let d = 0; d < 4; d++) for (const y of TF_RAY[x][d]) { if (!b[y]) continue; if (b[y] === 1) return true; break; }
  return false;
}
// The engine's own board: moves as numbers (from | to << 7), made and unmade in place
const tfState = p => ({ b: Int8Array.from(p.b), turn: p.turn, king: p.king, cnt: tfCount(p.b), dead: !!p.dead, stack: [] });
function tfMake(S, m) {
  const from = m & 127, to = m >> 7, b = S.b, v = b[from], s = tfSide(v), caps = [];
  b[to] = v; b[from] = 0;
  if (v === 3) S.king = to;
  for (let d = 0; d < 4; d++) {
    const n = TF_ADJ[to][d], w = n < 0 ? 0 : b[n];
    if (!w || w === 3 || tfSide(w) === s) continue;
    const f = TF_FAR[to][d];
    if (f >= 0 && tfHostile(b, f, 1 - s)) { caps.push(n); b[n] = 0; S.cnt[1 - s]--; }
  }
  const dead = S.dead;
  if (s === 0 && !dead && TF_ADJ[to].includes(S.king) && tfKingTaken(b, S.king)) S.dead = true;
  S.stack.push([m, v, caps, dead]); S.turn = 1 - S.turn;
  return caps;
}
function tfUnmake(S) {
  const [m, v, caps, dead] = S.stack.pop(), from = m & 127, to = m >> 7, s = tfSide(v);
  S.b[from] = v; S.b[to] = 0;
  if (v === 3) S.king = from;
  for (const n of caps) S.b[n] = s === 0 ? 2 : 1;
  S.cnt[1 - s] += caps.length; S.dead = dead; S.turn = 1 - S.turn;
}
function tfGen(S, out) {
  const b = S.b, s = S.turn;
  for (let q = 0; q < 121; q++) {
    const v = b[q];
    if (!v || tfSide(v) !== s) continue;
    for (let d = 0; d < 4; d++) for (const x of TF_RAY[q][d]) {
      if (b[x]) break;
      if (v !== 3 && (x === TF_THRONE || tfCorner(x))) continue;   // (passing over the throne; a corner ends the line anyway)
      out.push(q | x << 7);
    }
  }
  return out;
}
const tfLegal = memo(p => tfGen(tfState(p), []).map(m => ({ from: m & 127, to: m >> 7 })));
const tfCanTake = p => {   // the attackers to move could capture the king
  const S = tfState(p);
  return tfGen(S, []).some(m => { if (!TF_ADJ[S.king].includes(m >> 7)) return false; tfMake(S, m); const d = S.dead; tfUnmake(S); return d; });
};
// ---- how good a position looks, for the side to move, in hundredths of an attacker: a defender is worth more
// (there are half as many); the king's roads to the corners (a fork, two at once, wins), the room he has, how near
// the nearest corner; attackers closing in on him, or barring the corners' ways in
function tfEval(S) {
  const b = S.b, k = S.king, [one, two, sure] = tfRoads(b, k, S.turn === 1), near = tfNear(b, k);
  if (S.turn === 1 && one) return 9000;   // he walks out next move
  if (S.turn === 1 && sure) return 7000;  // he steps to an edge square they can't shut him out of
  if (S.turn === 0 && near === 3) {       // the attackers to move: can one close the last side?
    const gap = TF_ADJ[k].find(x => !(b[x] === 1 || (x === TF_THRONE && !b[x])));
    if (!b[gap] && gap !== TF_THRONE && TF_RAY[gap].some(ray => { for (const x of ray) if (b[x]) return b[x] === 1; return false; })) return 9000;
  }
  if (S.turn === 0 && one === 1 && !tfCanBlock(b, k)) return -8000;   // a road no attacker can reach in time
  let v = S.cnt[1] * 170 - S.cnt[0] * 100 + two * 95 - tfCornerDist(k) * 8 + (S.turn === 0 ? (one >= 2 ? 6000 : one * 300) : 0);
  v += near < 0 ? 30 : -near * near * 40;
  for (let d = 0; d < 4; d++) for (const x of TF_RAY[k][d]) { if (b[x]) break; v += 4; }
  for (const q of TF_GUARD) if (b[q] === 1) v -= 45;
  for (const q of TF_BY_CORNER) if (b[q] === 1) v += 16;
  return S.turn === 1 ? v : -v;
}
// the king has one open road to a corner: can an attacker step onto it this move? (not onto the corner itself)
function tfCanBlock(b, k) {
  for (let d = 0; d < 4; d++) {
    const ray = TF_RAY[k][d];
    if (ray.length && tfCorner(ray[ray.length - 1]) && !ray.some(x => b[x])) return tfReach(b, ray.slice(0, -1));
  }
  return false;
}
// ---- his look-ahead (as in chess): negamax with alpha-beta, a pass deeper each time while there's time; moves
// tried best-first: the king to a corner, a take, the king's moves, closing on the king, a move that cut off a line before
const TF_WIN = 1e5, TF_BUDGET = 120;
function tfSearch(S, depth, budget, margin = 220) {
  const t0 = clock(), killers = [];
  let nodes = 0, out = false;
  const tick = () => { if (!(++nodes & 511) && clock() - t0 > budget) out = true; return out; };
  const order = (ms, ply) => {
    const b = S.b, s = S.turn, kl = killers[ply];
    const sc = ms.map(m => {
      const from = m & 127, to = m >> 7;
      let v = m === kl ? 400 : 0;
      if (b[from] === 3) v += tfCorner(to) ? 5000 : 60;
      for (let d = 0; d < 4; d++) {
        const n = TF_ADJ[to][d], f = TF_FAR[to][d];
        if (n >= 0 && b[n] && b[n] !== 3 && tfSide(b[n]) !== s && f >= 0 && f !== from && tfHostile(b, f, 1 - s)) v += 1000;
      }
      if (s === 0 && TF_ADJ[to].includes(S.king)) v += 200;
      return v;
    });
    return ms.map((_, i) => i).sort((x, y) => sc[y] - sc[x]).map(i => ms[i]);
  };
  const nega = (d, a, b, ply) => {
    if (S.dead || tfCorner(S.king)) return ply - TF_WIN;   // (the side to move has just lost)
    if (d <= 0 || tick()) return tfEval(S);
    const ms = tfGen(S, []);
    if (!ms.length) return ply - TF_WIN;
    let best = -Infinity;
    for (const m of order(ms, ply)) {
      tfMake(S, m);
      const v = -nega(d - 1, -b, -a, ply + 1);
      tfUnmake(S);
      if (v > best) best = v;
      if (v > a) a = v;
      if (a >= b) { killers[ply] = m; break; }
    }
    return best;
  };
  let scored = order(tfGen(S, []), 0).map(m => [m, 0]);
  if (scored.length < 2) return { scored, depth: 0, nodes };
  let reached = 0;
  for (let d = 1; d <= depth; d++) {
    const next = [];
    let best = -Infinity;
    for (const [m] of scored) {
      if (out && d > 1) break;
      tfMake(S, m);
      const v = -nega(d - 1, -Infinity, -(best - margin), 1);
      tfUnmake(S);
      next.push([m, v]); if (v > best) best = v;
    }
    if (out && d > 1) break;
    scored = next.sort((x, y) => y[1] - x[1]); reached = d;
    if (Math.abs(best) > TF_WIN - 500) break;
  }
  return { scored, depth: reached, nodes, ms: clock() - t0 };
}
const TF_Q = .042, TF_Z = .02;
const tf3 = q => [(q % 11 - 5) * TF_Q, (Math.floor(q / 11) - 5) * TF_Q + TF_Z];
const tfPile = (me, j) => me ? [-.27 - (j % 3) * .03, -.17 + Math.floor(j / 3) * .032] : [.27 + (j % 3) * .03, .21 - Math.floor(j / 3) * .032];
const TF_WHAT = ['', 'attacker', 'defender', 'king'];

export const hnefatafl = {
  id: 'hnefatafl', name: 'Hnefatafl', marks: ['attackers', 'defenders'],
  rules: {
    goal: 'The defenders win by getting their king to a corner square. The attackers win by capturing the king.',
    how: ['A coin decides who plays the attackers (24 pieces round the edges); the attackers move first. The other side has the king, on the throne in the middle, and 12 defenders.',
          'Every piece, the king too, moves in a straight line along a row or column, as far as it likes, but never jumps.',
          'Only the king may stop on the throne or a corner square. Any piece may pass over the empty throne.',
          'Take an enemy piece by closing it in between two of yours along a row or column. A corner, or the empty throne, counts as one of yours. The king helps his side take. Moving in between two enemies is safe.',
          'The king is captured when attackers close him in on all four sides, or on three and the empty throne. On the board\'s edge he can\'t be captured.',
          'A side with no move left loses. The same position three times, or a very long game, is a draw.'],
    tip: 'Attackers: guard the squares round the corners before chasing the king. Defenders: open two roads at once; they can only block one.',
  },
  start() {
    const b = Array(121).fill(0);
    for (const [r, c] of [[0, 3], [0, 4], [0, 5], [0, 6], [0, 7], [1, 5]]) for (const [y, x] of [[r, c], [10 - r, c], [c, r], [c, 10 - r]]) b[y * 11 + x] = 1;
    for (const [r, c] of [[3, 5], [4, 4], [4, 5], [4, 6], [5, 3], [5, 4], [5, 6], [5, 7], [6, 4], [6, 5], [6, 6], [7, 5]]) b[r * 11 + c] = 2;
    b[TF_THRONE] = 3;
    return { b, turn: 0, n: 0, king: TF_THRONE, dead: false, taken: [0, 0], last: null, hist: [tfKey(b, 0)] };
  },
  legal(pos) { return this.over(pos) ? [] : tfLegal(pos); },
  play(pos, m) {
    const S = tfState(pos), s = pos.turn, caps = tfMake(S, m.from | m.to << 7), b = Array.from(S.b), taken = pos.taken.slice();
    taken[s] += caps.length;
    const key = tfKey(b, S.turn);
    return { b, turn: S.turn, n: pos.n + 1, king: S.king, dead: S.dead, taken, last: { from: m.from, to: m.to, caps, side: s, piece: pos.b[m.from] },
             hist: caps.length ? [key] : [...pos.hist, key] };
  },
  over(pos) {
    if (tfCorner(pos.king)) return { winner: 1, why: 'the king escaped to a corner' };
    if (pos.dead) return { winner: 0, why: 'the king was captured' };
    if (!tfLegal(pos).length) return { winner: 1 - pos.turn, why: `the ${pos.turn ? 'defenders' : 'attackers'} had no move left` };
    const key = pos.hist[pos.hist.length - 1];
    if (pos.hist.filter(h => h === key).length >= 3) return { winner: null, why: 'the same position three times' };
    if (pos.n >= 300) return { winner: null, why: 'a very long game' };
    return null;
  },
  // He looks 3 moves ahead (2 when worn out), as far as a moment's thought allows. Early on he varies among
  // moves about as good as each other; now and then (more when tired or low) he goes with one that only looks
  // fine, never one that loses outright, and never past a king's road to a corner he can see.
  think(pos, strength, rng = Math.random) {
    const { scored, depth } = tfSearch(tfState(pos), strength < .45 ? 2 : 3, TF_BUDGET);
    const obj = m => ({ from: m & 127, to: m >> 7 });
    for (const s of scored) {   // back to a position seen before: going round in circles; the third time, it's a draw
      if (Math.abs(s[1]) > 5000) continue;
      const key = tfKey(this.play(pos, obj(s[0])).b, 1 - pos.turn), seen = pos.hist.filter(h => h === key).length;
      if (seen >= 2) s[1] = 0; else if (seen) s[1] -= 40;
    }
    scored.sort((x, y) => y[1] - x[1]);
    if (scored.length === 1) return { move: obj(scored[0][0]), slip: false, ms: 900 + rng() * 700 };
    const best = scored[0][1], top = scored.filter(s => s[1] >= best - (pos.n < 8 ? 15 : 6));
    let pick = top[Math.floor(rng() * top.length)];
    if (best < 5000 && rng() > .45 + .55 * strength) {
      const near = scored.filter(s => s[1] < best - 6 && s[1] >= best - (30 + 150 * (1 - strength)) && s[1] > -5000);
      if (near.length) pick = near[Math.floor(rng() * Math.min(3, near.length))];
    }
    const ms = pos.n < 6 ? 1200 + rng() * 1300 : 1600 + Math.min(scored.length, 40) * 40 + rng() * 2200;
    return { move: obj(pick[0]), slip: pick[1] < best - 6, ms, depth };
  },
  moment(before, m, after) {
    const end = this.over(after);
    if (end) return end.winner === null ? 'draw' : 'win';
    const s = before.turn, caps = after.last.caps.length, [had] = tfRoads(before.b, before.king), [has] = tfRoads(after.b, after.king);
    if (s === 1 ? had > 0 : tfCanTake(before)) return 'missed_win';
    if (caps >= 2) return 'multi';
    if (s === 1) { if (has >= 2) return 'two_roads'; if (has) return 'road'; }
    else {
      if (has && had < 2) return 'missed_block';   // (two roads at once can't both be shut: no blame)
      if (had && !has) return 'block';
      if (tfNear(after.b, after.king) === 3 && tfNear(before.b, before.king) < 3) return 'hemmed';
    }
    return caps ? 'capture' : '';
  },
  describe(pos, his) {
    const n = tfCount(pos.b), k = pos.king, [one] = tfRoads(pos.b, k), near = tfNear(pos.b, k);
    const sides = ['the attackers', 'the defenders and their king'];
    let out = `You play ${sides[his]}; the visitor plays ${sides[1 - his]}. Attackers left: ${n[0]} of 24. Defenders left: ${n[1]} of 12, besides the king. `
      + `The king is on ${tfSq(k)}${k === TF_THRONE ? ' (the throne)' : ''}, ${tfCornerDist(k)} squares from the nearest corner`
      + (near < 0 ? ', on the board\'s edge, where he can\'t be captured.' : `, shut in on ${near} of his four sides (all four captures him).`);
    if (one) out += ` The king has a clear road to ${one > 1 ? 'two corners' : 'a corner'}.`;
    if (pos.last) {
      const L = pos.last;
      out += ` Last move: ${L.side === his ? 'your' : 'their'} ${TF_WHAT[L.piece]} from ${tfSq(L.from)} to ${tfSq(L.to)}`
        + (L.caps.length ? `, taking ${L.caps.length === 1 ? 'one' : L.caps.length} of ${L.side === his ? 'theirs' : 'yours'}.` : '.');
    }
    return out;
  },
  clicks: m => [m.from, m.to],
  hint(pos, sel) {
    if (sel.length) return 'Now where it goes: straight along its row or column.';
    return pos.turn === 1 ? 'Your move: pick a defender, or the king.' : 'Your move: pick an attacker.';
  },
  steps(m, before, his) {
    const s = before.turn, me = s === his, caps = this.play(before, m).last.caps;
    const out = [{ at: tf3(m.from), pick: 'q' + m.from }, { at: tf3(m.to), put: true }];
    if (caps.length) {   // what he took comes off after, to his heap on his right
      const j0 = before.taken[s];
      for (const c of caps) out.push({ at: tf3(c), take: 'q' + c });
      const pile = caps.map((_, j) => { const [x, z] = tfPile(me, j0 + j); return [x, 0, z]; });
      out.push({ at: [pile[0][0], pile[0][2]], put: true, to: pile });
    }
    return out;
  },
  cell: m => tf3(m.to),
  panel: {
    layout: (w, h) => { const s = Math.min(w, h) * .88, c = s / 11; return { x0: (w - s) / 2, y0: (h - s) / 2, c, r: c * .34 }; },
    xy: (q, L) => [L.x0 + (q % 11 + .5) * L.c, L.y0 + (Math.floor(q / 11) + .5) * L.c],
    spot(x, y, w, h) { const L = this.layout(w, h), c = Math.floor((x - L.x0) / L.c), r = Math.floor((y - L.y0) / L.c); return tfOn(r, c) ? r * 11 + c : null; },
    pieces(pos, L) {
      const out = [];
      pos.b.forEach((v, q) => { if (v) { const [x, y] = this.xy(q, L); out.push({ id: q, side: tfSide(v), x, y, hollow: v !== 1, crown: v === 3, alpha: v === 3 && pos.dead ? .5 : 1 }); } });
      return out;
    },
    motion: (m, prev) => ({ to: m.to, from: m.from, via: [], gone: prev ? hnefatafl.play(prev, m).last.caps : [] }),
    pick(x, y, w, h, pos, ui) { return clickPick(hnefatafl, pos, ui.sel || [], this.spot(x, y, w, h)); },
    draw(ctx, w, h, pos, ui) {
      drawBoard(hnefatafl, ctx, w, h, pos, ui, (c, L) => {
        for (const q of [...TF_CORNERS, TF_THRONE]) {   // the corners and the throne, washed and hatched
          const x0 = L.x0 + (q % 11) * L.c, y0 = L.y0 + Math.floor(q / 11) * L.c;
          c.fillStyle = 'rgba(122,92,48,.22)'; c.fillRect(x0, y0, L.c, L.c);
          for (let k = 1; k <= 3; k++) inkLine(c, x0 + L.c * k / 4, y0 + 2, x0 + 2, y0 + L.c * k / 4, q * 7 + k, 1, INK.faint);
        }
        for (let i = 0; i <= 11; i++) {
          const edge = i === 0 || i === 11, wd = edge ? 2.6 : 1.2, col = edge ? INK.grid : 'rgba(59,42,26,.5)';
          inkLine(c, L.x0 + i * L.c, L.y0, L.x0 + i * L.c, L.y0 + 11 * L.c, 501 + i, wd, col);
          inkLine(c, L.x0, L.y0 + i * L.c, L.x0 + 11 * L.c, L.y0 + i * L.c, 531 + i, wd, col);
        }
      });
      // what each side has taken, along their own edge (his at the top)
      const L = this.layout(w, h), his = ui.his ?? 1;
      for (const s of [0, 1]) for (let j = 0; j < pos.taken[s]; j++) {
        const y = s === his ? L.y0 * .5 : h - L.y0 * .5;
        inkStone(ctx, L.x0 + L.r + j * L.r * 1.3, y, L.r * .55, ui.colors[1 - s], 400 + s * 40 + j, { hollow: s === 0, alpha: .75 });
      }
    },
  },
  table(THREE) {
    const board = chalkBoard(THREE, .5, TF_Z, ({ line, ctx, P, k, r }) => {
      const s = 5.5 * TF_Q;
      for (let i = 0; i <= 11; i++) {
        const e = -s + i * TF_Q, w = i % 11 ? .0032 : .0055;
        line(e, -s + TF_Z, e, s + TF_Z, w); line(-s, e + TF_Z, s, e + TF_Z, w);
      }
      for (const q of [...TF_CORNERS, TF_THRONE]) {   // hatched, like the dark squares in chess
        const [x, z] = tf3(q), h = TF_Q / 2 - .004;
        for (let i = -2; i <= 2; i++) {
          const o = i * h * 2 / 3, [a, b] = P(x - h + Math.max(0, o), z - h + Math.max(0, -o)), [c, d] = P(x + h - Math.max(0, -o), z + h - Math.max(0, o));
          ctx.strokeStyle = `rgba(236,232,220,${.2 + r() * .1})`; ctx.lineWidth = .0028 * k;
          ctx.beginPath(); ctx.moveTo(a, b); ctx.lineTo(c, d); ctx.stroke();
        }
      }
    });
    return pieceTable(THREE, {
      board, make: taflKit(THREE), tall: true, foot: .0125,
      pieces(pos, his) {
        const out = [];
        pos.b.forEach((v, q) => {
          if (!v) return;
          const [x, z] = tf3(q), p = { key: 'q' + q, side: tfSide(v), kind: TF_WHAT[v], x, z };
          if (v === 3 && pos.dead) { const [mx, mz] = tf3(pos.last.to); p.fall = [x - mx, z - mz]; }   // (away from the attacker that shut him in)
          out.push(p);
        });
        for (const s of [0, 1]) for (let j = 0; j < pos.taken[s]; j++) {
          const [x, z] = tfPile(s === his, j);
          out.push({ key: `c${s}-${j}`, side: 1 - s, kind: s ? 'attacker' : 'defender', x, z, off: true });
        }
        return out;
      },
    });
  },
};
// ---- the pieces on the stone: plain turned men, dark walnut (attackers) and pale birch (defenders); the king
// taller, with a ring of four small knobs round a ball on top
function taflKit(THREE) {
  const mats = [new THREE.MeshStandardMaterial({ color: 0x3b2a20, roughness: .45 }), new THREE.MeshStandardMaterial({ color: 0xdccca6, roughness: .55 })];
  const lathe = pts => new THREE.LatheGeometry(pts.map(([r, y]) => new THREE.Vector2(r, y)), 18);
  const man = lathe([[0, 0], [.0125, 0], [.0127, .0025], [.0104, .0045], [.0084, .012], [.0092, .0165], [.0078, .0215], [.0045, .0252], [0, .0262]]);
  const king = lathe([[0, 0], [.014, 0], [.0142, .003], [.0115, .005], [.0088, .017], [.0116, .0188], [.0116, .021], [.0084, .022], [.0094, .032], [.0108, .0355], [.0086, .0385], [0, .0395]]);
  const ball = new THREE.SphereGeometry(.0042, 12, 8), knob = new THREE.SphereGeometry(.0022, 8, 6);
  return kind => {
    const g = new THREE.Group(), mat = mats[kind === 'attacker' ? 0 : 1];
    const add = (geo, x = 0, y = 0, z = 0) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = true; g.add(m); };
    if (kind !== 'king') { add(man); return g; }
    add(king); add(ball, 0, .042, 0);
    for (let k = 0; k < 4; k++) add(knob, Math.cos(k * Math.PI / 2) * .0098, .0372, Math.sin(k * Math.PI / 2) * .0098);
    return g;
  };
}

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
  id: 'tali', name: 'Tali (knucklebones)', marks: null, air: 'The bones are in the air…',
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
      group: g, grip: .012,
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
            o.b.position.set(carry.hand[0] + (k % 2 - .5) * .016, carry.hand[1] - .006 + (k >> 1) * .012, carry.hand[2] + ((k >> 1) - .5) * .012);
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

// ------------------------------------------------------------------ hundreds
// Six dice. A turn is a run of throws: from each throw set aside at least one die that scores (only dice of
// the same throw count together), then throw the rest again or stop and bank the turn's points. A throw with
// nothing in it that scores is a bust: the turn's points are lost and the turn passes. Set aside all six,
// every one scoring, and all six are thrown again with the points still riding. Bank HD_GOAL or more and the
// other side has one last turn to beat it; then the higher score wins (level: a draw).
// Like tali, the throws are rolled by the server (brain/games.py): { a: 'throw', keep: [which dice of the last
// throw go aside] } goes up and comes back with r (the faces of the dice thrown); { a: 'stop', keep } banks.
export const HD_GOAL = 3000;
const HD_ALL = [0, 1, 2, 3, 4, 5];
// what these dice score together: 0 unless every one of them counts
export function hdScore(faces) {
  const c = [0, 0, 0, 0, 0, 0, 0];
  for (const f of faces) c[f]++;
  let s = 0, all = true;
  for (let f = 1; f <= 6; f++) {
    if (c[f] >= 3) s += (f === 1 ? 1000 : f * 100) * 2 ** (c[f] - 3);   // three of a kind; each one more doubles it
    else if (f === 1) s += c[f] * 100;
    else if (f === 5) s += c[f] * 50;
    else if (c[f]) all = false;
  }
  if (faces.length === 6) {
    if (c.every((n, f) => !f || n === 1)) return 1500;                    // 1-2-3-4-5-6
    if (c.every(n => n % 2 === 0)) return Math.max(all ? s : 0, 750);      // three pairs
  }
  return all ? s : 0;
}
// the ways to set dice aside from a throw: one per different handful, [{ keep: [indices], s, left }]
export function hdKeeps(faces) {
  const out = [], seen = new Set();
  for (let m = 1; m < 1 << faces.length; m++) {
    const keep = faces.map((_, i) => i).filter(i => m >> i & 1), got = keep.map(i => faces[i]);
    const key = [...got].sort().join(''), s = hdScore(got);
    if (!s || seen.has(key)) continue;
    seen.add(key);
    out.push({ keep, s, left: faces.length - keep.length || 6 });
  }
  return out;
}
export const hdBest = faces => hdKeeps(faces).reduce((a, o) => Math.max(a, o.s), 0);
const hdSays = f => f.join(' · ');
const HD_LAND = (n, of) => {   // where the dice of throw n come to rest
  const r = rngOf(n * 4111 + of * 37 + 7);
  const per = Math.ceil(of / 2), rows = of > 3 ? 2 : 1;   // a loose scatter, two rows of up to three: all of it in easy reach
  return Array.from({ length: of }, (_, i) => {
    const row = rows > 1 && i >= per ? 1 : 0, n = row ? of - per : rows > 1 ? per : of, c = row ? i - per : i;
    return { x: (c - (n - 1) / 2) * .056 + (row ? .018 : -.01) + (r() - .5) * .014, z: -.004 + row * .048 + (r() - .5) * .016, yaw: r() * Math.PI * 2 };
  });
};
const HD_DIE = .02;
// Everything he touches stays in easy reach in front of him (whichever hand is nearer does it): his row of dice
// set aside straight before him, his score chalked to his right, and at the start of his turn the visitor pushes
// all six over to a heap before him.
const hdAside = (j, me) => [(j - 2.5) * .027, me ? -.085 : .125];   // the turn's dice set aside, each side's row
const hdChalk = me => [-.18, me ? -.145 : .265];                      // where each side's score is chalked
const hdHeap = (j, me) => [(me ? 0 : .2) + ((j % 3) - 1) * .026, (me ? -.03 : .14) + (Math.floor(j / 3) - .5) * .026];   // six dice waiting for the next thrower
function hdAt(d, his) {   // where a die is on the stone: [x, z, yaw]
  if (d.at === 'aside') { const [x, z] = hdAside(d.j, d.side === his); return [x, z, .1 * (d.j % 2) - .05]; }
  if (d.at === 'throw') { const l = HD_LAND(d.n, d.of)[d.j]; return [l.x, l.z, l.yaw]; }
  const [x, z] = hdHeap(d.j, d.side === his); return [x, z, .3 * d.j];
}
const hdHand = (table, to) => table.map((d, j) => ({ f: d.f, at: 'heap', j, side: to }));   // the turn passes: the dice go over
// the stopping points: about where one more throw stops paying, by how many dice are left to throw (with one
// die, two throws in three are busts; with six, one in forty). Behind or near the end, he throws on longer.
const HD_BUST = [0, .667, .444, .278, .157, .077, .023];
const HD_ON = [0, 200, 133, 111, 110, 154, 1e9];   // (what throwing on is worth, about: stop at HD_ON / HD_BUST)

export const hundreds = {
  id: 'hundreds', name: 'Hundreds', marks: null, air: 'The dice are in the air…',
  rules: {
    goal: `Bank ${HD_GOAL} points first, then hold on to the lead.`,
    how: ['A coin decides who throws first.',
          'On your turn, throw all six dice. From each throw, set aside at least one die that scores. Then throw the rest again, or stop and bank the turn’s points.',
          'What scores (only dice from the same throw count together): a 1 is 100, a 5 is 50. Three of a kind is 100 times the number (three 1s: 1000). Each die past three doubles it (four 4s: 800). 1-2-3-4-5-6 in one throw: 1500. Three pairs: 750.',
          'A throw with nothing in it that scores is a bust: the turn’s points are lost and the turn passes.',
          'Set aside all six, every one scoring, and you throw all six again, the points still riding.',
          `Bank ${HD_GOAL} or more and the other player gets one last turn to beat your score. Then the higher score wins.`],
    tip: 'An old tavern game with many names and many house rules; these are the stone’s. The fewer dice you throw, the likelier a bust: with one die, two times in three. To play: click the dice you set aside, then Throw or Bank.',
  },
  start: () => ({ score: [0, 0], pts: 0, turn: 0, n: 0, dice: null, sets: [], last: null, chase: null, done: false,
                  table: HD_ALL.map(j => ({ f: [5, 2, 1, 6, 3, 4][j], at: 'heap', j, side: 0 })) }),
  rolled: m => m.a === 'throw',
  legal(pos) {
    if (this.over(pos)) return [];
    if (!pos.dice) return [{ a: 'throw', keep: [] }];
    return hdKeeps(pos.dice.map(d => d.f)).flatMap(o => [{ a: 'throw', keep: o.keep }, { a: 'stop', keep: o.keep }]);
  },
  play(pos, m) {
    const s = pos.turn, score = pos.score.slice(), table = pos.table.map(d => ({ ...d }));
    const kept = pos.dice ? m.keep.map(i => pos.dice[i]) : [], ks = hdScore(kept.map(d => d.f));
    const pts = pos.pts + ks, sets = kept.length ? [...pos.sets, { faces: kept.map(d => d.f), s: ks }] : pos.sets;
    let j = table.filter(d => d.at === 'aside' && d.side === s).length;
    for (const d of kept) table[d.id] = { f: d.f, at: 'aside', j: j++, side: s };
    const ends = pos.chase !== null;   // (this was the last turn, to beat the one who got there first)
    if (m.a === 'stop') {
      score[s] += pts;
      const chase = pos.chase ?? (score[s] >= HD_GOAL ? s : null);
      return { score, pts: 0, turn: 1 - s, n: pos.n + 1, dice: null, sets: [], table: hdHand(table, 1 - s), chase, done: ends,
               last: { stop: true, banked: pts, side: s, sets, reached: !ends && chase === s, from: pos.dice.map(d => d.f), kept: m.keep } };
    }
    let ids = pos.dice ? pos.dice.filter((_, i) => !m.keep.includes(i)).map(d => d.id) : HD_ALL;
    const sweep = !ids.length;
    if (sweep) ids = HD_ALL;
    const dice = m.r.map((f, k) => ({ f, id: ids[k] }));
    for (const [k, d] of dice.entries()) table[d.id] = { f: d.f, at: 'throw', j: k, of: dice.length, n: pos.n };
    const best = hdBest(m.r), last = { r: m.r, best, side: s, n: pos.n, sweep, lost: best ? 0 : pts, sets };
    if (!best) return { score, pts: 0, turn: 1 - s, n: pos.n + 1, dice: null, sets: [], table: hdHand(table, 1 - s), last, chase: pos.chase, done: ends };
    return { score, pts, turn: s, n: pos.n + 1, dice, sets, table, last, chase: pos.chase, done: false };
  },
  over(pos) { if (!pos.done) return null; const [a, b] = pos.score; return { winner: a > b ? 0 : b > a ? 1 : null }; },
  // Which dice to set aside, and whether to throw on: each way of setting aside is worth its points, plus
  // about what throwing on with the dice left is worth, less the turn's points times the chance of a bust.
  // Tired or low, he's rasher or more timid than he means to be, and now and then sets aside a lesser handful.
  think(pos, strength, rng = Math.random) {
    const s = pos.turn, mine = pos.score[s], theirs = pos.score[1 - s];
    if (!pos.dice) return { move: { a: 'throw', keep: [] }, ms: 900 + rng() * 900, slip: false };
    const opts = hdKeeps(pos.dice.map(d => d.f)), most = opts.reduce((a, o) => o.s > a.s ? o : a);
    if (pos.chase !== null) {   // the last turn: past their score, bank; short of it, banking is no use, so throw on
      if (mine + pos.pts + most.s > theirs) return { move: { a: 'stop', keep: most.keep }, ms: 900 + rng() * 600, slip: false };
      const on = opts.map(o => ({ o, v: (1 - HD_BUST[o.left]) * (1 + o.s / 1000) })).sort((a, b) => b.v - a.v)[0].o;
      return { move: { a: 'throw', keep: on.keep }, ms: 1300 + rng() * 1500, slip: false };
    }
    if (mine + pos.pts + most.s >= HD_GOAL) return { move: { a: 'stop', keep: most.keep }, ms: 900 + rng() * 600, slip: false };
    const urge = (theirs >= HD_GOAL - 350 ? 3 : theirs - mine > 600 ? 1.35 : mine - theirs > 600 ? .8 : 1)
               * (1 + (1 - strength) * (rng() * 1.3 - .55));
    const go = opts.map(o => ({ o, v: (1 - HD_BUST[o.left]) * (pos.pts + o.s) + HD_ON[o.left] * urge })).sort((a, b) => b.v - a.v);
    let pick = go[0], slip = false;
    if (go.length > 1 && rng() > .5 + .5 * strength && go[1].v > go[0].v * .8) { pick = go[1]; slip = true; }
    const bank = pos.pts + most.s, on = pick.v > bank;
    const close = Math.abs(pick.v - bank) < bank * .12;
    return { move: on ? { a: 'throw', keep: pick.o.keep } : { a: 'stop', keep: most.keep }, slip,
             ms: 1100 + rng() * 1300 + Math.min(opts.length, 8) * 120 + (close ? 1000 : 0) };
  },
  moment: () => '',   // (the server knows the throw before anyone; it says what a throw meant)
  describe(pos, his) {
    return `Scores (to ${HD_GOAL}): you ${pos.score[his]}, the visitor ${pos.score[1 - his]}. `
      + (pos.chase !== null && !pos.done ? `${pos.chase === his ? 'You' : 'They'} got there first: ${pos.chase === his ? 'they have' : 'you have'} one last turn to beat it. ` : '')
      + `${pos.turn === his ? 'Your' : 'Their'} turn, ${pos.pts} points riding on it.`;
  },
  hint(pos, sel = []) {
    if (!pos.dice) return pos.chase !== null ? `Your last turn: beat ${pos.score[pos.chase]}. Throw all six dice.` : 'Your turn: throw all six dice.';
    if (!sel.length) return 'Click the dice that score to set them aside: 1s, 5s, three of a kind…';
    const s = hdScore(sel.map(i => pos.dice[i].f)), left = pos.dice.length - sel.length || 6;
    return s ? `Set aside ${s}: throw ${left === 6 ? 'all six' : `the other ${left}`} again, or bank ${pos.pts + s}.`
             : 'Those don’t all score together. Click a die again to put it back.';
  },
  // his hand: the dice he sets aside picked up one by one and set down together in his row, then the dice to
  // throw gathered up (a heap at a time) and shaken; to bank, he chalks his new score instead
  steps(m, before, his) {
    const me = before.turn === his, out = [], kept = before.dice ? m.keep.map(i => before.dice[i]) : [];
    const sweep = m.a === 'throw' && before.dice && kept.length === before.dice.length;
    const mid = ids => ids.map(id => hdAt(before.table[id], his)).reduce((a, p) => [a[0] + p[0] / ids.length, a[1] + p[1] / ids.length], [0, 0]);
    if (kept.length && !sweep) {
      let j = before.table.filter(d => d.at === 'aside' && d.side === before.turn).length;
      for (const d of kept) out.push({ at: hdAt(before.table[d.id], his).slice(0, 2), grab: [d.id], dwell: .22 });
      const drop = {}; for (const d of kept) drop[d.id] = hdAside(j++, me);
      const xs = Object.values(drop);
      out.push({ at: [xs.reduce((a, p) => a + p[0], 0) / xs.length, xs[0][1]], drop, dwell: .22 });
    }
    if (m.a === 'stop') { const [x, z] = hdChalk(me); out.push({ at: [x + .02, z], dwell: .5 }); return out; }
    const ids = sweep || !before.dice ? HD_ALL : before.dice.filter((_, i) => !m.keep.includes(i)).map(d => d.id);
    for (const at of ['heap', 'throw', 'aside']) {
      const heap = ids.filter(id => before.table[id].at === at && !(sweep && kept.some(d => d.id === id)));
      if (heap.length) out.push({ at: mid(heap), grab: heap, dwell: .22 });
    }
    if (sweep) out.push({ at: mid(kept.map(d => d.id)), grab: kept.map(d => d.id), dwell: .22 });
    out.push({ at: [0, -.04], shake: true });
    return out;
  },
  hand(steps) {   // the hand on the side of what he picks up and chalks (the row and the heap are straight before him)
    const g = steps.filter(st => !st.shake && !st.drop);
    return g.length && g.reduce((a, st) => a + st.at[0], 0) / g.length > .02 ? 'L' : 'R';
  },
  cell: () => [0, 0],
  panel: {
    layout: (w, h) => ({ dice: HD_ALL.map(i => [w * (.135 + i * .146), h * .29]), d: w * .052,
                         btn: [[w * .1, h * .7, w * .38, h * .1], [w * .52, h * .7, w * .38, h * .1]] }),
    spot(x, y, w, h, pos) {
      const L = this.layout(w, h);
      if (pos.dice) for (let i = 0; i < pos.dice.length; i++) { const [cx, cy] = L.dice[i]; if (Math.abs(x - cx) < L.d * 1.25 && Math.abs(y - cy) < L.d * 1.4) return 'd' + i; }
      for (let i = 0; i < 2; i++) { const [bx, by, bw, bh] = L.btn[i]; if (x >= bx && x <= bx + bw && y >= by && y <= by + bh) return i ? 'stop' : 'throw'; }
      return null;
    },
    pick(x, y, w, h, pos, ui = {}) {
      const id = this.spot(x, y, w, h, pos), sel = ui.sel || [];
      if (!id) return { sel };
      if (id[0] === 'd') { const i = +id.slice(1); return { sel: sel.includes(i) ? sel.filter(v => v !== i) : [...sel, i].sort((a, b) => a - b) }; }
      if (!pos.dice) return id === 'throw' ? { move: { a: 'throw', keep: [] } } : { sel };
      if (!sel.length || !hdScore(sel.map(i => pos.dice[i].f))) return { sel };
      return { move: { a: id === 'stop' ? 'stop' : 'throw', keep: sel.slice() } };
    },
    draw(ctx, w, h, pos, ui) {
      const L = this.layout(w, h), his = ui.his ?? 1, font = n => `${n}px VT323, monospace`, sel = ui.sel || [];
      ctx.clearRect(0, 0, w, h);
      ctx.textBaseline = 'middle';
      for (const [side, y] of [[his, h * .09], [1 - his, h * .93]]) {   // the scores: his at the top, the visitor's at the bottom
        const color = ui.colors[side];
        ctx.fillStyle = color; ctx.font = font(32); ctx.textAlign = 'left';
        ctx.fillText(side === his ? 'Rooken' : ui.you || 'You', w * .05, y);
        ctx.textAlign = 'right'; ctx.fillText(`${pos.score[side]}`, w * .95, y);
        const bar = Math.min(1, pos.score[side] / HD_GOAL);   // how far along to the goal
        inkLine(ctx, w * .3, y + 2, w * .78, y + 2, 600 + side, 1.2, INK.faint);
        if (bar > 0) inkLine(ctx, w * .3, y + 2, w * (.3 + .48 * bar), y + 2, 610 + side, 3, color);
        if (pos.turn === side && !hundreds.over(pos)) inkLine(ctx, w * .04, y + 19, w * .22, y + 19, 400 + side, 2, color);   // whose turn
      }
      if (pos.chase !== null && !pos.done) {
        ctx.fillStyle = ui.colors[1 - pos.chase]; ctx.font = font(25); ctx.textAlign = 'center';
        ctx.fillText(`${1 - pos.chase === his ? 'Rooken’s' : ui.you === 'You' ? 'Your' : `${ui.you}’s`} last turn: beat ${pos.score[pos.chase]}`, w / 2, h * .185);
      }
      const last = pos.last, p = ui.grow ? ease(ui.grow.p) : 1, thrower = pos.dice ? pos.turn : last?.side;
      // his choice as he makes it: each die he means to set aside is ringed as his fingers reach it
      let picked = [];
      if (pos.dice && ui.reach?.move?.keep?.length) {
        const got = new Set(ui.reach.steps.slice(0, ui.reach.k).flatMap(st => st.grab || []));
        picked = ui.reach.move.keep.filter(i => got.has(pos.dice[i].id));
      }
      // after a bank the throw it came from stays, with the dice set aside from it ringed; after a bust, faint
      const faces = pos.dice ? pos.dice.map(d => d.f) : last?.r || last?.from || null;
      const ringed = pos.dice ? (picked.length ? picked : sel) : last?.stop ? last.kept || [] : [];
      if (faces) {
        const color = ui.colors[thrower ?? 0], bust = !pos.dice && last?.r;
        ctx.save(); ctx.globalAlpha = p;
        faces.forEach((f, i) => {
          const [cx, cy] = L.dice[i], on = ringed.includes(i), hov = ui.hover === 'd' + i && ui.mine;
          if (hov && !on) { ctx.fillStyle = 'rgba(122,92,48,.14)'; ctx.fillRect(cx - L.d * 1.25, cy - L.d * 1.35, L.d * 2.5, L.d * 2.7); }
          inkDie(ctx, cx, cy - (on ? L.d * .35 : 0) - (1 - p) * 14, L.d, f, color, (last?.n ?? 0) * 6 + i, { faint: bust || (last?.stop && !on), mark: on });
        });
        ctx.restore();
      } else { ctx.textAlign = 'center'; ctx.fillStyle = INK.grid; ctx.font = font(27); ctx.fillText('Six dice, waiting', w / 2, L.dice[0][1]); }
      ctx.textAlign = 'center'; ctx.font = font(30);
      if (last) {
        const who = last.side === his ? 'Rooken' : ui.you === 'You' ? 'You' : ui.you, color = ui.colors[last.side];
        const chosen = picked.length ? picked : sel, cs = pos.dice && chosen.length ? hdScore(chosen.map(i => pos.dice[i].f)) : 0;
        ctx.fillStyle = picked.length ? ui.colors[pos.turn] : color;
        const said = last.stop ? `${who} bank${who === 'You' ? '' : 's'} ${last.banked}`
          : !last.best ? `Bust! ${last.lost ? `${last.lost} lost` : 'Nothing scores'}`
          : picked.length ? `${pos.turn === his ? 'Rooken sets' : 'Sets'} aside ${cs}`
          : pos.dice && sel.length ? (cs ? `Set aside: ${cs}` : 'Those don’t all score')
          : `${last.sweep ? 'All six again! ' : ''}Worth up to ${last.best}`;
        ctx.fillText(said, w / 2, h * .425);
      }
      // the turn's dice set aside so far, a handful at a time with what each scored (after a bank: what was
      // banked; after a bust: what was lost, faint)
      const sets = pos.dice ? pos.sets : last?.stop || (last?.r && !last.best) ? last.sets || [] : [];
      if (sets.length) {
        const sd = w * .024, step = sd * 2.3, gap = w * .035, color = ui.colors[pos.dice ? pos.turn : last.side], lost = !pos.dice && !last.stop;
        ctx.font = font(25);
        const lab = t => `${t.s}`, widths = sets.map(t => t.faces.length * step + w * .008 + ctx.measureText(lab(t)).width);
        const total = widths.reduce((a, b) => a + b, 0) + gap * (sets.length - 1), k = Math.min(1, w * .94 / total);
        let x = w / 2 - total * k / 2;
        ctx.save(); ctx.globalAlpha = lost ? .45 : 1;
        sets.forEach((t, g) => {
          t.faces.forEach((f, i) => inkDie(ctx, x + (i * step + sd) * k, h * .515, sd * k, f, color, 900 + g * 7 + i));
          ctx.fillStyle = color; ctx.textAlign = 'left';
          ctx.fillText(lab(t), x + (t.faces.length * step + w * .008) * k, h * .515);
          x += (widths[g] + gap) * k;
        });
        ctx.restore();
      }
      ctx.fillStyle = INK.grid; ctx.font = font(26); ctx.textAlign = 'center';
      if (pos.dice) ctx.fillText(`This turn: ${pos.pts}`, w / 2, h * .6);
      else if (last?.stop && last.sets?.length) ctx.fillText(`Banked: ${last.banked}`, w / 2, h * .6);
      else if (last?.r && !last.best && last.sets?.length) ctx.fillText(`Lost: ${last.lost}`, w / 2, h * .6);
      if (ui.mine) {   // two inked buttons on the parchment
        const s = pos.dice && sel.length ? hdScore(sel.map(i => pos.dice[i].f)) : 0, left = pos.dice ? pos.dice.length - sel.length || 6 : 6;
        const labels = [!pos.dice ? 'Throw all six' : s ? `Throw ${left === 6 ? 'all six' : left} again` : 'Throw',
                        pos.dice ? (s ? `Bank ${pos.pts + s}` : 'Bank') : ''];
        labels.forEach((label, i) => {
          if (!label) return;
          const [bx, by, bw, bh] = L.btn[i], id = i ? 'stop' : 'throw', live = !pos.dice ? !i : !!s;
          ctx.save(); ctx.globalAlpha = live ? 1 : .35;
          if (ui.hover === id && live) { ctx.fillStyle = 'rgba(122,92,48,.16)'; ctx.fillRect(bx, by, bw, bh); }
          inkLine(ctx, bx, by, bx + bw, by, 501 + i, 2.2); inkLine(ctx, bx + bw, by, bx + bw, by + bh, 503 + i, 2.2);
          inkLine(ctx, bx + bw, by + bh, bx, by + bh, 505 + i, 2.2); inkLine(ctx, bx, by + bh, bx, by, 507 + i, 2.2);
          ctx.fillStyle = INK.grid; ctx.font = font(28); ctx.fillText(label, bx + bw / 2, by + bh / 2);
          ctx.restore();
        });
      }
    },
  },
  table(THREE) {
    const g = new THREE.Group(), s = HD_DIE;
    // bone dice with drilled pips: one face texture per number; faces placed as a real die (opposite sides add to 7)
    const faceTex = f => {
      const cv = Object.assign(document.createElement('canvas'), { width: 64, height: 64 }), c = cv.getContext('2d');
      c.fillStyle = '#e8dcc0'; c.fillRect(0, 0, 64, 64);
      c.fillStyle = 'rgba(120,96,60,.12)'; for (let i = 0; i < 40; i++) c.fillRect((i * 37) % 64, (i * 53) % 64, 2, 1);
      c.fillStyle = '#2a2018';
      for (const [x, y] of PIP_AT[f]) { c.beginPath(); c.arc(32 + x * 19, 32 + y * 19, 6, 0, Math.PI * 2); c.fill(); }
      const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; return t;
    };
    const ORDER = [2, 5, 1, 6, 3, 4];   // BoxGeometry's faces: +x, -x, +y, -y, +z, -z
    const mats = ORDER.map(f => new THREE.MeshStandardMaterial({ map: faceTex(f), roughness: .7 }));
    const geo = new THREE.BoxGeometry(s, s, s);
    const UP = { 1: [0, 0], 6: [Math.PI, 0], 2: [0, Math.PI / 2], 5: [0, -Math.PI / 2], 3: [-Math.PI / 2, 0], 4: [Math.PI / 2, 0] };   // [x, z] turns bringing a face up
    const dice = HD_ALL.map(() => {
      const m = new THREE.Mesh(geo, mats); m.castShadow = true; m.rotation.order = 'YXZ'; g.add(m);
      return { m, at: null, fly: null };
    });
    const chalk = [0, 1].map(() => {   // each side's score, chalked on the stone
      const cv = Object.assign(document.createElement('canvas'), { width: 256, height: 64 }), c = cv.getContext('2d');
      const tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace;
      const m = new THREE.Mesh(new THREE.PlaneGeometry(.1, .025), new THREE.MeshStandardMaterial({ map: tex, transparent: true, roughness: 1, depthWrite: false }));
      m.rotation.x = -Math.PI / 2; m.position.y = .0012; g.add(m);
      return { m, c, tex, v: null };
    });
    const write = (o, v) => {
      if (o.v === v) return;
      o.v = v; const c = o.c, r = rngOf(v * 7 + 3);
      c.clearRect(0, 0, 256, 64);
      c.font = 'bold 50px "Segoe Print", "Bradley Hand", "Comic Sans MS", cursive'; c.textAlign = 'center'; c.textBaseline = 'middle';
      for (let k = 0; k < 3; k++) { c.fillStyle = `rgba(236,232,220,${.35 + r() * .2})`; c.fillText(String(v), 128 + (r() - .5) * 3, 34 + (r() - .5) * 3); }
      c.globalCompositeOperation = 'destination-out';
      for (let i = 0; i < 900; i++) { c.fillStyle = `rgba(0,0,0,${.3 + r() * .5})`; c.fillRect(r() * 256, r() * 64, 1 + r() * 2, 1 + r() * 2); }
      c.globalCompositeOperation = 'source-over';
      o.tex.needsUpdate = true;
    };
    let lastN = null, hand = null, tPrev = null;
    return {
      group: g, grip: .012,
      sync(pos, t, carry, his = 1) {
        const dt = tPrev === null ? 0 : Math.min(.1, (t - tPrev) / 1000); tPrev = t;
        if (carry?.hand) hand = carry.hand.slice();
        for (const side of [0, 1]) { const [x, z] = hdChalk(side === his); chalk[side].m.position.set(x, .0012, z); write(chalk[side], pos.score[side]); }
        const n = pos.last?.r ? pos.last.n : -1;
        if (n !== lastN) {          // a new throw: those dice fly in, from his hand or from over the wall
          const first = lastN === null; lastN = n;
          if (!first && n >= 0) {
            const from = pos.last.side === his && hand ? hand : [0, .05, .45];
            pos.table.forEach((d, id) => { if (d.at === 'throw' && d.n === n) dice[id].fly = { t0: t + d.j * 45, from }; });
          }
        }
        const steps = carry?.steps || [], k = carry?.k || 0;
        pos.table.forEach((d, id) => {
          const o = dice[id], [x, z, yaw] = hdAt(d, his), [rx, rz] = UP[d.f];
          let to = [x, s / 2, z], held = false;
          for (let j = 0; j < k && j < steps.length; j++) {   // what his hand has done with it so far this move
            if (steps[j].grab?.includes(id)) held = true;
            else if (steps[j].drop?.[id]) { held = false; to = [steps[j].drop[id][0], s / 2, steps[j].drop[id][1]]; o.at = to.slice(); }
          }
          if (held && carry?.hand) {                  // in his hand (and shaken)
            const n = id;
            o.fly = null; o.at = null; o.goal = null;
            o.m.position.set(carry.hand[0] + ((n % 3) - 1) * .012, carry.hand[1] - .006 + (n > 2 ? .012 : 0), carry.hand[2] + ((n % 2) - .5) * .012);
            o.m.rotation.set(t * .009 + id, t * .006 * (id + 1), id);
            return;
          }
          if (o.fly) {
            const u = Math.min(1, Math.max(0, (t - o.fly.t0) / 640)), e = 1 - (1 - u) ** 2;
            const bounce = u < .72 ? Math.sin(u / .72 * Math.PI) * .085 : Math.sin((u - .72) / .28 * Math.PI) * .014;
            const f = o.fly.from, spin = (1 - e) * (8 + id);
            o.m.position.set(f[0] + (to[0] - f[0]) * e, s / 2 + Math.max(0, (f[1] - .02) * (1 - e)) + bounce, f[2] + (to[2] - f[2]) * e);
            o.m.rotation.set(rx + spin * 1.3, yaw + spin, rz + spin * .7);
            if (u >= 1) { o.fly = null; o.at = to.slice(); }
            return;
          }
          if (!o.at) { o.at = to.slice(); o.goal = d.at; }
          if (o.goal !== d.at) { o.goal = d.at; o.hold = d.at === 'heap' ? t + 900 : 0; }   // (the turn passed: the dice go over once it's been seen)
          if (t < (o.hold || 0)) { o.m.position.set(...o.at); return; }
          const a = 1 - Math.exp(-dt * 9);            // a die moved by hand slides over to its new place
          for (let i = 0; i < 3; i++) o.at[i] += (to[i] - o.at[i]) * a;
          o.m.position.set(...o.at); o.m.rotation.set(rx, yaw, rz);
        });
      },
    };
  },
};
const PIP_AT = { 1: [[0, 0]], 2: [[-1, -1], [1, 1]], 3: [[-1, -1], [0, 0], [1, 1]], 4: [[-1, -1], [1, -1], [-1, 1], [1, 1]],
                 5: [[-1, -1], [1, -1], [0, 0], [-1, 1], [1, 1]], 6: [[-1, -1], [1, -1], [-1, 0], [1, 0], [-1, 1], [1, 1]] };
// a die on the parchment: an inked square with its pips (mark: picked to set aside; faint: a bust)
function inkDie(ctx, x, y, s, face, color, seed, o = {}) {
  const r = rngOf(seed * 17 + 5), tilt = (r() - .5) * .24;
  ctx.save(); ctx.translate(x, y); ctx.rotate(tilt);
  ctx.globalAlpha *= o.faint ? .45 : 1;
  ctx.fillStyle = o.mark ? 'rgba(250,236,196,.98)' : 'rgba(240,228,200,.9)';
  ctx.fillRect(-s, -s, s * 2, s * 2);
  inkLine(ctx, -s, -s, s, -s, seed, 2.4, color); inkLine(ctx, s, -s, s, s, seed + 1, 2.4, color);
  inkLine(ctx, s, s, -s, s, seed + 2, 2.4, color); inkLine(ctx, -s, s, -s, -s, seed + 3, 2.4, color);
  ctx.fillStyle = color;
  for (const [px, py] of PIP_AT[face]) { ctx.beginPath(); ctx.arc(px * s * .52, py * s * .52, s * .15, 0, Math.PI * 2); ctx.fill(); }
  if (o.mark) inkRing(ctx, 0, 0, s * 1.55, seed + 9, 2.2, color);
  ctx.restore();
}

export const GAMES = { tictactoe, morris, draughts, chess, hnefatafl, foxgeese, tali, hundreds };
