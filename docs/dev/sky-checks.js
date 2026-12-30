// The sky checks (relit keep, after Codex's review 12-20). Run before a release that changes the sky, the light,
// the weather or any being that changes the air or a light. From the browser console on any page of the local site
// (for example the dev server's /), with the local server serving docs/:
//
//   const S = await import('/dev/sky-checks.js');
//   await S.minutes()          // every weather, a frame a minute all day: the largest one-minute change in brightness
//   await S.visits()           // every being: a refresh of the sky while it is here must not flash the picture
//   await S.webgl1()           // as a browser without WebGL 2: every shader compiles and the sky draws
//
// Each returns its findings and a pass flag. Nothing here touches live data: the demo page only.
const SOUTH = [[2, 14, 34], [-6, 2, 0]];   // a far view: sky, ridges, hills, forest and the keep
const WEATHERS = ['clear', 'cloudy', 'rain', 'storm', 'fog', 'wind', 'gale', 'snow', 'ash', 'starfall', 'aurora', 'upward_rain', 'glass_hail', 'still'];

function frame(src, w = 400, h = 250) {   // a keep in a frame of its own; resolves once it can be driven
  return new Promise((res, rej) => {
    const f = document.createElement('iframe'); f.style.cssText = `position:fixed;left:0;top:0;width:${w}px;height:${h}px;z-index:9;border:0`;
    f.src = src; document.body.appendChild(f);
    let tries = 0;
    const wait = () => (f.contentWindow?.__keep?.K && f.contentWindow.__sky) ? res(f) : ++tries > 100 ? rej(new Error('did not start: ' + src)) : setTimeout(wait, 300);
    f.onload = () => setTimeout(wait, 500);
  });
}
// The picture's brightness (display RGB weighted for the eye, 0-255), drawn small, with what moves on its own pinned.
function brightness(f, hour, view = SOUTH) {
  const w = f.contentWindow, k = w.__keep, S = w.__sky;
  if (hour != null) k.setHour(hour);
  if (view) k.view(...view);
  k.K.root.visible = false;
  S.SKY_U.t.value = 100; S.renderer.shadowMap.needsUpdate = true;
  return look(k.render());
}
function look(canvas) {
  const g = document.createElement('canvas'); g.width = 64; g.height = 40; const x = g.getContext('2d'); x.drawImage(canvas, 0, 0, 64, 40);
  const d = x.getImageData(0, 0, 64, 40).data; let s = 0;
  for (let i = 0; i < d.length; i += 4) s += .2126 * d[i] + .7152 * d[i + 1] + .0722 * d[i + 2];
  return s / (d.length / 4);
}

// Every weather at intensity .8, medium quality, the far view: a frame a minute through the day. The old keep jumped
// up to 51 (of 255) in one minute at 5, 7 and 20 o'clock; after the fix the largest is under 2. Pass: under 3.
export async function minutes({ weathers = WEATHERS, limit = 3 } = {}) {
  const out = {};
  for (const wx of weathers) {
    const f = await frame(`/keep.html?demo&weather=${wx}&wi=.8`);
    f.contentWindow.__keep.setQuality('medium');
    let prev = brightness(f, 0), worst = 0, at = 0;
    for (let m = 1; m <= 1440; m++) {
      const v = brightness(f, m / 60 % 24); const d = Math.abs(v - prev);
      if (d > worst) { worst = d; at = m; } prev = v;
    }
    out[wx] = { worst: +worst.toFixed(2), at: `${at / 60 | 0}:${String(at % 60).padStart(2, '0')}` };
    f.remove();
  }
  return { pass: Object.values(out).every(r => r.worst < limit), limit, out };
}

// Every being in BEASTS (so one added later is checked too), at night and by day: spawned through the page's own path,
// left to settle, then the sky refreshed as the minute timer or a new state does. The frames just before and just
// after must match: the fog with eyes once showed the ordinary sky for a frame (Codex review, 12-20). Measured as a
// spike: how far the frame after the refresh stands from the middle of the frames either side (a being's own movement
// carries on through all three, a flash stands out). The old keep spiked .6 (night) to 2.9 (day); fixed, 0. Pass: no
// spike over `limit`, and no being throws.
export async function kinds() {
  const src = await (await fetch('/creatures.js')).text();
  const body = src.slice(src.indexOf('const BEASTS = {')), out = new Set();
  for (const m of body.matchAll(/^  ([a-zA-Z0-9_]+): \{$/gm)) out.add(m[1]);
  for (const m of src.matchAll(/^BEASTS\.([a-zA-Z0-9_]+) =/gm)) out.add(m[1]);
  for (const k of ['hair', 'trio', 'wax', 'coil', 'pit', 'blade']) out.add('kin' + k);   // (the callers: docs/kin.js)
  return [...out];
}
export async function visits({ list, hours = [23, 13], settle = 20, limit = .3, page = '/keep.html' } = {}) {
  list ??= await kinds();
  const f = await frame(page + '?demo&weather=clear', 640, 400), w = f.contentWindow, k = w.__keep, out = {};
  const errs = []; w.addEventListener('error', e => errs.push(String(e.message)));
  for (const hour of hours) for (const kind of list) {
    const id = 'sky-' + kind, now = Date.now(), name = `${kind} @${hour}`;
    try {
      k.setHour(hour);
      await k.setCreatures([{ id, kind, start: new Date(now - 150e3).toISOString(), end: new Date(now + 36e5).toISOString() }]);
      if (!k.beingRoot(id)) { out[name] = 'none'; continue; }
      k.view(...SOUTH); k.play(settle, 1 / 10); k.play(.1, 1 / 30);
      const before = look(k.render());
      k.updateSky(); k.play(1 / 30, 1 / 30);   // the refresh, then the next frame as the page would draw it
      const after = look(k.render());
      k.play(1 / 30, 1 / 30); const next = look(k.render());
      out[name] = { spike: +Math.abs(after - (before + next) / 2).toFixed(2), moving: +Math.abs(next - before).toFixed(2) };
    } catch (e) { out[name] = 'error ' + String(e).slice(0, 160); }
  }
  await k.setCreatures([]); f.remove();
  const bad = Object.entries(out).filter(([, r]) => typeof r === 'string' ? r.startsWith('error') : r.spike > limit);
  return { pass: !bad.length && !errs.length, limit, bad: Object.fromEntries(bad), errors: errs, checked: Object.keys(out).length, out };
}

// As a browser without WebGL 2 sees the keep (?webgl1): no shader fails, no GL error, and the sky and the ridges
// draw much as they do on WebGL 2 (the old keep drew both on WebGL 1; the first relit build lost them).
export async function webgl1({ hours = [13, 18.5, 23] } = {}) {
  // (one page after the other: with both drawing at once the graphics driver now and then left a pale band across the
  // WebGL 2 one, 9 times in 22; alone, or two of the same kind together, never in 36. 12-24)
  const out = {}, A = {}, B = {};
  const run = async (src, into) => { const f = await frame(src); f.contentWindow.__keep.setQuality('medium');
    for (const h of hours) for (const [vn, v] of [['south', SOUTH], ['up', [[0, 3, 6], [0, 40, -10]]]]) into[`${h} ${vn}`] = +brightness(f, h, v).toFixed(1); return f; };
  const one = await run('/keep.html?demo&weather=clear&webgl1', A), S = one.contentWindow.__sky, gl = S.renderer.getContext();
  out.webgl2 = S.renderer.capabilities.isWebGL2;
  out.glError = gl.getError();
  out.failedPrograms = S.renderer.info.programs.filter(p => p.diagnostics && !p.diagnostics.runnable).length;
  one.remove(); (await run('/keep.html?demo&weather=clear', B)).remove();
  for (const k in A) out[k] = { webgl1: A[k], webgl2: B[k] };
  const close = Object.entries(out).filter(([k]) => /^\d/.test(k)).every(([, r]) => Math.abs(r.webgl1 - r.webgl2) < 4);
  return { pass: out.webgl2 === false && out.glError === 0 && out.failedPrograms === 0 && close, out };
}
