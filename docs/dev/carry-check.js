// Rooken bringing his logs home: does his hand hold them, does anything pass through them, and does every pile show?
// On a local copy, open keep.html?demo&outdoors=fell&at=.3&hour=12 (before there is a single log, which is what hid the piles), then:
//   const c = await import('./dev/carry-check.js'); await c.trip();
// It moves the page's own clock along the trip. walk home: every step measured, in cm from the wood (below 0 is inside it),
// 'blinks' the steps on which his load vanished as he walked. piles: is each pile with logs in it really drawn, looked at from
// outside, with the middle of the keep out of view (from there even a wrongly measured pile shows)?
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
    k.play(step, step);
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
export function shedClear(seconds = 8, step = .05) {   // as he walks in and stacks: how near his legs come to the heap on the floor (cm)
  let heap; scene().traverse(o => { if (o.isInstancedMesh && o.instanceMatrix.count === 20 && o.geometry.parameters?.height === .5) heap = o; });
  const V = k.camera.position.constructor, M4 = k.camera.matrixWorld.constructor, v = new V(), logs = [];
  for (let i = 0; i < heap.count; i++) { const m = new M4(); heap.getMatrixAt(i, m); logs.push(m.premultiply(heap.matrixWorld).invert()); }
  const legs = verts(['thL', 'thR', 'knL', 'knR', 'anL', 'anR'].map(n => k.K.J[n]), true); let best = 9;
  for (let s = 0; s < seconds; s += step) {
    k.play(step, step); k.K.root.updateMatrixWorld(true);
    for (const m of legs) { const p = m.geometry.attributes.position; for (let i = 0; i < p.count; i++) for (const inv of logs) {
      v.fromBufferAttribute(p, i).applyMatrix4(m.matrixWorld).applyMatrix4(inv);
      const r = Math.hypot(v.x, v.z) - .085, y = Math.abs(v.y) - .25; best = Math.min(best, r > 0 && y > 0 ? Math.hypot(r, y) : Math.max(r, y));
    } }
  }
  return { logs: heap.count, nearest: +(best * 100).toFixed(1) };
}
export async function trip() {
  const w = k.outside.state.outside.wood, f = w.felled.find(x => x.logs) || w.felled[0], out = {};
  Object.assign(w, { logs: f.logs, at: f.at, burn_per_hour: .01, timber: f.timber || 0 });   // as on his first tree: nothing in the shed but what he brings
  await new Promise(r => setTimeout(r, 1500)); k.play(.1); scene().traverse(o => { if (o.isInstancedMesh && !o.count) o.boundingSphere = null; });   // (as if the page had only now opened)
  k.render(); out['before'] = await piles(true);
  goTo('fell', .95); k.play(1); out['cut logs in the forest'] = await piles();
  goTo('stack', 0); out['walk home'] = walk();
  goTo('stack', .3); await new Promise(r => setTimeout(r, 2500)); k.play(.1); out['stacking, a third done'] = await piles(); out['his legs from the heap (cm)'] = shedClear();
  goTo('stack', .99); out['stacked'] = await piles();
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
