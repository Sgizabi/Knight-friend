// The pose check for the game stone: how natural his body is while he plays, in numbers (no pictures needed).
//   open keep.html?mock, then in the console:  await import('./dev/game-poses.js'); await poseCheck('chess', { moves: 8 })
// It starts a practice game (docs/dev/games-mock.js, him first, your side played for you), steps the whole
// scene forward without drawing (works in a hidden tab), and samples his body every frame he's at the stone.
// Per pose (reach, think0/1/2 = stroking his chin / hand hovering over a move / finger tap, wait, ...) it reports, as [min, p10, p50, p90, max]:
//   bend   torso pitch from upright (deg)           neck  head pitch against the torso (deg)
//   look   angle from his visor's line to his reaching fingers (deg; on the stone only, not out of or back to his lap)
//   elbowL/R  inner angle at each elbow (deg; 180 = locked straight, < 45 = folded tight)
//   armUpL/R  upper arm above the shoulder's level (deg; > 0 = elbow higher than the shoulder)
//   chest  how far hands and elbows keep off his torso and hips, less their own thickness (m; < 0 = into him)
//   stone  how deep any limb goes into the stone, its corbels or the wall under it (m; fingertips may touch it)
//   body   how deep his torso, hips or helm go into the stone (m)
//   rise   hips up off the seat (m)
// flagged: the share of frames breaking a limit (why: which); flaggedHeld: the same, only once a pose has been held a
// second (not the way into it); stonePart/chestPart: which limb (and in a reach, /reach or /free arm @ which leg).
// reachErr: per move, how close his fingertips' hold (gamePinch) came to the farthest of its points (m).
// trace: 'upper/reach' or 'think2:foreR' (pose:part): the first frames that part breaks a limit, joints root-local.
// poseHold(kind, seconds) holds one think pose in a running practice game and measures it, held.
const LIMIT = { bend: 40, neck: 35, look: 30, elbowMin: 45, armUp: 15, chest: 0, stone: .005 };

function poseTools() {
  const k = window.__keep, G = k.G, K = k.K, V = (x = 0, y = 0, z = 0) => new k.camera.position.constructor(x, y, z);
  const W = o => o.getWorldPosition(V()), up = o => V(0, 1, 0).transformDirection(o.matrixWorld), deg = r => r * 180 / Math.PI;
  const boxes = k.gameStone;
  const inBox = (p, b) => Math.max(0, Math.min(p.x - b[0], b[1] - p.x, p.y - b[2], b[3] - p.y, p.z - b[4], b[5] - p.z));   // depth inside a box
  const segDepth = (a, b, rad) => {   // a limb (a capsule, roughly) against the stone's boxes
    let worst = 0;
    for (let i = 0; i <= 8; i++) {
      const p = a.clone().lerp(b, i / 8);
      for (const bx of boxes) worst = Math.max(worst, inBox(p, [bx[0] - rad, bx[1] + rad, bx[2] - rad, bx[3] + rad, bx[4] - rad, bx[5] + rad]));
    }
    return worst;
  };
  const bodyClear = p => {   // how far a point keeps off his torso and hips (their real shapes, roughly)
    const tl = K.J.torso.worldToLocal(p.clone());
    let c = 9;
    if (tl.y > .02 && tl.y < .44) {   // (the breastplate: a cone .17 -> .215 wide, .72 as deep, the tabard on its front; the chest's bulge)
      const rx = .17 + .045 * (tl.y - .02) / .44, rz = rx * .72 + .012;
      c = Math.min(c, (Math.hypot(tl.x / rx, tl.z / rz) - 1) * rz);
      if (Math.abs(tl.y - .3) < .15) c = Math.min(c, (Math.hypot(tl.x / .195, (tl.y - .3) / .16, (tl.z - .04) / .122) - 1) * .12);
    }
    const hl = K.J.hips.worldToLocal(p.clone());
    if (hl.y > -.25 && hl.y < .04) { const rx = .17 + .065 * (.04 - hl.y) / .29, rz = rx * .8 + .02; c = Math.min(c, (Math.hypot(hl.x / rx, hl.z / rz) - 1) * rz); }
    return c;
  };
  const L = o => { const v = K.root.worldToLocal(W(o)); return [+v.x.toFixed(3), +v.y.toFixed(3), +v.z.toFixed(3)]; };
  const measure = () => {   // his body this frame
    K.root.updateMatrixWorld(true);
    const m = {}, tu = up(K.J.torso), hu = up(K.J.head);
    m.bend = deg(tu.angleTo(V(0, 1, 0)));
    m.neck = deg(hu.angleTo(tu));
    m.rise = W(K.J.hips).y - K.root.position.y - .46;
    let chest = 9, stone = 0, part = '', cpart = '';
    const deep = (d, name) => { if (d > stone) { stone = d; part = name; } };
    const clear = (c, name) => { if (c < chest) { chest = c; cpart = name; } };
    for (const side of ['L', 'R']) {
      const A = K.arms[side], s = W(A.upper), e = W(A.elbow), h = W(A.hand), n = W(A.knuckle), tp = W(A.tip);
      m['elbow' + side] = deg(s.clone().sub(e).angleTo(h.clone().sub(e)));
      m['armUp' + side] = deg(Math.asin(Math.max(-1, Math.min(1, (e.y - s.y) / s.distanceTo(e)))));
      const who = G.reach ? (G.reach.side === side ? '/reach' : '/free') : side;
      clear(bodyClear(e) - .05, 'elbow' + who); clear(bodyClear(h) - .03, 'wrist' + who); clear(bodyClear(n) - .02, 'hand' + who); clear(bodyClear(tp) - .02, 'hand' + who);   // (less each limb's own thickness)
      deep(segDepth(s, e, .055), 'upper' + who); deep(segDepth(e, h, .045), 'fore' + who); deep(segDepth(h, tp, .005), 'hand' + who);   // (fingertips may touch the stone)
    }
    for (const side of ['L', 'R']) {
      const th = W(K.J['th' + side]), kn = W(K.J['kn' + side]), an = W(K.J['an' + side]);
      deep(segDepth(th, kn, .08), 'thigh'); deep(segDepth(kn, an, .065), 'shin');
    }
    let body = 0;   // his torso, hips and helm against the stone (a lean over the edge must stay above it)
    for (const [y, x, z] of [[0, 0, .16], [.12, 0, .17], [.25, 0, .17], [.38, 0, .14], [.25, .17, .1], [.25, -.17, .1], [.12, .15, .12], [.12, -.15, .12]])
      for (const bx of boxes) body = Math.max(body, inBox(K.J.torso.localToWorld(V(x, y, z)), bx));
    for (const bx of boxes) body = Math.max(body, inBox(K.J.head.localToWorld(V(0, .1, .12)), bx), inBox(K.J.hips.localToWorld(V(0, -.1, .19)), bx));
    m.chest = chest; m.stone = stone; m.body = body;
    if (stone > LIMIT.stone) m.stonePart = part + (G.reach ? '@leg' + G.reach.leg : '');
    if (chest < LIMIT.chest) m.chestPart = cpart + (G.reach ? '@leg' + G.reach.leg : '');
    if (G.reach) {
      const R = G.reach, kn = W(K.arms[R.side].knuckle), head = W(K.J.head), fwd = V(0, 0, 1).transformDirection(K.J.head.matrixWorld);
      if (R.leg !== undefined && R.leg > 0 && R.leg < R.legs.length - 2) m.look = deg(fwd.angleTo(kn.clone().sub(head)));
    }
    return { m, part, cpart };
  };
  const bad = x => x.bend > LIMIT.bend || x.neck > LIMIT.neck || (x.look ?? 0) > LIMIT.look || x.elbowL < LIMIT.elbowMin || x.elbowR < LIMIT.elbowMin
                   || x.armUpL > LIMIT.armUp || x.armUpR > LIMIT.armUp || x.chest < LIMIT.chest || x.stone > LIMIT.stone || x.body > LIMIT.stone;
  return { k, G, K, W, L, measure, bad };
}

window.poseCheck = async (game = 'chess', { moves = 10, first = 'rooken', maxSeconds = 600, trace = '' } = {}) => {
  const { k, G, K, W, L, measure, bad } = poseTools();
  if (!window.mock) await import(`./games-mock.js?v=${Date.now()}`);
  window.mock(game, first, true);
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const samples = {}, reachErr = [], traced = [], add = (anim, m) => (samples[anim] ??= []).push(m);
  const [tAnim, tPart] = trace.includes(':') ? trace.split(':') : ['', trace];
  let lastAnim = '', animAt = 0, seatedAt = null, lastReach = null, best = null, done = 0, t0 = performance.now();
  for (let step = 0; ; step++) {
    k.play(1 / 30);
    if (step % 6 === 0) await sleep(4);   // (lets the practice stone's replies through)
    if (G.reach && G.reach !== lastReach) {
      if (lastReach && best) reachErr.push(+Math.max(...best).toFixed(3));
      lastReach = G.reach; best = G.reach.steps.map(() => 9); done++;
    }
    if (!G.reach && lastReach && best) { reachErr.push(+Math.max(...best).toFixed(3)); best = null; }
    if ((done > moves && !G.reach) || G.table?.status === 'over' || performance.now() - t0 > maxSeconds * 1000) break;
    if (!G.goal || !G.anim || !G.seatedSent) { seatedAt = null; continue; }
    seatedAt ??= step; if (step - seatedAt < 45) continue;   // (settling onto the bucket)
    const anim = G.anim === 'think' ? 'think' + (G.thinkKind ?? '') : G.anim;
    if (anim !== lastAnim) { lastAnim = anim; animAt = step; }
    const { m, part, cpart } = measure();
    m.held = step - animAt;   // (frames since this pose began: < 30 is the way into it)
    if (G.reach) {   // how near his pinch comes to each point of the move (the point his reach aims)
      const R = G.reach, b = G.board3d.group.worldToLocal(k.gamePinch(R.side));
      R.steps.forEach((st, j) => { best[j] = Math.min(best[j], Math.hypot(b.x - st.at[0], b.z - st.at[1])); });
    }
    if (trace && traced.length < 12 && (!tAnim || tAnim === anim) && step % 9 === 0 && (anim === 'reach' || m.held > 40)
        && [part, cpart].some(x => x.startsWith(tPart)) && (m.stone > LIMIT.stone || m.chest < LIMIT.chest)) {
      const sd = G.reach?.side || 'R', o = sd === 'R' ? 'L' : 'R';
      traced.push({ anim, part, cpart, leg: G.reach?.leg, side: sd, sh: L(K.arms[sd].upper), el: L(K.arms[sd].elbow), wr: L(K.arms[sd].hand), kn: L(K.arms[sd].knuckle),
                    tip: L(K.arms[sd].tip), other: [L(K.arms[o].elbow), L(K.arms[o].hand), L(K.arms[o].tip)], bend: +m.bend.toFixed(0), stone: +m.stone.toFixed(3), chest: +m.chest.toFixed(3) });
    }
    add(anim, m);
  }
  clearInterval(window.mockAuto);
  const stat = a => { a = a.filter(x => x !== undefined).sort((x, y) => x - y); if (!a.length) return null;
    const q = f => +a[Math.min(a.length - 1, Math.floor(f * a.length))].toFixed(a[0] > 2 || a.at(-1) > 2 ? 0 : 3); return [q(0), q(.1), q(.5), q(.9), q(.9999)]; };
  const out = { game, moves: done, traced, reachErr: { all: reachErr.slice(), max: Math.max(...reachErr), median: reachErr.sort((a, b) => a - b)[reachErr.length >> 1] } };
  for (const [anim, list] of Object.entries(samples)) {
    const keys = Object.keys(list[0]).concat('look').filter((x, i, a) => a.indexOf(x) === i && !/Part$/.test(x) && x !== 'held');
    const r = { frames: list.length };
    for (const key of keys) { const s = stat(list.map(x => x[key])); if (s) r[key] = s; }
    const f = list.filter(bad);
    r.flagged = +(f.length / list.length).toFixed(2);
    const settled = list.filter(x => x.held > 30), fs = f.filter(x => x.held > 30);   // (held poses only, not the way into them)
    if (anim !== 'reach' && settled.length) r.flaggedHeld = +(fs.length / settled.length).toFixed(2);
    for (const key of ['stonePart', 'chestPart']) { const c = {}; for (const x of list) if (x[key]) c[x[key]] = (c[x[key]] || 0) + 1; if (Object.keys(c).length) r[key] = c; }
    const why = {}; for (const x of f) for (const [n, b] of [['bend', x.bend > LIMIT.bend], ['neck', x.neck > LIMIT.neck], ['look', (x.look ?? 0) > LIMIT.look],
      ['elbow', x.elbowL < LIMIT.elbowMin || x.elbowR < LIMIT.elbowMin], ['armUp', x.armUpL > LIMIT.armUp || x.armUpR > LIMIT.armUp], ['chest', x.chest < LIMIT.chest],
      ['stone', x.stone > LIMIT.stone], ['body', x.body > LIMIT.stone]]) if (b) why[n] = (why[n] || 0) + 1;
    r.why = why;
    out[anim] = r;
  }
  return out;
};

// poseHold(kind, seconds): while he's thinking over a move (a practice game running: mock(game, 'rooken')), keep him
// in one think pose (0 stroking his chin, 1 arms folded, 2 finger tap) for a while, then measure it as poseCheck does,
// with his arms' points root-local.
window.poseHold = async (kind = 0, seconds = 3) => {
  const { k, G, K, L, measure, bad } = poseTools();
  for (let i = 0; i < 4000 && G.anim !== 'think'; i++) { k.play(1 / 30); if (i % 6 === 0) await new Promise(r => setTimeout(r, 4)); }
  if (G.anim !== 'think') return 'not thinking';
  for (let i = 0; i < seconds * 30; i++) {
    if (G.think) G.think.until += 1 / 30;
    G.thinkFrom += 1 / 30;
    if (G.thinkKind !== undefined && G.thinkKind !== kind) G.thinkFrom -= 2.7 * ((kind - G.thinkKind + 3) % 3);
    k.play(1 / 30);
  }
  const { m, part, cpart } = measure(), out = { kind: G.thinkKind, ok: !bad(m), part, cpart };
  for (const [key, v] of Object.entries(m)) out[key] = typeof v === 'number' ? +v.toFixed(3) : v;
  for (const s of ['L', 'R']) out[s] = { sh: L(K.arms[s].upper), el: L(K.arms[s].elbow), wr: L(K.arms[s].hand), kn: L(K.arms[s].knuckle), tip: L(K.arms[s].tip) };
  return out;
};

// poseSweep(games, moves, seconds): poseCheck over several games in a row, in the background (window.__sweep.done fills
// in, .running goes false at the end), each summed up short. A game right after another can stall on the practice
// stone: reload the page between batches if one comes back with no reach.
window.poseSweep = (games, moves = 7, seconds = 70) => {
  window.__sweep = { running: true, done: {} };
  (async () => {
    for (const g of games) {
      try {
        const r = await poseCheck(g, { moves, maxSeconds: seconds });
        const o = { err: [r.reachErr.median, r.reachErr.max] };
        for (const k of Object.keys(r)) if (r[k]?.frames) o[k] = { n: r[k].frames, fl: r[k].flagged, held: r[k].flaggedHeld, why: r[k].why, bend: r[k].bend?.[4],
          neck: r[k].neck?.[4], look: r[k].look?.slice(2), stone: r[k].stone.slice(3), body: r[k].body[4], chest: r[k].chest[0] };
        window.__sweep.done[g] = o;
      } catch (e) { window.__sweep.done[g] = String(e); }
      window.__keep.gameUpdate({ table: null, me: 'free' });
    }
    window.__sweep.running = false;
  })();
  return 'started';
};
