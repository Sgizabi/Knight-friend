// Pacing and walking at any screen speed (keep.html?demo): import('./dev/pace-check.js').then(C => C.pace(240))
// Runs on the page's own test hook play(), so nothing is drawn and no one real is touched.
const k = window.__keep, J = k.K.J, V = k.K.root.position.constructor, wrap = a => Math.atan2(Math.sin(a), Math.cos(a));
const go = (place, action) => { window.__force = { place, action, minutes: 20, emote: 'dots', note: '', thoughts: [] }; };
function measure(fps, secs, each) {
  const r = { fps, metres: 0, gliding: 0, backwards: 0, footDown: 0, topTurn: 0, jump: 0, stops: 0 }, f = new V(), g = new V(), d3 = new V();
  let was = null, moved = 0, n = 0, still = 0;
  for (let i = 0; i < secs * fps; i++) {
    each?.(i / fps); k.play(.5 / fps, 1 / fps); k.K.root.updateMatrixWorld(true);
    J.anL.getWorldPosition(f); J.anR.getWorldPosition(g); k.K.root.getWorldDirection(d3);
    const p = k.K.root.position, c = { x: p.x, z: p.z, leg: J.thL.quaternion.x, yaw: Math.atan2(d3.x, d3.z), fx: f.x, fz: f.z, gx: g.x, gz: g.z };
    if (was) {
      const dx = c.x - was.x, dz = c.z - was.z, d = Math.hypot(dx, dz);
      r.topTurn = Math.max(r.topTurn, Math.abs(wrap(c.yaw - was.yaw)) * fps); r.jump = Math.max(r.jump, d);
      if (d * fps > .05) { n++; moved += d; still = 0; if (Math.abs(c.leg - was.leg) * fps < .02) r.gliding += d; if (Math.cos(Math.atan2(dx, dz) - c.yaw) < .5) r.backwards += d;
        const back = c.leg > was.leg;   // (the leg going back is the one he stands on)
        r.footDown += ((back ? c.fx - was.fx : c.gx - was.gx) * dx + (back ? c.fz - was.fz : c.gz - was.gz) * dz) / d; }
      else if (++still === Math.round(fps * .5)) r.stops++;
    }
    was = c;
  }
  r.metres = moved; r.gliding = Math.round(100 * r.gliding / (moved || 1)) + '%'; r.backwards = Math.round(100 * r.backwards / (moved || 1)) + '%'; r.footDown /= moved || 1;
  for (const q of ['metres', 'footDown', 'topTurn', 'jump']) r[q] = +r[q].toFixed(3);
  return r;   // gliding: share of the way with his legs still; footDown: how far the foot he stands on travels per metre walked (0: planted)
}
export const pace = (fps, secs = 32, place = 'courtyard') => { go(place, 'pace'); k.play(25, 1 / 30); const r = measure(fps, secs); delete window.__force; return r; };
export const arrive = (fps, from = 'fire', to = 'courtyard') => { go(from, 'stand'); k.play(30, 1 / 30); go(to, 'pace'); const r = measure(fps, 20); delete window.__force; return r; };
export const walk = (fps, from = 'fire', to = 'courtyard') => { go(from, 'stand'); k.play(30, 1 / 30); go(to, 'stand'); const r = measure(fps, 8); delete window.__force; return r; };
// the wave and a being to watch run on the page's real clock, which play() skips: on a freshly loaded page, no play() first
const wait = s => new Promise(r => setTimeout(r, s * 1000));
export async function wave() {
  go('courtyard', 'pace'); const p = k.K.root.position, at = { x: p.x, z: p.z };
  for (let i = 0; i < 300 && p.x > -6.7; i++) await wait(.1);   // (a hidden page runs slowly: until he is there, then until he is under way)
  await wait(4); k.greet();
  let arm = 0, moved = 0; for (let i = 0; i < 22; i++) { await wait(.1); arm = Math.max(arm, Math.abs(J.shL.quaternion.x)); if (i === 5) { at.x = p.x; at.z = p.z; } if (i > 5) moved = Math.max(moved, Math.hypot(p.x - at.x, p.z - at.z)); }
  await wait(4); const after = Math.hypot(p.x - at.x, p.z - at.z); delete window.__force; return { arm: +arm.toFixed(2), movedWhileWaving: +moved.toFixed(3), movedAfter: +after.toFixed(2) };
}
