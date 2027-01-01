// Rooken standing in the woodshed: do his hand, his feet and the logs meet as they should, and does he keep the order varied?
// On a local copy, open keep.html?demo&outdoors=stand&logs=8&hour=12, then:
//   const c = await import('./dev/stand-check.js'); c.logs(8); c.touch(); c.rounds(1200);
// logs(n): that many on the pile. until(act, q): run on to that gesture (q: how far down to the log). touch(): one hand on a log,
// measured all the way, in cm (below 0 is inside). rounds(s): what he did in so many seconds, and the fastest his hand, hips and head went.
const k = window.__keep, V = k.camera.position.constructor, M4 = k.camera.matrixWorld.constructor;
const S = () => k.outside.standing, shed = k.outside.shed, cm = d => +(d * 100).toFixed(1);
export function logs(n) { Object.assign(k.outside.state.outside.wood, { logs: n + .5, at: new Date().toISOString(), burn_per_hour: .01 }); k.play(.2); const o = S(); if (o) { o.q = o.vq = o.b = o.h = 0; o.done = false; o.arms = null; o.act = null; o.out = false; o.there = 1; o.back = 0; o.round = ''; o.queue = []; } }
export async function pile(n) { logs(n); await new Promise(r => setTimeout(r, 2100)); logs(n); k.play(1); return shed.shown; }   // (the page looks at the pile every two seconds of real time)
export function until(act, q = null, most = 900, seek = null) {
  for (let s = 0; s < most; s += 1 / 30) { k.play(1 / 30, 1 / 30); const c = S(); if (c?.act === act && (q === null || c.q >= q) && (!seek || seek(c))) return c; }
  throw new Error('never came to ' + act);
}
const near = (p, [inv, r, h]) => { const v = p.clone().applyMatrix4(inv), a = Math.hypot(v.x, v.z) - r, b = Math.abs(v.y) - h; return a > 0 && b > 0 ? Math.hypot(a, b) : Math.max(a, b); };
function things() {
  const out = [], turn = new M4().makeRotationY(shed.turn), lie = new M4().makeRotationX(Math.PI / 2);
  for (let i = 0; i < shed.shown; i++) out.push([new M4().makeTranslation(...shed.at([shed.xs[i], shed.ys[i], shed.back])).multiply(turn).multiply(lie).invert(), .085, .25, 'log', i]);
  for (const [x, y, z, r, h] of [[.75, .22, .25, .25, .225], [-.75, .2, .35, .22, .2]]) out.push([new M4().makeTranslation(...shed.at([x, y, z])).invert(), r, h, 'block']);
  return out;
}
const each = (os, fn) => { for (const o of os) for (const m of o.children) if (m.isMesh && m.visible) { const g = m.geometry.attributes.position; for (let i = 0; i < g.count; i++) fn(new V().fromBufferAttribute(g, i).applyMatrix4(m.matrixWorld), m); } };
// how deep a point is in an ellipse-sided tube hanging from a joint: his chest and his hips (below 0 is inside)
const inBody = p => { const { J } = k.K, a = J.torso.worldToLocal(p.clone()), b = J.hips.worldToLocal(p.clone()); let d = 9;
  if (a.y > .02 && a.y < .46) { const r = .17 + .045 * (a.y - .02) / .44; d = Math.min(d, Math.hypot(a.x, a.z / .72) - r); }
  if (b.y > -.25 && b.y < .01) { const r = .17 + .065 * (-b.y) / .26; d = Math.min(d, Math.hypot(b.x, b.z / .8) - r); } return d; };
const inLeg = p => { let d = 9; for (const [n, h, r0, r1] of [['thL', .42, .088, .07], ['thR', .42, .088, .07], ['knL', .37, .068, .055], ['knR', .37, .068, .055]]) { const a = k.K.J[n].worldToLocal(p.clone()); if (a.y < 0 && a.y > -h) d = Math.min(d, Math.hypot(a.x, a.z) - (r0 + (r1 - r0) * -a.y / h)); } return d; };
export function touch(step = 1 / 60) {
  const { K } = k, A = K.arms, c0 = until('log', .001), side = c0.hand, other = side === 'L' ? 'R' : 'L', T = things(), ground = K.root.position.y, was = {}, low = {};
  const out = { log: c0.log.map(x => +x.toFixed(2)), low: +c0.low.toFixed(2), hand: side, pat: c0.pat, palm: [9, -9], soles: [9, -9], slide: 0, sword: 9, cape: 9, speed: { hand: 0, hips: 0 }, seconds: 0 };
  const note = (key, d) => { if (d < (low[key]?.[0] ?? .03)) low[key] = [d, S().q.toFixed(2)]; };   // (and how far down he was)
  while (S()?.act === 'log') {
    k.play(step, step); const c = S(); if (c.act !== 'log') break; out.seconds += step; K.root.updateMatrixWorld(true);
    const hand = A[side].hand.getWorldPosition(new V()), hips = K.J.hips.getWorldPosition(new V()), feet = ['anL', 'anR'].map(n => K.J[n].getWorldPosition(new V()));
    if (was.hand) { out.speed.hand = Math.max(out.speed.hand, hand.distanceTo(was.hand) / step); out.speed.hips = Math.max(out.speed.hips, hips.distanceTo(was.hips) / step); feet.forEach((f, i) => { out.slide = Math.max(out.slide, f.distanceTo(was.feet[i])); }); }
    Object.assign(was, { hand, hips, feet });
    if (Math.round(out.seconds / step) % 4) continue;
    for (const n of ['anL', 'anR']) { let b = 9; each([K.J[n]], p => { b = Math.min(b, p.y - ground); }); out.soles = [Math.min(out.soles[0], b), Math.max(out.soles[1], b)]; }
    if (c.q === 1 && !(c.pat && c.held < 1.8)) { let b = 9; each([A[side].hand], p => { for (const th of T) b = Math.min(b, near(p, th)); }); out.palm = [Math.min(out.palm[0], b), Math.max(out.palm[1], b)]; }
    each([A[side].hand, A[side].knuckle, A[side].tip, A[side].thumb], p => { for (const th of T) note('his hand to a ' + th[3], near(p, th)); note('his hand to his leg', inLeg(p)); note('his hand to his body', inBody(p)); });
    each([A[side].elbow], p => { for (const th of T) note('that forearm to a ' + th[3], near(p, th)); note('that forearm to his leg', inLeg(p)); note('that forearm to his body', inBody(p)); });
    each([A[other].hand, A[other].knuckle, A[other].tip], p => { note('other hand to his leg', inLeg(p)); note('other hand to his body', inBody(p)); });
    each([A[other].elbow], p => { note('other forearm to his leg', inLeg(p)); note('other forearm to his body', inBody(p)); });
    each([K.J.thL, K.J.thR, K.J.knL, K.J.knR, K.J.anL, K.J.anR, K.J.head], p => { for (const th of T) note('legs or head to a ' + th[3], near(p, th)); });
    each([K.scabbard], p => { out.sword = Math.min(out.sword, p.y - ground); for (const th of T) note('sword to a ' + th[3], near(p, th)); });
    each([{ children: [K.cape] }], p => { out.cape = Math.min(out.cape, p.y - ground); });
  }
  const r = { ...out, palm: out.palm.map(cm).join(' to '), soles: out.soles.map(cm).join(' to '), slide: cm(out.slide), sword: cm(out.sword), cape: cm(out.cape), seconds: +out.seconds.toFixed(1), speed: { hand: +out.speed.hand.toFixed(2), hips: +out.speed.hips.toFixed(2) } };
  for (const [n, [d, q]] of Object.entries(low)) r[n] = `${cm(d)} at ${q}`;
  return r;
}
export function rounds(seconds = 1200, step = 1 / 30, during = null, every = 17) {
  const { K } = k, seen = [], logsHeld = [], top = { hips: 0, head: 0, turn: 0, hand: 0 }, was = {}; let last = '', still = 0, n = 0, wrong = 0, fast = '';
  for (let s = 0; s < seconds; s += step) {
    k.play(step, step); const c = S(); if (!c?.live) { last = ''; delete was.hips; continue; } n++; if (c.act === 'still') still++;
    if (c.act === 'yard' && !c.out || (c.act === 'pile' || c.act === 'log') && c.out) wrong++;   // (looking at the logs with his back to them)
    if (s % every < step) during?.(c);
    const key = c.act + c.n; if (key !== last) { last = key; seen.push(c.act + (c.act === 'log' ? (logsHeld.push(c.lastLog), ' ' + c.lastLog + c.hand + (c.pat ? ' pat' : '')) : '')); }
    K.root.updateMatrixWorld(true); const q = new k.camera.quaternion.constructor(), now = { hips: K.J.hips.getWorldPosition(new V()), hand: K.arms.R.hand.getWorldPosition(new V()), head: K.J.head.getWorldQuaternion(q).clone(), yaw: K.root.quaternion.clone() };
    if (was.hips) { top.hips = Math.max(top.hips, now.hips.distanceTo(was.hips) / step); top.hand = Math.max(top.hand, now.hand.distanceTo(was.hand) / step); const hv = now.head.angleTo(was.head) / step; if (hv > top.head) { top.head = hv; fast = key + ' at ' + c.at.toFixed(1); } top.turn = Math.max(top.turn, now.yaw.angleTo(was.yaw) / step); }
    Object.assign(was, now);
  }
  return { fast, standing: Math.round(still / n * 100) + '%', wrong, order: seen.join(', '), top: Object.fromEntries(Object.entries(top).map(([a, b]) => [a, +b.toFixed(2)])) };
}
// every log he could touch at this height of pile, one after another, the worst of each measure
export async function all(n, tries = 8) { await pile(n); const seen = {}; for (let i = 0; i < tries; i++) { const r = touch(1 / 30); seen[S()?.lastLog + r.hand] = r; } return seen; }
// a sheet of pictures over the page, to look at: each is [where from (in the shed's own measure), where to, label]
export function sheet(shots, cols = 3, W = innerWidth, H = innerHeight) {
  let c = document.getElementById('standSheet'); if (!c) { c = document.createElement('canvas'); c.id = 'standSheet'; c.style.cssText = 'position:fixed;inset:0;z-index:99;background:#111'; document.body.append(c); c.onclick = () => c.remove(); }
  const rows = Math.ceil(shots.length / cols); c.width = W; c.height = H; const g = c.getContext('2d'), w = W / cols, h = H / rows; g.font = '15px sans-serif';
  shots.forEach(([from, to, label, run], i) => {
    run?.(); k.view(shed.at(from), shed.at(to)); k.camera.updateMatrixWorld(); const im = k.render(), a = w / h, iw = Math.min(im.width, im.height * a), ih = iw / a, x = (i % cols) * w, y = Math.floor(i / cols) * h;
    g.drawImage(im, (im.width - iw) / 2, (im.height - ih) / 2, iw, ih, x, y, w - 2, h - 2); g.fillStyle = '#ffe6b0'; g.fillText(label, x + 8, y + 18);
  });
}
