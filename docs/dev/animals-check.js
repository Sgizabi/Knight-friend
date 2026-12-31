// The animals check (12-30, after the owl was found circling the keep in its perched pose). Run before a release that
// adds an animal or changes how one moves. From the browser console on any page of the local site:
//
//   const C = await import('/dev/animals-check.js');
//   await C.run()                              // every animal, three seeds: { pass, failed, table }
//   await C.run({ only: ['owl'], seeds: [7] }) // one of them
//
// The preview gallery never frightens an animal, so what it does when scared has to be looked for here. Each kind
// lives through: calm, a long scare, calm again; two short scares close together; and being brought in while
// something frightening is already at the keep. Every body is followed frame by frame. It must not:
//   frozen     travel with nothing in its body moving
//   wrongWay   travel backward or sideways to the way it faces
//   jump       get from one place to another faster than it can go
//   air        hang in the air (what walks), or go through the ground or under the lake (what doesn't live there)
//   blink      vanish or appear in the open near the keep
//   stays      still be about, on the move, well into a scare
//   lost       not be back near the keep a few minutes after it
// Nothing here touches live data: the demo page only, with its chances seeded so a failure can be run again.
const STEP = 1 / 30, KEEP = [-6, 0], NEAR = 35, LAKE = [27, 23, 11.6, 9.28, -.35];
// wall: may walk the wall top, and over the low stones by it.
// top: the fastest it may go (m/s, over the ground). walks: on its feet. calm: doesn't mind a scare (by design).
// comesAndGoes: out of sight part of the time anyway. known: seen and left as it is; reported, but not a failure.
// cycle: it does different things in turn over so many seconds, and is scared at eight points spread over them all.
// climb: how fast it may rise and fall as well (geese follow the hills).
// settles: hides by sitting still where it is. home: how far from the keep it lives.
const KINDS = {
  owl: { top: 14 }, crows: { top: 18 }, songbirds: { top: 16 }, bats: { top: 28 }, butterflies: { top: 6, settles: true },
  hares: { top: 9, walks: true }, deer: { top: 9, walks: true }, fox: { top: 9, walks: true }, cat: { top: 9, walks: true, wall: true },
  herd: { top: 25, walks: true, home: 90 }, flock: { top: 32, home: 95, comesAndGoes: true, cycle: 170 }, ducks: { top: 16, home: 75, swims: true },
  hawk: { top: 10, home: 90, calm: true }, geese: { top: 15, climb: 45, calm: true, passes: true }, fish: { top: 3, calm: true, swims: true, comesAndGoes: true },
  fireflies: { lights: true },
};
// the longest unbroken stretch allowed, in seconds (turning round takes a moment; so does a leap)
const LIMIT = { frozen: .5, wrongWay: .5, air: 1.1, ground: .3 };

function frame(src) {
  return new Promise((res, rej) => {
    const f = document.createElement('iframe'); f.style.cssText = 'position:fixed;left:0;top:0;width:400px;height:250px;z-index:9;border:0';
    f.src = src; document.body.appendChild(f); let tries = 0;
    const wait = async () => {
      const k = f.contentWindow?.__keep;
      if (k?.K && (await k.setAnimals(['owl']).catch(() => [])).length) { await k.setAnimals([]); f.contentWindow.requestAnimationFrame = () => 0; await new Promise(q => setTimeout(q, 200)); return res(f); }   // (the page's own clock stops: only the check moves time on)
      return ++tries > 100 ? rej(new Error('did not start: ' + src)) : setTimeout(wait, 300);
    };
    f.onload = () => setTimeout(wait, 500);
  });
}
const seeded = s => () => { s = s + 0x6D2B79F5 | 0; let x = Math.imul(s ^ s >>> 15, 1 | s); x = x + Math.imul(x ^ x >>> 7, 61 | x) ^ x; return ((x ^ x >>> 14) >>> 0) / 4294967296; };

async function live(w, kind, seed) {
  const k = w.__keep, K = KINDS[kind], faults = [], land = k.outside.meshHeight;
  let scene = k.K.J.hips; while (scene.parent) scene = scene.parent;
  const scare = on => { const n = Date.now(); return k.setCreatures(on ? [{ id: 'check-scare', kind: '__none', nature: 'hostile', start: new Date(n - 6e4).toISOString(), end: new Date(n + 72e5).toISOString() }] : []); };
  // (the page works out every place in the scene after each step, which is nearly all the time this takes; once, as the animal
  // comes, is enough: what it stands on does not move)
  const settle = () => { const P = Object.getPrototypeOf(scene); scene.updateMatrixWorld = P.updateMatrixWorld; scene.updateMatrixWorld(true); scene.updateMatrixWorld = () => {}; };
  const bring = async () => {
    await k.setAnimals([]); const before = new Set(scene.children); await k.setAnimals([kind]);
    const root = scene.children.find(c => !before.has(c) && c.isGroup && c.userData.alive); if (!root) throw new Error(kind + ' did not come');
    const batches = root.children.filter(c => c.isInstancedMesh && c.geometry.attributes.aA), out = [];
    if (batches.length) batches.forEach((m, b) => { for (let i = 0; i < m.instanceMatrix.count; i++) out.push({ m, i, name: `${kind} ${b}.${i}`, run: {}, a: null }); });
    else root.children.filter(c => c.isGroup).forEach((g, i) => { const nodes = []; g.traverse(o => { if (o !== g) nodes.push(o); }); out.push({ g, nodes, name: `${kind} ${i}`, run: {}, a: null }); });
    settle(); let dim = null; root.traverse(o => { if (o.material?.uniforms?.uDim) dim = o.material.uniforms.uDim; });
    return { out, dim };
  };
  const at = v => {
    if (v.g) { const p = v.g.position, y = v.g.rotation.y; return { x: p.x, y: p.y, z: p.z, fx: Math.sin(y), fz: Math.cos(y), on: v.g.visible }; }
    const a = v.m.instanceMatrix.array, o = v.i * 16, s = Math.hypot(a[o], a[o + 1], a[o + 2]), f = Math.hypot(a[o + 8], a[o + 10]) || 1;
    return { x: a[o + 12], y: a[o + 13], z: a[o + 14], fx: a[o + 8] / f, fz: a[o + 10] / f, on: s > 1e-4 };
  };
  const stir = v => {   // how much its body moved since the last frame, wherever it has got to
    const first = !v.a, a = v.a ??= new Float64Array(v.g ? v.nodes.length * 3 : 4); let d = 0, j = 0;
    const see = q => { d += Math.abs(q - a[j]); a[j++] = q; };
    if (v.g) for (const n of v.nodes) { const r = n.rotation; see(r.x); see(r.y); see(r.z); }
    else { const q = v.m.geometry.attributes.aA.array, o = v.i * 4; see(q[o]); see(q[o + 1]); see(q[o + 2]); see(q[o + 3]); }
    return first ? 1 : d;
  };
  const worst = {}, note = (what, v, phase, tm, c, n) => {
    const key = phase + ' ' + what, w0 = worst[key]; if (w0 && w0.n >= n) return;
    worst[key] = { phase, fault: what, who: v.name, at: +tm.toFixed(1), where: [c.x, c.y, c.z].map(q => +q.toFixed(1)), n: +n.toFixed(2) };
  };
  const stretch = (v, what, on, lim, phase, tm, c) => { v.run[what] = on ? (v.run[what] || 0) + STEP : 0; if (v.run[what] > lim) note(what === 'ground' ? 'air' : what, v, phase, tm, c, v.run[what]); };
  const far = c => Math.hypot(c.x - KEEP[0], c.z - KEEP[1]);
  let who, top = 0;
  const phase = async (name, secs, hush = Infinity) => {
    for (let i = 0; i < secs / STEP; i++) {
      k.advance(STEP, STEP); const tm = i * STEP;
      for (const v of who.out) {
        const c = at(v), p = v.p, s = stir(v); v.p = c;
        if (p && p.on !== c.on && !K.comesAndGoes && !K.passes && far(c.on ? c : p) < NEAR) note('blink', v, name, tm, c.on ? c : p, 1);
        if (!c.on) { v.run = {}; continue; }
        const g = land(c.x, c.z), water = Math.hypot((c.x - LAKE[0]) / LAKE[2], (c.z - LAKE[1]) / LAKE[3]) < 1;
        if (!K.swims || !water) stretch(v, 'ground', c.y < g - (K.walks ? .3 : .05), LIMIT.ground, name, tm, c);
        if (!K.swims && water) stretch(v, 'lake', c.y < LAKE[4] - .1, LIMIT.ground, name, tm, c);
        if (K.walks) stretch(v, 'air', c.y > g + (K.wall ? .8 : .35) && !(K.wall && c.x > -17.9 && c.x < -5 && Math.abs(c.z + 4.3) < .45), LIMIT.air, name, tm, c);
        if (!p?.on) continue;
        const dx = c.x - p.x, dz = c.z - p.z, d = Math.hypot(dx, dz), v2 = d / STEP; top = Math.max(top, v2);
        if (Math.hypot(d, c.y - p.y) / STEP > (K.climb || K.top * 1.4) || v2 > K.top) note('jump', v, name, tm, c, v2);
        const going = v2 > .6;
        stretch(v, 'wrongWay', going && (dx * c.fx + dz * c.fz) / (d || 1) < .4, LIMIT.wrongWay, name, tm, c);
        stretch(v, 'frozen', going && s < .004, LIMIT.frozen, name, tm, c);
        if (tm > hush && far(c) < NEAR && !(K.settles && v2 < .05)) note('stays', v, name, tm, c, tm);
      }
      if (i % 1500 === 1499) await new Promise(r => setTimeout(r, 0));
    }
  };
  const back = name => { if (K.comesAndGoes || K.passes) return; for (const v of who.out) { const c = at(v); if (!v.never && (!c.on || far(c) > (K.home || 48))) note('lost', v, name, 0, c, 1); } };
  const lit = (name, want) => { if (who.dim && Math.abs(who.dim.value - want) > .1) faults.push({ phase: name, fault: want ? 'lost' : 'stays', who: kind, n: who.dim.value }); };
  const hush = K.calm ? Infinity : 20;

  w.Math.random = seeded(seed * 7919);
  await scare(false); who = await bring();
  await phase('calm', 200);
  for (const v of who.out) v.never = !at(v).on;   // (a place in a batch that nobody fills: a herd without a stag)
  await scare(true); await phase('long scare', 300, hush); lit('long scare', 0);
  await scare(false); await phase('after it', 260); back('after it'); lit('after it', 1);
  await scare(true); await phase('short scare', 2); await scare(false); await phase('short scare', 5); await scare(true); await phase('short scare', 6);
  await scare(false); await phase('after short', 200); back('after short');
  if (K.cycle) for (let q = 0; q < 8; q++) { await scare(true); await phase('scared by turns', 10); await scare(false); await phase('scared by turns', K.cycle * 3 / 8 - 10); }
  await k.setAnimals([]); await scare(true); who = await bring(); await phase('came in a scare', 60, hush);
  await scare(false); await phase('then calm', 200); who.out.forEach((v, i) => { v.never = K.home > 48 && !at(v).on; }); back('then calm');
  await k.setAnimals([]);
  faults.push(...Object.values(worst));
  const isKnown = x => K.known?.[x.fault];
  return { kind, seed, top: +top.toFixed(1), faults: faults.filter(x => !isKnown(x)), known: faults.filter(isKnown) };
}

export async function run({ only = Object.keys(KINDS), seeds = [1, 2, 3], page = '/keep.html?demo' } = {}) {
  const f = await frame(page), rnd = f.contentWindow.Math.random, table = [];
  try { for (const kind of only) for (const seed of seeds) table.push(await live(f.contentWindow, kind, seed)); }
  finally { f.contentWindow.Math.random = rnd; f.remove(); }
  const failed = [...new Set(table.filter(r => r.faults.length).map(r => r.kind))];
  return { pass: !failed.length, failed, table };
}
// the same in a few lines a kind: what went wrong, in which phase, how badly
export const short = r => Object.fromEntries([...new Set(r.table.map(q => q.kind))].map(kind => {
  const rows = r.table.filter(q => q.kind === kind), seen = {};
  for (const q of rows) for (const x of q.faults) { const key = `${x.phase}: ${x.fault}`; if (!seen[key] || seen[key].n < x.n) seen[key] = { ...x, seed: q.seed }; }
  return [kind, { top: Math.max(...rows.map(q => q.top)), faults: Object.entries(seen).map(([key, x]) => `${key} ${x.n} (${x.who} at ${x.at}s, ${x.where}, seed ${x.seed})`) }];
}));
