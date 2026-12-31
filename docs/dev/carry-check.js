// Rooken bringing his logs home: does his hand hold them, does anything pass through them, and does every pile show?
// On a local copy, open keep.html?demo&outdoors=fell&at=.3&hour=12 (before there is a single log, which is what hid the piles), then:
//   const c = await import('./dev/carry-check.js'); await c.trip();
// It moves the page's own clock along the trip. walk home: every step measured, in cm from the wood (below 0 is inside it),
// 'blinks' the steps on which his load vanished as he walked. piles: is each pile with logs in it really drawn, looked at from
// outside, with the middle of the keep out of view (from there even a wrongly measured pile shows)?
// stacking, measured: his feet, his hands and the log for one round, at four heights of heap and pile (stackCheck).
const k = window.__keep, R = .07, HALF = .25;
const scene = () => { let s = k.K.root; while (s.parent) s = s.parent; return s; };
const verts = (roots, own) => { const out = []; for (const r of roots) (own ? r.children.filter(c => c.isMesh) : [r]).forEach(o => o.traverse(m => { if (m.isMesh && m.visible) out.push(m); })); return out; };
export function parts() {
  const { K } = k, a = K.arms.R;
  return { 'upper arm': verts([a.upper], true), forearm: verts([a.elbow], true), palm: verts([a.hand], true), fingers: verts([a.knuckle, a.tip], true),
           thumb: verts([a.thumb], true), helmet: verts([K.J.head], true), shoulder: verts([K.J.torso], true) };
}
// signed distance (m) from each part's nearest vertex to the wood: below 0 is inside a log
export function measure() {
  const { bundle } = k.outside.GEAR, V = k.camera.position.constructor, v = new V(), inv = bundle.matrixWorld.clone(), out = {};
  k.K.root.updateMatrixWorld(true); inv.copy(bundle.matrixWorld).invert();
  const logs = bundle.children.map(m => m.position);
  for (const [name, meshes] of Object.entries(parts())) {
    let best = 9;
    for (const m of meshes) { const p = m.geometry.attributes.position; for (let i = 0; i < p.count; i++) {
      v.fromBufferAttribute(p, i).applyMatrix4(m.matrixWorld).applyMatrix4(inv);
      for (const c of logs) { const r = Math.hypot(v.x - c.x, v.y - c.y) - R, z = Math.abs(v.z - c.z) - HALF; best = Math.min(best, r > 0 && z > 0 ? Math.hypot(r, z) : Math.max(r, z)); }
    } }
    out[name] = best;
  }
  return out;
}
let ahead = 0; const real = Date.now.bind(Date);
export function goTo(kind, u) {   // move the page's clock to this point of the trip (kind: 'fell' at the forest, 'stack' in the woodshed)
  Date.now = () => real() + ahead;
  let tr = k.outside.trip(); if (tr?.kind === 'fell' && kind === 'stack') { ahead += tr.t1 - Date.now() + 200; k.play(.05); tr = k.outside.trip(); }
  if (tr?.kind !== kind) throw new Error('not on that part of the trip: ' + tr?.kind);
  ahead += tr.t0 + u * (tr.t1 - tr.t0) - Date.now(); k.play(.1);
}
export function walk(step = 1 / 60, settle = 1) {   // home from the forest, all the way
  const all = {}, V = k.camera.position.constructor, hand = new V(), at = [], prev = k.K.root.position.clone(); let steps = 0, blinks = 0, metres = 0, still = 0;
  for (let s = 0; s < 120 && still < 1; s += step) {
    k.play(step, step); if (k.outside.stacking) break;
    const d = Math.hypot(k.K.root.position.x - prev.x, k.K.root.position.z - prev.z), on = k.outside.GEAR.bundle.visible; prev.copy(k.K.root.position); metres += d;
    if (d < 1e-5 && !on) { still += step; continue; }   // (home, or a blink: it was one if he then walks on)
    if (still && steps) blinks++;
    still = 0; steps++; if (!on) blinks++; else if (s > settle) {   // (settle: the arm is still going up)
      for (const [p, m] of Object.entries(measure())) { const a = all[p] ||= [9, -9]; a[0] = Math.min(a[0], m); a[1] = Math.max(a[1], m); }
      k.K.arms.R.hand.getWorldPosition(hand); k.outside.GEAR.bundle.worldToLocal(hand); at.push(hand.toArray());
    }
  }
  const slip = [0, 1, 2].map(i => Math.max(...at.map(p => p[i])) - Math.min(...at.map(p => p[i])));
  return { metres: +metres.toFixed(1), steps, blinks, slip: +(Math.hypot(...slip) * 100).toFixed(1), cm: Object.fromEntries(Object.entries(all).map(([p, a]) => [p, a.map(d => +(d * 100).toFixed(1)).join(' to ')])) };
}
// two rounds of stacking (a round is ten seconds), all in cm. soles: how far off the floor the lowest point of each planted foot is.
// slide: the furthest a planted foot drifts in a step. palms: gap between each palm and the log while he holds it. The rest: how near
// that part comes to any log lying in the shed, the log he holds, the chopping block and the stump (below 0 is inside). speeds: m/s.
export function stackCheck(seconds = 20, step = 1 / 60, settle = 2) {
  const { K } = k, V = k.camera.position.constructor, M4 = k.camera.matrixWorld.constructor, v = new V(), piles = [], log = k.outside.GEAR.log;
  scene().traverse(o => { if (o.isInstancedMesh && o.geometry.parameters?.height === .5 && o.instanceMatrix.count !== 24) piles.push(o); });
  const things = []; let rootY = K.root.position.y;   // every lying log near him, as [inverse matrix, radius, half length, name]
  for (const o of piles) for (let i = 0; i < o.count; i++) { const m = new M4(); o.getMatrixAt(i, m); m.premultiply(o.matrixWorld); things.push([m.invert(), .085, .25, 'logs']); }
  const at = k.outside.shedAt; for (const [x, y, z, r, h] of [[.75, .22, .25, .25, .225], [-.75, .2, .35, .22, .2]]) { const m = new M4().makeTranslation(...at([x, y, z])); things.push([m.invert(), r, h, 'block']); }
  const near = (p, [inv, r, h]) => { v.copy(p).applyMatrix4(inv); const a = Math.hypot(v.x, v.z) - r, b = Math.abs(v.y) - h; return a > 0 && b > 0 ? Math.hypot(a, b) : Math.max(a, b); };
  const A = K.arms, groups = { cape: [{ children: [K.cape] }], legs: ['thL', 'thR', 'knL', 'knR', 'anL', 'anR'].map(n => K.J[n]), body: [K.J.torso, K.J.hips, K.J.head].map(o => ({ children: o.children.filter(m => m !== K.cape) })), forearms: [A.L.elbow, A.R.elbow], hands: [A.L.hand, A.R.hand, A.L.knuckle, A.R.knuckle, A.L.tip, A.R.tip, A.L.thumb, A.R.thumb] };
  const out = { soles: [9, -9], slide: 0, palms: [9, -9], held: 9, bodyLog: 9, hand: 0, log: 0, turn: 0, head: 0, notes: {} }, was = {}, p = new V(), logInv = new M4(), cm = d => +(d * 100).toFixed(1);
  const mesh = (os, fn) => { for (const o of os) for (const m of o.children) if (m.isMesh ) { const g = m.geometry.attributes.position; for (let i = 0; i < g.count; i++) fn(p.fromBufferAttribute(g, i).applyMatrix4(m.matrixWorld), m); } };
  const lows = {};
  for (let s = -settle; s < seconds; s += step) {
    k.play(step, step); K.root.updateMatrixWorld(true); const c = k.outside.stacking; if (!c) { out.notes.idle = (out.notes.idle || 0) + 1; continue; }
    const now = {};
    for (const n of ['anL', 'anR']) now[n] = K.J[n].getWorldPosition(new V());
    for (const n of ['L', 'R']) now[n] = A[n].hand.getWorldPosition(new V());
    now.log = log.getWorldPosition(new V()); now.yaw = Math.atan2(K.root.matrixWorld.elements[8], K.root.matrixWorld.elements[0]);
    if (s > 0 && was.log) {
      for (const n of ['anL', 'anR']) { const planted = now[n].y - rootY < .072 && was[n].y - rootY < .072; let low = 9; mesh([K.J[n]], q => { low = Math.min(low, q.y - rootY); }); if (planted) { out.slide = Math.max(out.slide, now[n].distanceTo(was[n])); out.soles[0] = Math.min(out.soles[0], low); out.soles[1] = Math.max(out.soles[1], low); } else out.soles[0] = Math.min(out.soles[0], low); }
      for (const n of ['L', 'R']) { const d = now[n].distanceTo(was[n]) / step; if (d > out.hand) { out.hand = d; out.notes.hand = c.s.toFixed(2); } }
      const ld = now.log.distanceTo(was.log) / step; if (ld < 60 && ld > out.log && c.s > 1.5 && c.s < 6.4) { out.log = ld; out.notes.log = c.s.toFixed(2); }
      let dy = Math.abs(now.yaw - was.yaw); if (dy > 3) dy = 2 * Math.PI - dy; out.turn = Math.max(out.turn, dy / step);
      if (Math.round(s / step) % 6 === 0) {
        logInv.copy(log.matrixWorld).multiply(new M4().makeRotationZ(-Math.PI / 2)).invert(); const own = [logInv, .085, .25];
        if (c.s > 1.5 && c.s < 6.3) for (const n of ['L', 'R']) { let b = 9; mesh([A[n].hand], q => { b = Math.min(b, near(q, own)); }); if (b < out.palms[0]) out.notes.palmIn = c.s.toFixed(2); if (b > out.palms[1]) out.notes.palmOff = c.s.toFixed(2); out.palms[0] = Math.min(out.palms[0], b); out.palms[1] = Math.max(out.palms[1], b); }
        for (const [g, os] of Object.entries(groups)) { mesh(os, (q, m) => { const m0 = g === 'legs' || g === 'body' ? Object.keys(K.J).find(n => K.J[n] === m.parent) : ''; for (const th of things) { const d = near(q, th), key = g + ' to ' + th[3]; if (d < (lows[key]?.[0] ?? 9)) lows[key] = [d, c.s.toFixed(2) + (m0 ? ' ' + m0 : '')]; } if (g !== 'hands') { const d = near(q, own); if (d < (lows[g + ' to his log']?.[0] ?? 9)) lows[g + ' to his log'] = [d, c.s.toFixed(2) + (m0 ? ' ' + m0 : '')]; } }); }
      }
    }
    Object.assign(was, now);
  }
  return { soles: out.soles.map(cm).join(' to '), slide: cm(out.slide), palms: out.palms.map(cm).join(' to '), 'hand m/s': +out.hand.toFixed(2), 'log m/s': +out.log.toFixed(2), 'turn rad/s': +out.turn.toFixed(2), ...Object.fromEntries(Object.entries(lows).map(([n, [d, s]]) => [n, `${cm(d)} at ${s}s`])), notes: out.notes };
}
export async function trip() {
  const w = k.outside.state.outside.wood, f = w.felled.find(x => x.logs) || w.felled[0], out = {};
  Object.assign(w, { logs: f.logs, at: f.at, burn_per_hour: .01, timber: f.timber || 0 });   // as on his first tree: nothing in the shed but what he brings
  await new Promise(r => setTimeout(r, 1500)); k.play(.1); scene().traverse(o => { if (o.isInstancedMesh && !o.count) o.boundingSphere = null; });   // (as if the page had only now opened)
  k.render(); out['before'] = await piles(true);
  goTo('fell', .95); k.play(1); out['cut logs in the forest'] = await piles();
  goTo('stack', 0); out['walk home'] = walk();
  for (const u of [.1, .35, .6, .9]) { goTo('stack', u); k.play(12, 1 / 30); out[`stacking at ${u}`] = await piles(); out[`stacking at ${u}, measured`] = stackCheck(10, 1 / 30); }
  goTo('stack', .99); k.play(12, 1 / 30); out['stacked'] = await piles();
  return out;
}
export async function piles(empty) {   // (empty: look at the empty ones too, as anyone watching would)
  const found = []; scene().traverse(o => { if (o.isInstancedMesh && (o.geometry.parameters?.height === .5 || o.geometry.parameters?.height === 1.9)) found.push(o); });
  const M4 = k.camera.matrixWorld.constructor, V = k.camera.position.constructor, out = [];
  for (const o of found) {
    if (!o.count && !empty) { out.push({ room: o.instanceMatrix.count, count: 0 }); continue; }
    const m = new M4(), p = new V(); o.getMatrixAt(0, m); p.setFromMatrixPosition(m).applyMatrix4(o.matrixWorld);
    const away = p.clone().setY(0).normalize(); let drawn = 0; const was = o.onBeforeRender; o.onBeforeRender = () => drawn++;
    k.view(p.clone().addScaledVector(away, -2.5).setY(p.y + 1.2).toArray(), p.toArray()); k.render(); o.onBeforeRender = was;
    out.push({ room: o.instanceMatrix.count, count: o.count, drawn: drawn > 0 });
  }
  return out;
}
