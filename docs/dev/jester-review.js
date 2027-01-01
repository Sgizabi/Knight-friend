// Jester review (for testing; nothing on the keep page loads this). The tools behind the quality bar in
// docs/dev/jester-book.md (section 10): numbers for every frame of an act, picture sheets of its key beats, and
// film strips with motion trails. Everything runs on the beings' own clock (__keep.advance), so it works with the
// Browser pane hidden, and the same act can be replayed exactly.
//
// On keep.html?demo&creature=jester&kind=friendly (or cheeky):
//   const R = await import('./dev/jester-review.js?v=' + Date.now());
//   R.check('peek')                       -> text: clipping, ground, feet, hand aims, pops, stepping (worst first)
//   R.checkAll()                          -> every act, a line or two each
//   R.props('juggle')                     -> the things it throws, against its body (the hands holding them left out)
//   R.sheet('peek', [.3, 1.0, 2.0])       -> a picture over the page: at each time front, three-quarter, both hands, head
//   R.strip('cartwheel', 0, 3.6, 10)      -> a picture: frames across the act, and a last frame with motion trails
//   R.hide()                              -> take the picture away
//   R.check('walk'), R.strip('walk', 0, 3, 10) -> its walk (5 m along +x), like an act
//   R.idle('chin'); R.now()               -> a held pose: wait for that idle, then what clips in this one frame
//   views: front, 3/4, side (its left), right, wide (its right, further off), back, far, L hand, R hand, head, feet, bust (chest up, close), bust front, bust side, bust back
//   (the check also flags SALUTE-LIKE ARM: nearly straight, raised forward above level, palm down)
// Options (last argument): { mood: 'cheeky', hour: 13, max: 40, views: [...], yaw: 0 }

import * as THREE from '../vendor/three-0.160.0/three.module.js';
const K = () => window.__keep, PV = () => window.__preview;
const jest = () => PV().root.userData.jest;
const v = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const FPS = 60, DT = 1 / FPS;
const side = sx => (sx > 0 ? 'L' : 'R');   // (its own left is +x: it faces +z)
const f2 = (x, d = 2) => (+x).toFixed(d), mm = x => Math.round(x * 1000) + ' mm';

export const ACTS = ['spin', 'flip', 'juggle', 'bow', 'jingle', 'flower', 'maskoff', 'marionette', 'cartwheel', 'backflip', 'handstand', 'sneak', 'creep', 'copy',
  'wallsit', 'lounge', 'lean', 'tilt', 'peek', 'whome', 'shrug', 'comeback', 'sulk', 'knock', 'spotlight', 'aside', 'cheese', 'hide', 'fog', 'duck', 'bored', 'takeover', 'vlog', 'shy', 'poke'];

// ---- the stage: the jester at home, quiet (it chooses nothing by itself), the camera a few metres in front of it
const STAGE = { at: [-8.6, 6.5], cam: null };
function stage(o = {}) {
  const j = jest(), st = j.st; j.quiet(true);
  st.act = null; st.target = null; st.trig = null; st.say = null; st.gone = 0; st.popTo = null;
  [st.x, st.z] = o.at || STAGE.at; st.yaw = o.yaw || 0; st.home = [st.x, st.z];
  if (o.mood === 'cheeky') st.cheeky = true; else if (o.mood === 'friendly') st.cheeky = false;
  K().setHour(o.hour ?? 13);
  const y = st.yaw, d = o.camDist || 4.2;
  STAGE.cam = [[st.x + Math.sin(y) * d, 1.55, st.z + Math.cos(y) * d], [st.x, 1.0, st.z]];
  restoreCam();
  K().advance(2.5, DT);   // settle into standing
  if (o.idle) { for (let k = 0; k < 60 * 120 && st.idleKind !== o.idle; k++) frame(); K().advance(1.2, DT); }   // (o.idle: start from that idle pose, settled)
}
const restoreCam = () => K().view(...STAGE.cam);
const frame = () => { K().advance(DT, DT); };
// ('walk' is not an act: it walks 5 m along +x from the stage, so the walk can be checked like one)
const WALK = { dur: 7, walk: true };
function begin(name) { const st = jest().st; if (name === 'walk') { st.target = [st.x + 5, st.z, 1.15]; frame(); return WALK; } st.trig = name; frame(); return st.act?.name === name ? st.act : null; }
const running = (a) => a === WALK ? !!jest().st.target : jest().st.act === a;

// ---- the body's volumes and points, in the world, this frame
const _m = new Map();
function inv(o) { let m = _m.get(o); if (!m) { m = o.matrixWorld.clone(); _m.set(o, m); } m.copy(o.matrixWorld).invert(); return m; }
function shown(o) { for (let x = o; x; x = x.parent) if (!x.visible) return false; return true; }
function rAt(prof, y) {   // a lathe's radius at height y (its profile in any order), or -1 beyond its ends
  const P = prof.slice().sort((a, b) => a[1] - b[1]);
  if (y < P[0][1] || y > P[P.length - 1][1]) return -1;
  for (let i = 1; i < P.length; i++) if (y <= P[i][1]) { const [r0, y0] = P[i - 1], [r1, y1] = P[i]; return r0 + (r1 - r0) * (y - y0) / ((y1 - y0) || 1); }
  return -1;
}
// how far a world point is inside a volume (> 0 inside), in the volume's own units
function depth(vl, w, q) {
  q.copy(w).applyMatrix4(inv(vl.o));
  if (vl.kind === 'ell') { const [cx, cy, cz] = vl.c, [rx, ry, rz] = vl.r, x = q.x - cx, y = q.y - cy, z = q.z - cz;
    if (vl.front && z < 0) return -1;
    const s = Math.hypot(x / rx, y / ry, z / rz); return s < 1 ? (1 - s) * Math.min(rx, ry, rz) : -1; }
  let x = q.x - vl.pos[0], y = q.y - vl.pos[1], z = q.z - vl.pos[2]; if (vl.flip) { y = -y; z = -z; } z /= vl.sz || 1;
  const r = rAt(vl.prof, y); if (r < 0) return -1; const d = r - Math.hypot(x, z); return d > 0 ? d : -1;
}

// ---- one act, every frame: the numbers
export function check(name, o = {}) {
  stage(o); const j = jest(), J = j.J, st = j.st, SC = J.SC, landY = PV().landY;
  const a = name === 'stand' ? { dur: o.max ?? 45 } : begin(name); if (!a) return `${name}: did not start (its conditions were not met here)`;
  const live = () => name === 'stand' || running(a);
  const doing = () => name === 'stand' ? (st.act ? st.act.name : st.target ? 'walk' : st.idleKind) : '';
  const max = Math.min(o.max ?? 45, (a.dur || 10) + 1), clip = new Map(), ground = new Map(), feet = { 1: { plant: null, slides: [] }, '-1': { plant: null, slides: [] } };
  const air = [], aims = { 1: { hold: 0, prev: null, worst: null }, '-1': { hold: 0, prev: null, worst: null } }, track = { 'L wrist': J.arms[0].hand, 'R wrist': J.arms[1].hand, head: J.head, hips: J.hips, 'L foot': J.legs[0].an, 'R foot': J.legs[1].an };
  const paths = Object.fromEntries(Object.keys(track).map(k => [k, []])), joints = Object.keys(J.R.J), prevJ = {}, jumps = [];
  const body = { hips: [], chest: [], 'L hand': [], 'R hand': [] }, bw = v();   // (for the stepping check: as you see them, in the world)
  const w = v(), q = v(), tw = v();
  let t = 0, n = 0, prevYaw = st.yaw, yawSnaps = []; const salute = [], ballPrev = [], ballJumps = [];
  while (live() && t < max) {
    // clipping: every limb point against every volume outside its own group
    const vols = J.vol.filter(x => shown(x.o));
    for (const p of J.pts) { if (!shown(p.o)) continue; p.o.localToWorld(w.set(...p.p));
      for (const vl of vols) { if (vl.grp === p.grp || (p.notTorso && vl.grp === 'torso')) continue;
        const d = depth(vl, w, q) * SC; if (d <= .005) continue;
        const k = `${p.n}${p.grp.startsWith('arm') ? ` (${side(+p.grp.slice(3))} arm)` : ` (${side(+p.grp.slice(3))} leg)`} into ${vl.n}${vl.grp.match(/-?1$/) ? ' ' + side(+vl.grp.match(/-?1$/)[0]) : ''}`;
        const c = clip.get(k) || { d: 0, at: 0, n: 0, from: t, to: t, soft: vl.soft, dur: new Set() }; c.n++; c.to = t; c.dur.add(doing()); if (d > c.d) { c.d = d; c.at = t; } clip.set(k, c); }
      const g = w.y - landY(w.x, w.z); if (g < -.01) { const k = p.n + ' ' + p.grp; const c = ground.get(k) || { d: 0, at: 0, n: 0 }; c.n++; if (-g > c.d) { c.d = -g; c.at = t; } ground.set(k, c); } }
    // feet: planted (within 12 mm of the ground) must not slide; both off the ground is noted
    let off = 0;
    for (const L of J.legs) { const fp = J.pts.filter(p => p.foot === L.sx).map(p => { p.o.localToWorld(w.set(...p.p)); return { n: p.n, x: w.x, z: w.z, gap: w.y - landY(w.x, w.z) }; });
      const lo = fp.reduce((m, p) => p.gap < m.gap ? p : m), F = feet[L.sx];
      if (lo.gap < .012) { if (!F.plant || F.plant.n !== lo.n) F.plant = { n: lo.n, x: lo.x, z: lo.z, t, max: 0 }; else { const s = Math.hypot(lo.x - F.plant.x, lo.z - F.plant.z); if (s > F.plant.max) { F.plant.max = s; F.plant.at = t; } } }
      else { if (F.plant && F.plant.max > .01) F.slides.push({ ...F.plant, end: t }); F.plant = null; off++; } }
    if (off === 2) air.push(t);
    // hands: when the aim has held still a quarter second, how far the wrist is from it
    for (const A_ of J.arms) { const Ls = J.limbs?.S[A_.sx], H_ = aims[A_.sx];   // (the placed part of the hand against where it was sent)
      if (!Ls?.spec || Ls.spec.mix) { H_.prev = null; H_.hold = 0; continue; }   // (a hand blended onto the ground by its palm: contacts() measures those)
      J.g.localToWorld(tw.copy(Ls.goal)); if (H_.prev && H_.prev.distanceTo(tw) < .002) H_.hold += DT; else H_.hold = 0; H_.prev = (H_.prev || v()).copy(tw);
      if (H_.hold > .25) { const e = A_.hand.localToWorld(w.copy(Ls.off)).distanceTo(tw); if (!H_.worst || e > H_.worst.e) H_.worst = { e, at: t }; } }
    // an arm that could read as that salute (the book: no rude hands): nearly straight, raised forward above level, palm down
    for (const A_ of J.arms) { const sh = A_.sh.getWorldPosition(v()), el = A_.el.getWorldPosition(v()), wr = A_.hand.getWorldPosition(v()), gq = J.g.getWorldQuaternion(new THREE.Quaternion()).invert();
      const bend = el.clone().sub(sh).angleTo(wr.clone().sub(el)), dir = wr.clone().sub(sh).normalize().applyQuaternion(gq);
      const palm = v(-A_.sx, 0, 0).applyQuaternion(A_.gl.h.getWorldQuaternion(new THREE.Quaternion()));
      if (bend < .4 && dir.y > .1 && dir.z > .6 && palm.y < -.5) salute.push([A_.sx, t]); }
    // paths (for pops), joints (for flips), its turning
    for (const k in track) paths[k].push(st.gone > 0 || !J.g.visible ? null : track[k].getWorldPosition(v()));   // (gone in a puff of confetti: its pops are meant)
    { const gone = st.gone > 0 || !J.g.visible, loc = (o, p) => gone ? null : o.localToWorld(bw.set(...p)).clone();
      body.hips.push(loc(J.hips, [0, 0, 0])); body.chest.push(loc(J.chest, [0, .4, 0])); body['L hand'].push(loc(J.arms[0].hand, [0, -.06, 0])); body['R hand'].push(loc(J.arms[1].hand, [0, -.06, 0])); }
    for (const nm of joints) { const q = J.R.J[nm].obj.quaternion; if (prevJ[nm]) { const d = prevJ[nm].angleTo(q); if (d > .35) jumps.push(`${nm} ${f2(d)} rad at ${f2(t)} s`); } (prevJ[nm] ??= q.clone()).copy(q); }   // (a real turn of the joint in one frame, not its angles' bookkeeping)
    // things it throws: a ball moving faster than any throw could send it has jumped (a planning slip, not a move)
    if (J.toss) J.toss.S.objs.forEach((x, i) => { if (!shown(x.mesh)) { ballPrev[i] = null; return; } const p = x.mesh.getWorldPosition(v()); if (ballPrev[i]) { const s = p.distanceTo(ballPrev[i]) * FPS; if (s > 7) ballJumps.push(`ball ${i + 1} ${f2(s, 1)} m/s at ${f2(t)} s`); } ballPrev[i] = p; });
    let dy = st.yaw - prevYaw; dy = Math.atan2(Math.sin(dy), Math.cos(dy)); if (Math.abs(dy) > .15) yawSnaps.push(`${f2(dy)} rad at ${f2(t)} s`); prevYaw = st.yaw;
    frame(); t += DT; n++;
  }
  for (const sx of [1, -1]) { const F = feet[sx]; if (F.plant && F.plant.max > .01) F.slides.push({ ...F.plant, end: t }); }
  // pops: one frame's move far bigger than the frames either side of it (something put there, not moved there)
  const pops = [], hard = [];
  for (const k in paths) { const P = paths[k];
    for (let i = 2; i < P.length - 1; i++) { if (!P[i - 2] || !P[i - 1] || !P[i] || !P[i + 1]) continue; const d0 = P[i - 1].distanceTo(P[i - 2]), d1 = P[i].distanceTo(P[i - 1]), d2 = P[i + 1].distanceTo(P[i]);
      if (d1 > .03 && d1 > 3 * Math.max(d0, d2, .002)) pops.push(`${k} jumps ${mm(d1)} at ${f2(i * DT)} s`); }
    let best = { a: 0, i: 0 }; for (let i = 1; i < P.length - 1; i++) { if (!P[i - 1] || !P[i] || !P[i + 1]) continue; const acc = tw.copy(P[i + 1]).sub(P[i]).sub(P[i]).add(P[i - 1]).length() * FPS * FPS; if (acc > best.a) best = { a: acc, i }; }
    hard.push(`${k} ${Math.round(best.a)} m/s² at ${f2(best.i * DT)} s`); }
  // the report
  const L = [`${name} (${st.cheeky ? 'cheeky' : 'friendly'}): ${f2(t, 1)} s, ${n} frames${t >= max && name !== 'stand' && running(a) ? ' (stopped at the limit; still running)' : ''}`];
  const C = [...clip.entries()].sort((x, y) => y[1].d - x[1].d);
  L.push(C.length ? `CLIPPING (past 5 mm), ${C.length}:` : 'CLIPPING: none');
  for (const [k, c] of C.slice(0, o.top ?? 14)) L.push(`  ${mm(c.d).padStart(6)}  ${k}${c.soft ? ' (soft)' : ''}  deepest at ${f2(c.at)} s, ${f2(c.from)}-${f2(c.to)} s, ${c.n} hits${c.dur.size && [...c.dur][0] ? ' (' + [...c.dur].join(', ') + ')' : ''}`);
  if (C.length > (o.top ?? 14)) L.push(`  ... and ${C.length - (o.top ?? 14)} more`);
  const Gr = [...ground.entries()].sort((x, y) => y[1].d - x[1].d);
  L.push(Gr.length ? 'UNDER THE GROUND (past 10 mm): ' + Gr.slice(0, 6).map(([k, c]) => `${k} ${mm(c.d)} at ${f2(c.at)} s`).join('; ') : 'UNDER THE GROUND: none');
  const S = [1, -1].flatMap(sx => feet[sx].slides.map(s => `${side(sx)} ${s.n} slides ${mm(s.max)} (planted ${f2(s.t)}-${f2(s.end)} s)`));
  L.push(S.length ? `PLANTED FEET SLIDING (past 10 mm), ${S.length}: ` + S.slice(0, 8).join('; ') + (S.length > 8 ? '; ...' : '') : 'PLANTED FEET SLIDING: none');
  if (air.length) { const runs = []; let r0 = air[0], r1 = air[0]; for (const x of air.slice(1)) { if (x - r1 > DT * 1.5) { runs.push([r0, r1]); r0 = x; } r1 = x; } runs.push([r0, r1]);
    L.push('BOTH FEET OFF THE GROUND: ' + runs.slice(0, 6).map(([x, y]) => `${f2(x)}-${f2(y)} s`).join(', ') + (runs.length > 6 ? ', ...' : '')); }
  const Ai = [1, -1].map(sx => aims[sx].worst && aims[sx].worst.e > .015 ? `${side(sx)} wrist ${mm(aims[sx].worst.e)} off its aim at ${f2(aims[sx].worst.at)} s` : null).filter(Boolean);
  L.push(Ai.length ? 'HELD AIMS MISSED (past 15 mm): ' + Ai.join('; ') : 'HELD AIMS: on target');
  if (a.jg && J.toss) L.push(ballJumps.length ? `BALL JUMPS (faster than 7 m/s), ${ballJumps.length}: ` + ballJumps.slice(0, 6).join('; ') : 'BALLS: no jumps');
  if (a.jg && J.toss) { const E = J.toss.S.err; L.push(`TOSS PATHS (holding point vs its planned path, worst): L ${mm(E[1].e * SC)} at ${f2(E[1].at)} s, R ${mm(E[-1].e * SC)} at ${f2(E[-1].at)} s (act time after the lead-in)`); }   // (an act on the toss-and-catch system)
  for (const sx of [1, -1]) { const T_ = salute.filter(x => x[0] === sx).map(x => x[1]); if (!T_.length) continue; const runs = []; let r0 = T_[0], r1 = T_[0];
    for (const x of T_.slice(1)) { if (x - r1 > DT * 1.5) { runs.push([r0, r1]); r0 = x; } r1 = x; } runs.push([r0, r1]);
    L.push(`SALUTE-LIKE ARM (straight, raised forward, palm down), ${side(sx)}: ` + runs.slice(0, 6).map(([x, y]) => `${f2(x)}-${f2(y)} s`).join(', ')); }
  L.push(pops.length ? `POPS, ${pops.length}: ` + pops.slice(0, 8).join('; ') : 'POPS: none');
  if (jumps.length) L.push(`JOINT FLIPS, ${jumps.length}: ` + jumps.slice(0, 6).join('; '));
  { const S_ = stepping(body, a.holds || j.ACTS?.[name]?.holds || []); L.push(S_.length ? `STEPPING (slows to near 0 mid-move, then on again the same way), ${S_.length}: ` + S_.slice(0, 6).join('; ') : 'STEPPING: none'); }
  if (yawSnaps.length) L.push(`TURN SNAPS, ${yawSnaps.length}: ` + yawSnaps.slice(0, 4).join('; '));
  L.push('hardest moves: ' + hard.join(', '));
  restoreCam(); return L.join('\n');
}

// ---- stepping: a move that slows almost to a stop partway and then carries on the same way, with no beat planned there
// (a pose reached in two goes instead of one). Speeds of the hips, the top of the chest and both hands, as seen in the
// world, smoothed over 1/12 s. A stall is flagged when the speed between two peaks falls under a quarter of the smaller peak,
// the move after it goes on within .5 s, and its direction is within 60 degrees of the move before (a hand that turns
// back, as in juggling or a shimmy, is not stepping). Planned holds are declared on the act: holds: [[from, to], ...] (s).
const STEP_MIN = { hips: .25, chest: .3, 'L hand': .4, 'R hand': .4 };   // (peaks slower than this, m/s, are settling, not moves)
function stepping(body, holds) {
  const out = [], W = 5, inHold = t => holds.some(([x, y]) => t >= x && t <= y);
  for (const k in body) { const P = body[k], n = P.length, vel = [];
    for (let i = 0; i < n - 1; i++) vel.push(P[i] && P[i + 1] ? P[i + 1].clone().sub(P[i]).multiplyScalar(FPS) : null);
    const sp = vel.map((_, i) => { let s = 0, c = 0; for (let j = Math.max(0, i - (W >> 1)); j <= Math.min(vel.length - 1, i + (W >> 1)); j++) if (vel[j]) { s += vel[j].length(); c++; } return c ? s / c : 0; });
    const dirAt = i => { const d = v(); for (let j = Math.max(0, i - 3); j <= Math.min(vel.length - 1, i + 3); j++) if (vel[j]) d.add(vel[j]); return d; };
    const peaks = []; for (let i = 1; i < sp.length - 1; i++) { if (sp[i] < STEP_MIN[k]) continue; let top = true; for (let j = Math.max(0, i - 6); j <= Math.min(sp.length - 1, i + 6); j++) if (sp[j] > sp[i]) { top = false; break; } if (top && (!peaks.length || i - peaks[peaks.length - 1] > 6)) peaks.push(i); }
    for (let p = 0; p < peaks.length - 1; p++) { const i0 = peaks[p], i1 = peaks[p + 1]; if ((i1 - i0) * DT > 1.2) continue;
      let m = i0; for (let i = i0; i <= i1; i++) if (sp[i] < sp[m]) m = i;
      const lo = Math.min(sp[i0], sp[i1]); if (sp[m] > .25 * lo || (i1 - m) * DT > .5 || inHold(m * DT)) continue;
      const d0 = dirAt(i0), d1 = dirAt(i1); if (d0.angleTo(d1) > Math.PI / 3) continue;
      out.push(`${k} ${f2(sp[i0])} m/s at ${f2(i0 * DT)} s, down to ${f2(sp[m])} at ${f2(m * DT)} s, ${f2(sp[i1])} again at ${f2(i1 * DT)} s`); } }
  return out;
}

export function checkAll(o = {}) {
  const out = [];
  for (const n of o.acts || ACTS) { const r = check(n, o).split('\n'); out.push(r.filter(l => !/^(UNDER THE GROUND: none|PLANTED FEET SLIDING: none|HELD AIMS: on target|POPS: none|CLIPPING: none|STEPPING: none|hardest)/.test(l) && !/^  /.test(l)).join(' | ')); }
  return out.join('\n');
}

// ---- pictures
function overlay(cv) {
  let img = document.getElementById('snapimg');
  if (!img) { img = document.createElement('img'); img.id = 'snapimg'; img.style.cssText = 'position:fixed;inset:0;width:100vw;height:100vh;object-fit:contain;z-index:99999;background:#000'; document.body.appendChild(img); }
  img.src = cv.toDataURL('image/jpeg', .9); img.style.display = ''; return 'shown';
}
export const hide = () => { const img = document.getElementById('snapimg'); if (img) img.style.display = 'none'; return 'hidden'; };
// a camera for each view, from where the jester is and faces now
function viewOf(kind, J) {
  const st = jest().st, y = st.yaw, P = J.g.position, w = v();
  const at = (o, dx = 0, dy = 0, dz = 0) => o.getWorldPosition(w).add(v(dx, dy, dz)).toArray();
  const ring = (yaw, d, h, tgt) => [[tgt[0] + Math.sin(yaw) * d, tgt[1] + h, tgt[2] + Math.cos(yaw) * d], tgt];
  const body = () => { J.g.updateMatrixWorld(true); const c = J.chest.getWorldPosition(v()); return [c.x, Math.max(P.y + .75, c.y - .3), c.z]; };
  if (kind === 'front') return ring(y, 3.4, .2, body());
  if (kind === '3/4') return ring(y + .8, 3.4, .3, body());
  if (kind === 'side') return ring(y + Math.PI / 2, 3.4, .2, body());
  if (kind === 'right') return ring(y - Math.PI / 2, 3.4, .2, body());   // (its right side: for acts done side-on, when its left is toward a wall)
  if (kind === 'wide') return ring(y - Math.PI / 2, 5.2, .5, body());
  if (kind === 'back') return ring(y + Math.PI, 3.4, .3, body());
  if (kind === 'far') return ring(y + .3, 11, 1.2, body());
  if (kind === 'L hand' || kind === 'R hand') { const A_ = J.arms[kind[0] === 'L' ? 0 : 1], c = at(A_.gl.h, 0, -.05 * J.SC, 0); return ring(y + (kind[0] === 'L' ? .5 : -.5), .62, .12, c); }
  if (kind === 'bust' || kind === 'bust front' || kind === 'bust side' || kind === 'bust back') { J.chest.updateMatrixWorld(true); const c = J.chest.localToWorld(v(0, .4, 0)).toArray();   // (chest up, close: for hands at the body)
    return ring(y + (kind === 'bust' ? .7 : kind === 'bust side' ? Math.PI / 2 : kind === 'bust back' ? Math.PI : 0), 1.25, .08, c); }
  if (kind === 'head') return ring(y + .35, .85, .05, at(J.head, 0, .1 * J.SC, 0));
  if (kind === 'feet') { const c = J.legs[0].an.getWorldPosition(v()).add(J.legs[1].an.getWorldPosition(v())).multiplyScalar(.5); return ring(y + .6, 1.3, .25, c.toArray()); }
  return ring(y, 3, .3, body());
}
function shoot(kind, J, crop = 1) { const [p, at] = viewOf(kind, J); K().view(p, at); const c = K().render(); return { c, crop }; }
function tile(ctx, src, x, y, w, h, label, crop) {
  const sw = src.width * crop, sh = Math.min(src.height, sw * h / w), sx = (src.width - sw) / 2, sy = (src.height - sh) / 2;
  ctx.drawImage(src, sx, sy, sw, sh, x, y, w, h);
  ctx.font = 'bold 15px sans-serif'; ctx.fillStyle = '#000a'; ctx.fillRect(x, y, ctx.measureText(label).width + 12, 22); ctx.fillStyle = '#fff'; ctx.fillText(label, x + 6, y + 16);
}
// key beats of an act: at each time (seconds into the act) a row of views
export function sheet(name, times, o = {}) {
  stage(o); const J = jest().J; const a = begin(name); if (!a) return `${name}: did not start`;
  const views = o.views || ['front', '3/4', 'L hand', 'R hand', 'head'], TW = o.tw || 360, TH = Math.round(TW * .75);
  const cv = document.createElement('canvas'); cv.width = TW * views.length; cv.height = TH * times.length; const ctx = cv.getContext('2d');
  let t = 0; const at = [];
  times.forEach((T_, r) => { while (t < T_ - 1e-6) { frame(); t += DT; } restoreCam();
    views.forEach((vw, c) => { const s = shoot(vw, J, /hand|head|feet/.test(vw) ? .55 : .9); tile(ctx, s.c, c * TW, r * TH, TW, TH, `${name} ${f2(T_)} s · ${vw}`, s.crop); });
    restoreCam(); at.push(running(a) ? '' : '(act over)'); });
  restoreCam(); return overlay(cv) + (at.some(Boolean) ? ' ' + at.join(',') : '');
}
// a film strip: n frames from t0 to t1 from one fixed camera, then the last frame with the paths of the wrists,
// head, hips and feet drawn over it, a dot every 1/30 s (dots close together: slow; far apart: fast)
export function strip(name, t0, t1, n = 10, o = {}) {
  // first a dry run, to see where the act goes (the camera then frames all of it)
  stage(o); const J = jest().J; let a = begin(name); if (!a) return `${name}: did not start`;
  const lo = v(1e9, 1e9, 1e9), hi = v(-1e9, -1e9, -1e9), yaw0 = jest().st.yaw;
  for (let t = 0; t <= t1 && running(a); t += DT) { if (t >= t0) { const h = J.hips.getWorldPosition(v()); lo.min(h); hi.max(h); } frame(); }
  stage(o); a = begin(name);
  const y = yaw0 + (o.yawOff ?? .55), P = lo.clone().add(hi).multiplyScalar(.5), d = o.dist || Math.max(4.6, hi.distanceTo(lo) * 1.5 + 3.2), gy = J.g.position.y;
  const cam = [[P.x + Math.sin(y) * d, gy + (o.camH ?? 1.4), P.z + Math.cos(y) * d], [P.x, gy + (o.lookY ?? .95), P.z]];   // (o.camH / o.lookY: the camera's and its aim's heights over the ground)
  const cols = o.cols || Math.min(6, n + 1), rows = Math.ceil((n + 1) / cols), TW = o.tw || 320, TH = Math.round(TW * .75);
  const cv = document.createElement('canvas'); cv.width = TW * cols; cv.height = TH * rows; const ctx = cv.getContext('2d');
  const keys = { 'L wrist': [J.arms[0].hand, '#ffcf4a'], 'R wrist': [J.arms[1].hand, '#4ae0d8'], head: [J.head, '#ff6b8a'], hips: [J.hips, '#ffffff'], 'L foot': [J.legs[0].an, '#c58cff'], 'R foot': [J.legs[1].an, '#7dff7a'] };
  if (o.balls && J.toss) { if (o.balls === 'only') for (const k of ['head', 'hips', 'L foot', 'R foot']) delete keys[k]; J.toss.S.objs.forEach((x, i) => keys['ball ' + (i + 1)] = [x.mesh, ['#ff8a1a', '#1ab0ff', '#f4f4f4'][i % 3]]); }   // (o.balls: the things it throws too; 'only': just them and the wrists)
  const trail = Object.fromEntries(Object.keys(keys).map(k => [k, []]));
  let t = 0, i = 0; const next = k => t0 + (t1 - t0) * k / Math.max(1, n - 1);
  while (t <= t1 + 1e-6 && running(a)) {
    if (t >= t0) for (const k in keys) if (Math.round(t * FPS) % (o.every || 2) === 0) trail[k].push(shown(keys[k][0]) ? keys[k][0].getWorldPosition(v()) : null);
    if (i < n && t >= next(i) - 1e-6) { K().view(...cam); const c = K().render(); tile(ctx, c, (i % cols) * TW, Math.floor(i / cols) * TH, TW, TH, `${name} ${f2(t)} s`, o.crop || .7); restoreCam(); i++; }
    frame(); t += DT;
  }
  // the trails, over the last frame
  K().view(...cam); const c = K().render(), x0 = (i % cols) * TW, y0 = Math.floor(i / cols) * TH, crop = o.crop || .7; tile(ctx, c, x0, y0, TW, TH, 'trails', crop);
  const camO = K().camera; camO.updateMatrixWorld();
  const sw = c.width * crop, sh = Math.min(c.height, sw * TH / TW), toPx = p => { const s = p.clone().project(camO), px = (s.x * .5 + .5) * c.width, py = (-s.y * .5 + .5) * c.height;
    return [x0 + (px - (c.width - sw) / 2) * TW / sw, y0 + (py - (c.height - sh) / 2) * TH / sh]; };
  ctx.save(); ctx.beginPath(); ctx.rect(x0, y0, TW, TH); ctx.clip();
  for (const k in keys) { const pts = trail[k].map(p => p && toPx(p)); ctx.strokeStyle = keys[k][1]; ctx.fillStyle = keys[k][1]; ctx.lineWidth = 1.2; ctx.beginPath(); let up = true; pts.forEach(p => { if (!p) { up = true; return; } if (up) ctx.moveTo(...p); else ctx.lineTo(...p); up = false; }); ctx.stroke();
    for (const p of pts) if (p) { ctx.beginPath(); ctx.arc(p[0], p[1], 1.6, 0, 6.3); ctx.fill(); } }
  ctx.restore(); restoreCam();
  ctx.font = 'bold 12px sans-serif'; let lx = x0 + 6; for (const k in keys) { ctx.fillStyle = keys[k][1]; ctx.fillText(k, lx, y0 + TH - 8); lx += ctx.measureText(k).width + 10; }
  return overlay(cv);
}
// one moment, any views (for poses outside acts: idles, standing)
export function still(views = ['front', '3/4', 'L hand', 'R hand', 'head'], o = {}) {
  const J = jest().J, C = o.cols || 3, TW = o.tw || 540, TH = Math.round(TW * .75), cv = document.createElement('canvas'); cv.width = TW * Math.min(views.length, C); cv.height = TH * Math.ceil(views.length / C); const ctx = cv.getContext('2d');
  STAGE.cam ??= [K().camera.position.toArray(), [J.g.position.x, 1, J.g.position.z]];
  views.forEach((vw, i) => { const s = shoot(vw, J, /hand|head|feet/.test(vw) ? .55 : .9); tile(ctx, s.c, (i % C) * TW, Math.floor(i / C) * TH, TW, TH, (o.label || 'now') + ' · ' + vw, s.crop); });
  restoreCam(); return overlay(cv);
}
// for idle poses: stage it, let it stand until the idle you want comes up (by name), then return
export function idle(kind, o = {}) {
  stage(o); const st = jest().st; for (let k = 0; k < 60 * 120 && st.idleKind !== kind; k++) frame();
  for (let k = 0; k < (o.settle ?? 60); k++) frame(); return st.idleKind === kind ? 'ok' : 'not found';
}
// clipping in this one frame (for a held pose): the deepest few, worst first
export function now(o = {}) {
  const J = jest().J, SC = J.SC, w = v(), q = v(), out = new Map();
  const vols = J.vol.filter(x => shown(x.o));
  for (const p of J.pts) { if (!shown(p.o)) continue; p.o.localToWorld(w.set(...p.p));
    for (const vl of vols) { if (vl.grp === p.grp || (p.notTorso && vl.grp === 'torso')) continue; const d = depth(vl, w, q) * SC; if (d <= .005) continue;
      const k = `${p.n} (${side(+p.grp.slice(3))} ${p.grp.startsWith('arm') ? 'arm' : 'leg'}) into ${vl.n}${vl.soft ? ' (soft)' : ''}`; if (!out.has(k) || out.get(k) < d) out.set(k, d); } }
  const L = [...out.entries()].sort((a, b) => b[1] - a[1]); return L.length ? L.slice(0, o.top ?? 8).map(([k, d]) => `${mm(d)} ${k}`).join('; ') : 'clear';
}
// the checker's own picture of the body (to see that its volumes fit the model): pink wire volumes, yellow points
export function volumes(on = true) {
  const J = jest().J;
  for (const x of [...J.vol, ...J.pts]) if (x._h) { x._h.parent.remove(x._h); x._h = null; }
  if (!on) return 'off';
  const wire = new THREE.MeshBasicMaterial({ color: '#ff2a6a', wireframe: true, transparent: true, opacity: .38, depthTest: false }), dot = new THREE.MeshBasicMaterial({ color: '#ffe600', depthTest: false });
  for (const x of J.vol) { let m;
    if (x.kind === 'ell') { m = new THREE.Mesh(new THREE.SphereGeometry(1, 10, 6), wire); m.scale.set(...x.r); m.position.set(...x.c); }
    else { const P = x.prof.slice().sort((p, q) => p[1] - q[1]); m = new THREE.Mesh(new THREE.LatheGeometry(P.map(([r, y]) => new THREE.Vector2(r, y)), 10), wire);
      m.position.set(...x.pos); m.scale.set(1, 1, x.sz || 1); if (x.flip) m.rotation.x = Math.PI; }
    m.renderOrder = 999; x.o.add(m); x._h = m; }
  for (const p of J.pts) { const m = new THREE.Mesh(new THREE.OctahedronGeometry(.008), dot); m.position.set(...p.p); m.renderOrder = 1000; p.o.add(m); p._h = m; }
  return 'on';
}

// ---- contacts: for acrobatics (hands and feet held on the ground by the act). Every frame a hand is placed fully on its
// mark (a `mix` spec at 1) or a foot is pinned or planted, how far its palm / ball is from its spot, and how deep its glove
// or shoe goes under the ground; worst first. contacts('cartwheel') -> text
export function contacts(name, o = {}) {
  stage(o); const j = jest(), J = j.J, st = j.st, landY = PV().landY, a = begin(name); if (!a) return `${name}: did not start`;
  const L = J.limbs, F = J.feet.F, PALM = [-.028, -.062, 0], w = v(), q = v(), out = { hand: [], foot: [], under: [], flat: [] };
  let t = 0;
  while (running(a) && t < (o.max ?? 30)) {
    frame(); t += DT;
    for (const ar of J.arms) { const sp = L.S[ar.sx].spec, sx = ar.sx;
      if (sp?.mix && sp.mix[0] > .999 && sp.frame === 'world') { ar.hand.localToWorld(w.set(PALM[0] * sx, PALM[1], PALM[2])); out.hand.push([w.distanceTo(q.set(...sp.at)), t, side(sx), a.th]); }
      if (sp?.mix && sp.mix[0] > .999 && sp.frame === 'world') { const n = v(-sx, 0, 0).applyQuaternion(ar.hand.getWorldQuaternion(new THREE.Quaternion())); out.flat.push([Math.acos(Math.max(-1, Math.min(1, -n.y))), t, side(sx) + ' tw ' + f2(L.S[sx].tw ?? 0) + ' wr ' + J.R.J['wr' + sx].cur.map(x => f2(x)).join(','), a.th]); }
      for (const p of ar.gl.pts) { p.o.localToWorld(w.set(...p.p)); const d = landY(w.x, w.z) - w.y; if (d > .005) out.under.push([d, t, side(sx) + ' ' + (p.n || 'glove')]); } }
    for (const sx of [1, -1]) { const f = F[sx]; if (f.mode !== 'plant' || f.w < .999) continue; const Lg = f.L;
      Lg.to.localToWorld(w.set(0, -.012, .05)); out.foot.push([Math.hypot(w.x - f.lock.x, w.z - f.lock.z), t, side(sx), w.y - landY(w.x, w.z)]); }
  }
  const top = (arr, n = 6) => arr.sort((x, y) => y[0] - x[0]).slice(0, n).map(x => `${mm(x[0])} ${x[2]} at ${f2(x[1])} s${x[3] != null ? ' (' + f2(x[3]) + ')' : ''}`).join('; ');
  return `${name}: ${f2(t)} s${a.cw ? `, ${a.cw.n} cartwheel(s), contacts ${a.cw.cs.map(c => c.k + '@' + f2(c.th0) + '-' + f2(c.th1)).join(' ')}` : ''}\n` +
    `HAND OFF ITS MARK (${out.hand.length} frames): ${top(out.hand)}\nFOOT OFF ITS SPOT (${out.foot.length} frames): ${top(out.foot)}\nUNDER THE GROUND: ${top(out.under)}\nPALM TILTED OFF FLAT (rad): ${out.flat.sort((x, y) => y[0] - x[0]).slice(0, 6).map(x => f2(x[0]) + ' ' + x[2] + ' at ' + f2(x[1]) + ' s (' + f2(x[3]) + ')').join('; ')}` +
    (a.cw ? '\nSHORT OF REACH before letting go (mm): ' + a.cw.cs.map(c => c.k + ' ' + Math.round(c.over * 1000)).join(', ') : '');
}

// ---- props: the things it throws (the toss system's objects) against its body, every frame of an act; the hands and
// gloves that hold them are left out (a ball in the palm is meant to touch it). props('juggle') -> text
export function props(name, o = {}) {
  stage(o); const J = jest().J, SC = J.SC, a = begin(name); if (!a) return `${name}: did not start`;
  const vols = () => J.vol.filter(x => shown(x.o) && !x.grp.startsWith('arm')), w = v(), q = v(), worst = new Map(); let t = 0;
  while (running(a) && t < (o.max ?? 30)) {
    if (J.toss) J.toss.S.objs.forEach((x, i) => { if (!shown(x.mesh)) return; x.mesh.getWorldPosition(w);
      const r = (x.r ?? .045) * .9, c0 = w.clone();   // (its surface: the middle and six points round it, a little inside its skin)
      for (const vl of vols()) { let dd = 0; for (const o of [[0, 0, 0], [r, 0, 0], [-r, 0, 0], [0, r, 0], [0, -r, 0], [0, 0, r], [0, 0, -r]]) { const d = depth(vl, w.copy(c0).add(v(...o)), q) * SC; if (d > dd) dd = d; }
        if (dd > .005) { const k = `ball ${i + 1} into ${vl.n}`, c = worst.get(k) || { d: 0, at: 0, n: 0 }; c.n++; if (dd > c.d) { c.d = dd; c.at = t; } worst.set(k, c); } } });
    frame(); t += DT;
  }
  const L = [...worst.entries()].sort((x, y) => y[1].d - x[1].d);
  return `${name} props: ` + (L.length ? L.slice(0, 6).map(([k, c]) => `${mm(c.d)} ${k} at ${f2(c.at)} s (${c.n} frames)`).join('; ') : 'clear (ball middles never inside the body)');
}
