// =====================================================================================
// How he gets about. He keeps outside the walls. Every way is found on a half-metre map of what stands on the land
// (trees by the reach of their branches, rocks, the lake, the barrow, the buildings), then rounded into one smooth line.
// Where he is follows from his plan and the clock alone, so everybody watching sees him at the same place.
// =====================================================================================
const CELL = .5, MAP = { x0: -64, z0: -44, w: 232, h: 190 };        // (-64..52 by -44..51)
const BODY = .55, WIDE = 1.7;                                        // the room he needs; the room he likes
const PACE = .95, GATHER = .3, TURN = .85;                           // m/s, m/s², radians a second
const soft = (a, b, x) => { const k = Math.min(1, Math.max(0, (x - a) / (b - a))); return k * k * (3 - 2 * k); };
const angle = a => Math.atan2(Math.sin(a), Math.cos(a));

function landMap(api, camp) {
  const { x0, z0, w, h } = MAP, room = new Float32Array(w * h).fill(9), climb = new Float32Array(w * h), road = new Float32Array(w * h);
  const each = (ax, bx, az, bz, f) => {
    for (let j = Math.max(0, Math.floor((az - z0) / CELL)); j <= Math.min(h - 1, Math.ceil((bz - z0) / CELL)); j++)
      for (let i = Math.max(0, Math.floor((ax - x0) / CELL)); i <= Math.min(w - 1, Math.ceil((bx - x0) / CELL)); i++) {
        const k = j * w + i, d = f(x0 + i * CELL, z0 + j * CELL); if (d < room[k]) room[k] = d;
      }
  };
  const R = 3, disc = (x, z, r) => each(x - r - R, x + r + R, z - r - R, z + r + R, (u, v) => Math.hypot(u - x, v - z) - r);
  const box = (l, r, n, s) => each(l - R, r + R, n - R, s + R, (u, v) => { const dx = Math.max(l - u, u - r), dz = Math.max(n - v, v - s); return dx < 0 && dz < 0 ? Math.max(dx, dz) : Math.hypot(Math.max(0, dx), Math.max(0, dz)); });
  for (const [x, z, s] of api.trees) disc(x, z, 1.06 * s);
  for (const [x, z, r] of api.rocks) disc(x, z, r + .1);
  box(-18.1, 6.5, -5.3, 5.3); box(-27.2, -20.9, -5.2, .9);                       // the keep and its yard; the barrow and its stones
  for (const [l, r, n, s] of api.outerBounds) box(l, r, n, s);
  for (const [x, z] of [[-14, -15], [-9, -15], [-4, -15]]) box(x - 2.2, x + 2.2, z - 2, z + 2);   // (where he may build one day)
  disc(-3.5, 15.8, 4.7);                                                         // the Burrowfolk's hollow
  const [lx, lz] = api.lake; each(lx - 15, lx + 15, lz - 13, lz + 13, (u, v) => { const d = Math.hypot(u - lx, (v - lz) * 1.25); return (d - 11.85) * .85; });
  disc(api.lakeSeat[0], api.lakeSeat[1], .9);                                    // where Rooken fishes
  for (const [x, z, r] of camp) disc(x, z, r);
  // steep ground, on a coarser grid; and the old road, which he crosses rather than follows
  const cw = w / 4 | 0, ch = h / 4 | 0, high = new Float32Array((cw + 2) * (ch + 2));
  for (let j = 0; j < ch + 2; j++) for (let i = 0; i < cw + 2; i++) high[j * (cw + 2) + i] = api.ground(x0 + i * 2, z0 + j * 2);
  for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
    const c = (j >> 2) * (cw + 2) + (i >> 2);
    climb[j * w + i] = Math.hypot(high[c + 1] - high[c], high[c + cw + 2] - high[c]) / 2;
    road[j * w + i] = Math.abs(z0 + j * CELL) < 14 ? soft(3, 1.2, api.roadDist(x0 + i * CELL, z0 + j * CELL)) : 0;
  }
  const at = (x, z) => { const i = Math.round((x - x0) / CELL), j = Math.round((z - z0) / CELL); return i < 0 || j < 0 || i >= w || j >= h ? -1 : j * w + i; };
  return { room, climb, road, at };
}

// The way from a to b, as points about a quarter of a metre apart. extra: [x, z, r] of things in the way just now.
// from: the direction he is already moving in, if he is.
// The open ground nearest a spot that somebody is standing on.
function clearSpot(map, p, extra) {
  const { w, h, x0, z0 } = MAP, open = (x, z) => extra.every(([u, v, q]) => Math.hypot(x - u, z - v) - q >= BODY + .15); if (open(...p)) return p;
  let best = p, bd = 1e9; for (let k = 0; k < w * h; k++) { if (map.room[k] < BODY + .15) continue; const x = x0 + k % w * CELL, z = z0 + (k / w | 0) * CELL, d = Math.hypot(x - p[0], z - p[1]); if (d < bd && open(x, z)) { bd = d; best = [x, z]; } }
  return best;
}
function findWay(map, a, b, extra = [], from = null) {
  const { w, h, x0, z0 } = MAP, n = w * h, { room, climb, road, at } = map;
  const free = (x, z) => { const k = at(x, z); if (k < 0) return -1; let r = room[k]; for (const [u, v, q] of extra) r = Math.min(r, Math.hypot(x - u, z - v) - q); return r; };
  const nearest = p => {                                             // (standing somewhere tight: from the nearest open ground)
    if (free(p[0], p[1]) >= BODY) return at(p[0], p[1]);
    let best = -1, bd = 1e9;
    for (let k = 0; k < n; k++) if (room[k] >= BODY) { const x = x0 + k % w * CELL, z = z0 + (k / w | 0) * CELL, d = Math.hypot(x - p[0], z - p[1]); if (d < bd && free(x, z) >= BODY) { bd = d; best = k; } }
    return best;
  };
  const s = nearest(a), e = nearest(b); if (s < 0 || e < 0) return null;
  const g = new Float32Array(n).fill(1e9), prev = new Int32Array(n).fill(-1), shut = new Uint8Array(n), heap = [], key = [];
  const push = (k, f) => { let i = heap.length; heap.push(k); key.push(f); while (i) { const p = (i - 1) >> 1; if (key[p] <= f) break; heap[i] = heap[p]; key[i] = key[p]; i = p; } heap[i] = k; key[i] = f; };
  const pop = () => { const top = heap[0], k = heap.pop(), f = key.pop(), m = heap.length; if (m) { let i = 0; for (;;) { let c = 2 * i + 1; if (c >= m) break; if (c + 1 < m && key[c + 1] < key[c]) c++; if (key[c] >= f) break; heap[i] = heap[c]; key[i] = key[c]; i = c; } heap[i] = k; key[i] = f; } return top; };
  const ex = e % w, ez = e / w | 0, guess = k => Math.hypot(k % w - ex, (k / w | 0) - ez);
  g[s] = 0; push(s, guess(s));
  while (heap.length) {
    const k = pop(); if (k === e) break; if (shut[k]) continue; shut[k] = 1;
    const i = k % w, j = k / w | 0;
    for (let dj = -1; dj <= 1; dj++) for (let di = -1; di <= 1; di++) {
      if (!di && !dj) continue; const u = i + di, v = j + dj; if (u < 0 || v < 0 || u >= w || v >= h) continue;
      const q = v * w + u; if (shut[q]) continue;
      let r = room[q]; if (extra.length) r = free(x0 + u * CELL, z0 + v * CELL); if (r < BODY && q !== e) continue;
      const c = g[k] + Math.hypot(di, dj) * (1 + Math.max(0, WIDE - r) * 1.4 + climb[q] * 3 + road[q] * 2);
      if (c < g[q]) { g[q] = c; prev[q] = k; push(q, c + guess(q)); }
    }
  }
  if (e !== s && prev[e] < 0) return null;
  let line = [b]; for (let k = prev[e]; k >= 0 && k !== s; k = prev[k]) line.push([x0 + k % w * CELL, z0 + (k / w | 0) * CELL]);
  line.push(a); line.reverse();
  if (from != null) line.splice(1, line.length > 6 ? 3 : 0, [a[0] + Math.sin(from) * .5, a[1] + Math.cos(from) * .5], [a[0] + Math.sin(from), a[1] + Math.cos(from)]);
  const even = (pts, step) => {
    const out = [pts[0].slice()]; let left = step;
    for (let i = 1; i < pts.length; i++) { let [x, z] = pts[i - 1]; const [X, Z] = pts[i]; let d = Math.hypot(X - x, Z - z);
      while (d >= left && d > 0) { x += (X - x) * left / d; z += (Z - z) * left / d; out.push([x, z]); d -= left; left = step; } left -= d; }
    const last = pts.at(-1); if (Math.hypot(out.at(-1)[0] - last[0], out.at(-1)[1] - last[1]) > .02) out.push(last.slice()); else out[out.length - 1] = last.slice();
    return out;
  };
  let pts = even(line, .25); const hold = from == null ? 1 : 3;
  for (let pass = 0; pass < 110; pass++) for (let o = 0; o < 2; o++) for (let i = hold + o; i < pts.length - 1; i += 2) {
    const x = (pts[i - 1][0] + 2 * pts[i][0] + pts[i + 1][0]) / 4, z = (pts[i - 1][1] + 2 * pts[i][1] + pts[i + 1][1]) / 4;
    const now = free(pts[i][0], pts[i][1]), then = free(x, z);
    if (then >= Math.min(BODY + .12, now)) { pts[i][0] = x; pts[i][1] = z; }
  }
  return even(pts, .25);
}

// A way with its timing: he gathers speed, slows for bends, and comes to rest.
function journey(pts, v0 = 0, height = null, halting = false, facing0 = null) {
  // (corners a few centimetres rounder)
  pts = pts.map(p => [...p]); for (let pass = 0; pass < 6 && !halting; pass++) { let was = pts[0]; for (let i = 1; i < pts.length - 1; i++) { const p = pts[i], q = pts[i + 1]; pts[i] = [(was[0] + 2 * p[0] + q[0]) / 4, (was[1] + 2 * p[1] + q[1]) / 4]; was = p; } }
  const n = pts.length, d = new Float32Array(n), yaw = new Float32Array(n), v = new Float32Array(n), t = new Float32Array(n);
  for (let i = 1; i < n; i++) d[i] = d[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
  for (let i = 0; i < n; i++) { const a = pts[Math.max(0, i - 2)], b = pts[Math.min(n - 1, i + 2)]; yaw[i] = Math.atan2(b[0] - a[0], b[1] - a[1]); }
  if (facing0 != null) yaw[0] = facing0;                               // (from the way he already faces)
  for (let i = 1; i < n; i++) yaw[i] = yaw[i - 1] + angle(yaw[i] - yaw[i - 1]);
  for (let pass = 0; pass < 4; pass++) { let was = yaw[0]; for (let i = 1; i < n - 1; i++) { const q = (was + 2 * yaw[i] + yaw[i + 1]) / 4; was = yaw[i]; yaw[i] = q; } }   // (his turning begins and ends gently)
  for (let i = 0; i < n; i++) { const a = Math.max(0, i - 1), b = Math.min(n - 1, i + 1); v[i] = halting ? PACE : Math.min(PACE, TURN / (Math.abs(yaw[b] - yaw[a]) / Math.max(.05, d[b] - d[a]) + 1e-6)); }
  v[0] = Math.min(v[0], v0); v[n - 1] = 0;
  for (let i = 1; i < n; i++) v[i] = Math.min(v[i], Math.sqrt(v[i - 1] ** 2 + 2 * GATHER * (d[i] - d[i - 1])));
  for (let i = n - 2; i >= 0; i--) v[i] = Math.min(v[i], Math.sqrt(v[i + 1] ** 2 + 2 * GATHER * (d[i + 1] - d[i])));
  let hard = v0 > v[0] + .02;                                        // (a turn he can't take without stopping first)
  for (let i = 1; i < n && d[i] < 1.2; i++) if (Math.abs(yaw[i] - yaw[0]) > .5) hard = true;
  if (v0 > v[0]) v[0] = v0;
  for (let i = 1; i < n; i++) t[i] = t[i - 1] + (d[i] - d[i - 1]) * 2 / Math.max(.02, v[i] + v[i - 1]);
  // the height he floats at: over whatever lies under his hem, without dipping into every crease of the ground
  const y = Float32Array.from(pts, p => height ? height(p[0], p[1]) : 0), raw = y.slice();
  if (height) for (let pass = 0; pass < 24; pass++) { let was = y[0]; for (let i = 1; i < n - 1; i++) { const q = (was + 2 * y[i] + y[i + 1]) / 4; was = y[i]; y[i] = Math.max(q, raw[i] - .03); } }
  let last = 1;
  return { pts, hard, length: d[n - 1], dur: t[n - 1], yaw0: yaw[0], yaw1: yaw[n - 1], at(s) {
    s = Math.min(t[n - 1], Math.max(0, s)); if (t[last - 1] > s) last = 1; while (last < n - 1 && t[last] < s) last++;
    const i = last, T = t[i] - t[i - 1] || 1, u = s - t[i - 1], a = (v[i] - v[i - 1]) / T, f = Math.min(1, Math.max(0, (v[i - 1] * u + a * u * u / 2) / (d[i] - d[i - 1] || 1)));
    return { x: pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * f, z: pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * f, y: y[i - 1] + (y[i] - y[i - 1]) * f, yaw: yaw[i - 1] + (yaw[i] - yaw[i - 1]) * f, v: v[i - 1] + a * u, bend: (yaw[i] - yaw[i - 1]) / T };
  } };
}
