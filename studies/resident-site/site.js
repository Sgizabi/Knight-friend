// =====================================================================================
// His places on the land, his camp, and his day: what his plan says he is doing, as one moment after another.
// =====================================================================================
const PLACES = {                                                     // where he stops (x, z), and what he looks toward
  camp: { p: [-27.25, 21.25], to: [-9, 4] }, forest: { p: [-35.75, 18], to: [-20, 9] }, plain: { p: [-10, 34], to: [6, 22] },
  meadow: { p: [-23.5, -12.5], to: [-6, -20] }, road: { p: [-33, -1.9], to: [-26, 1.5] }, hills: { p: [42, -18.5], to: [0, 2] }, lake: { p: [19.95, 31.15], to: [27, 23] },
};
const FIRE_AT = [1.52, 1.3], SHELTER_AT = [-2.43, -2.1];              // in his own frame at the camp (x: his left, z: ahead)
const DOES = { stand: 'float', gaze: 'gaze', sit: 'sit', sleep: 'sleep', read: 'read', write: 'write', draw: 'draw', work: 'work', pace: 'roam', vigil: 'gaze' };
const HANDS = ['read', 'write', 'draw', 'work', 'fish'];
const STAND = 8.1, SAT_AT = 14.4, LAIN = 18, RISE = 1.35, ROUND = { read: 10, write: 11, draw: 12, work: 9, fish: 12 }, TAKE = 2.8, LAP_TIME = 34, REST = 9, LAP_R = 1.9;
const NAMES = { camp: 'by his fire', lake: 'at the lake', forest: 'at the forest edge', plain: 'on the open plain', hills: 'in the hills', meadow: 'in the meadow', road: 'by the old road' };
const TOWARD = { camp: 'to his camp', lake: 'to the lake', forest: 'to the forest edge', plain: 'out onto the plain', hills: 'to the hills', meadow: 'to the meadow', road: 'to the old road' };
const SAYS = { float: 'standing', gaze: 'looking out', sit: 'sitting', sleep: 'asleep', read: 'reading', write: 'writing', draw: 'drawing', work: 'working with his hands', fish: 'fishing', roam: 'wandering', vigil: 'keeping watch' };
const ms = x => new Date(x).getTime(), frame = (p, yaw, [x, z]) => [p[0] + Math.cos(yaw) * x + Math.sin(yaw) * z, p[1] - Math.sin(yaw) * x + Math.cos(yaw) * z];
const facing = ({ p, to }) => Math.atan2(to[0] - p[0], to[1] - p[1]);
const campThings = () => { const { p } = PLACES.camp, y = facing(PLACES.camp); return [[...frame(p, y, FIRE_AT), .42], [...frame(p, y, SHELTER_AT), 1.5], [...frame(p, y, [.95, -.75]), .5]]; };

// His plan as steps with a beginning, each with a place and something to do. After the last one: asleep at his camp
// through his night (midnight to 7 AM Eastern, as his own records have it), or sitting by the fire.
// The plans before it come first, each until the next begins. A new plan shows two minutes late (LAG), so that every page
// has heard of it by then: one open all day and one opened just now see him set out from the same place at the same moment.
const LAG = 120, DAY = 86400, has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
function asStep(x) {
  const place = has(PLACES, x.place) ? x.place : 'camp', act = place === 'lake' && x.action === 'sit' && x.fishing ? 'fish' : has(DOES, x.action) ? DOES[x.action] : 'sit';
  return { place, act, say: x.action === 'vigil' ? 'vigil' : act, note: x.note || '', thoughts: x.thoughts || [] };
}
// what he does when a plan has run out, from t (in seconds) to the next change of day or night
function resting(t) {
  const d = new Date(t * 1000), h = d.getUTCHours(), night = h >= 5 && h < 12, next = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate() + (!night && h >= 12 ? 1 : 0), night ? 12 : 5) / 1000, act = night ? 'sleep' : 'sit';
  return { t0: t, place: 'camp', act, say: act, note: night ? '' : 'Dozing by the fire until he next wakes.', thoughts: [], dur: next - t, rest: true };
}
function stepsOf(data, now) {
  const out = [], plans = [...(data.earlier || []), data.plan].filter(p => p.steps.length && ms(p.start)), lag = data.lag ?? LAG; if (!data.plan.steps.length) return out;
  if (data.stopped && data.written) now = ms(data.written) / 1000;   // (on hold since then: that is his now)
  // (a plan that has yet to begin, and nothing known before it: until then he is at rest at his camp)
  for (let t = now, n = 0, first = plans.length ? ms(plans[0].start) / 1000 : 0; t < first && n < 99; n++) { const s = resting(t), end = Math.min(t + s.dur, first); out.push({ ...s, dur: end - t }); t = end; }
  plans.forEach((plan, n) => {
    const from = ms(plan.start) / 1000 + (n ? lag : 0), until = n < plans.length - 1 ? ms(plans[n + 1].start) / 1000 + lag : Infinity; let t = ms(plan.start) / 1000;
    const add = s => { const a = Math.max(s.t0, from), b = Math.min(s.t0 + s.dur, until); if (b - a > 0) out.push({ ...s, t0: a, dur: b - a }); };
    for (const x of plan.steps) { add({ ...asStep(x), t0: t, dur: x.minutes * 60 }); t += x.minutes * 60; }
    // then rest, one night or day after another. Days long past are passed over once, before the first of them, so that
    // each turn of this ends later than the last; and it never runs further ahead than anybody could be watching.
    t = Math.max(t, (Math.floor(Math.min(until, now) / DAY) - 2) * DAY + 5 * 3600);
    for (const end = until < Infinity ? Math.min(until, now + 60 * DAY) : now + DAY; t < end;) { const s = resting(t); add(s); t += s.dur; }
  });
  if (!data.stopped) return out;
  // his life is on hold: he stays where he last was, at rest, and starts nothing
  const s = out.find(s => now < s.t0 + s.dur) || out.at(-1);
  return [{ ...s, t0: 0, dur: Infinity, act: s.act === 'sleep' ? 'sleep' : s.act === 'sit' || HANDS.includes(s.act) ? 'sit' : 'float', note: '', thoughts: [] }];
}

// What the page was told, checked and copied: anything that isn't what it should be is refused before it can change him.
export function tidy(raw) {
  const bad = what => { throw new TypeError('his records: ' + what); }, object = (v, what) => v && typeof v === 'object' && !Array.isArray(v) ? v : bad(what);
  const text = (v, what, most = 400) => v == null ? '' : typeof v === 'string' ? v.slice(0, most) : bad(what), list = (v, what) => v == null ? [] : Array.isArray(v) ? v : bad(what);
  const time = (v, what) => typeof v === 'string' && ms(v) > 0 ? v : bad(what);
  const step = x => { object(x, 'a step'); if (!(Number.isFinite(x.minutes) && x.minutes > 0 && x.minutes <= 1440)) bad('how long a step is');
    return { place: text(x.place, 'a place', 40), action: text(x.action, 'an action', 40), minutes: x.minutes, note: text(x.note, 'a note'), thoughts: list(x.thoughts, 'thoughts').map(q => text(q, 'a thought')).filter(Boolean).slice(0, 12), fishing: x.fishing === true }; };
  const plan = p => { object(p, 'a plan'); const steps = list(p.steps, 'steps'); return steps.length ? { start: time(p.start, 'when a plan began'), steps: steps.slice(0, 40).map(step) } : { start: null, steps: [] }; };
  const entry = e => { object(e, 'a diary entry'); return { time: text(e.time, 'a time', 40), mood: text(e.mood, 'a mood', 60), text: text(e.text, 'a diary entry', 6000) }; }, or = (f, other) => { try { return f(); } catch { return other; } };
  object(raw, 'nothing to read'); const name = text(raw.name, 'a name', 60).trim(); if (!name) bad('no name');
  const live = or(() => raw.live && { text: text(raw.live.text, 'a thought'), time: time(raw.live.time, 'a time') }, null);
  return { name, epithet: text(raw.epithet, 'an epithet', 120), written: raw.written == null ? null : time(raw.written, 'when it was written'), stopped: raw.stopped === true, heard: or(() => time(raw.heard, 'when he was last heard of'), null), due: or(() => time(raw.due, 'when to hear of him'), null), live: live || null, plan: raw.plan == null ? { start: null, steps: [] } : plan(raw.plan),
    earlier: or(() => { const p = list(raw.earlier, 'earlier plans').slice(-3).map(q => or(() => plan(q), null)); return p.slice(p.lastIndexOf(null) + 1); }, []), before: raw.before && has(PLACES, raw.before.place) && has(DOES, raw.before.action) ? { place: raw.before.place, action: raw.before.action } : null,
    lag: Number.isFinite(raw.lag) ? Math.min(3600, Math.max(0, raw.lag)) : undefined, entry: or(() => raw.entry && entry(raw.entry), null) || null,
    diary: raw.diary === null ? null : or(() => list(raw.diary, 'his diary'), []).slice(0, 40).map(e => or(() => entry(e), null)).filter(Boolean) };
}

// From one moment (where he is, how he is) into a step: every movement in turn, each finished before the next begins.
// (whatever movement he is in the middle of, he finishes; walking, he comes to a halt along the way he was going)
function passage(map, from, step, t0, extra = [], height = null) {
  let { prior, ahead } = from; from = { ...from, prior: null, ahead: null }; const halt = step.halt === true;   // (halt: he goes nowhere, and stops where he is)
  const home = halt ? { p: [from.x, from.z] } : PLACES[step.place], spot = extra.length && !halt ? clearSpot(map, home.p, extra) : home.p, place = spot === home.p ? home : { p: spot, to: home.to };   // (somebody is standing there: beside them)
  const hands = HANDS.includes(step.act) && (step.act !== 'fish' || place === home) ? step.act : '', u1 = step.act === 'sleep' ? LAIN : hands || step.act === 'sit' ? SAT_AT : STAND;
  const roam = step.act === 'roam', aloft = step.act === 'float' || roam ? 1 : 0, yaw1 = halt ? from.yaw : facing(place), there = Math.hypot(from.x - place.p[0], from.z - place.p[1]) < .3; let moving = from.v > .03;
  const parts = []; let t = 0, held = from.act, w = from.w, u = from.u, hover = from.hover, yaw = from.yaw, x = from.x, z = from.z;
  const add = (dur, o) => { if (dur > 0) { parts.push({ a: t, dur, ...o }); t += dur; } };
  if (held && w > 0 && (held !== hands || !there)) { if (w >= 1) add((ROUND[held] - from.busy % ROUND[held]) % ROUND[held], { on: true }); add(TAKE * w, { w: [w, 0] }); w = 0; held = ''; }
  const up = !there || moving || u1 <= STAND, turnTime = (a, b) => Math.abs(angle(b - a)) / TURN * 1.5;
  if (up && u > STAND) { add(u - STAND, { u: [u, STAND] }); u = STAND; }
  let way = null, ways = null;
  if (halt) { if (moving && ahead?.length > 1) { const stop = journey(ahead, from.v, height, true, yaw); add(stop.dur, { way: stop, hover: [hover, 1] }); hover = 1; yaw = stop.yaw1; [x, z] = ahead.at(-1); } }
  else if (!there || moving) {
    const route = () => journey(findWay(map, [x, z], place.p, extra, moving ? yaw : null) || [[x, z], place.p.slice()], moving ? from.v : 0, height, false, moving ? yaw : null);
    way = route();
    if (moving && way.hard) { if (ahead?.length > 1) { const halt = journey(ahead, from.v, height, true, yaw); add(halt.dur, { way: halt, hover: [hover, 1] }); hover = 1; yaw = halt.yaw1; [x, z] = ahead.at(-1); } moving = false; way = route(); }
    if (!moving) { const b = yaw + angle(way.yaw0 - yaw); add(Math.max(RISE * (1 - hover), turnTime(yaw, b)), { yaw: [yaw, b], hover: [hover, 1] }); hover = 1; }
    ways = { a: t, dur: way.dur, way, hover: [hover, 1] }; add(way.dur, ways); hover = 1; yaw = way.yaw1; [x, z] = place.p;
  }
  const lap = roam ? lapFrom(map, place.p, yaw1, extra) : null, b = halt ? yaw : yaw + angle((lap ? lap.yaw : yaw1) - yaw);
  if (up || hover !== aloft) { add(Math.max(Math.abs(hover - aloft) * RISE, turnTime(yaw, b), .01), { yaw: [yaw, b], hover: [hover, aloft] }); hover = aloft; yaw = b; }
  if (u !== u1) { add(Math.abs(u1 - u), { u: [u, u1] }); u = u1; }
  if (hands && (held !== hands || w < 1)) add(TAKE * (1 - w), { w: [w, 1], act: hands });
  const settled = t, laps = lap?.at, looks = step.act === 'gaze';
  return { step, t0, settled, idle: roam && !lap, arrives: ways ? ways.a + ways.dur : 0, way, parts, forget() { prior = null; },
    // the first moment, from t on, at which something new can begin
    rest(t) {
      const s = t - t0, p = parts.find(p => s >= p.a && s < p.a + p.dur), end = s < 0 ? 0 : p && (!p.way || p.a + p.dur - s < 3.5) ? p.a + p.dur : s, o = this.at(t0 + end); o.prior = now => this.at(now);
      if (o.v > .03) { const far = o.v ** 2 / (2 * GATHER) + .03; let d = 0; ahead = [[o.x, o.z]]; for (let k = 1; k < 400 && d < far; k++) { const q = this.at(t0 + end + k * .05), [a, b] = ahead.at(-1), e = Math.hypot(q.x - a, q.z - b); if (e < .15) { if (q.v < .02) { if (e > .02) ahead.push([q.x, q.z]); break; } continue; } d += e; ahead.push([q.x, q.z]); } o.ahead = ahead; }
      return [t0 + end, o];
    }, at(now) {
    if (now < t0 && prior) return prior(now);
    const s = Math.max(0, now - t0), o = { x: from.x, z: from.z, yaw: from.yaw, u: from.u, hover: from.hover, act: from.act, w: from.w, v: 0, bend: 0, gaze: from.gaze * soft(1.6, 0, s), busy: from.busy, walking: false, y: null };
    if (from.w >= 1 && from.act === hands && there && !moving) o.busy += s;
    for (const p of parts) {
      if (s < p.a) break; const k = Math.min(1, (s - p.a) / p.dur), e = k * k * (3 - 2 * k), done = k >= 1;
      if (p.u) o.u = p.u[0] + (p.u[1] - p.u[0]) * k;
      if (p.hover) o.hover = p.hover[0] + (p.hover[1] - p.hover[0]) * Math.min(1, p.way ? 1 : e);
      if (p.yaw) o.yaw = p.yaw[0] + (p.yaw[1] - p.yaw[0]) * e, o.bend = done ? 0 : (p.yaw[1] - p.yaw[0]) * 6 * k * (1 - k) / p.dur;
      if (p.on) o.busy = from.busy + Math.min(p.dur, s - p.a);
      if (p.act) { o.act = p.act; o.busy = Math.max(0, s - p.a - p.dur); }
      if (p.w) { o.w = p.w[0] + (p.w[1] - p.w[0]) * k; if (done && !p.w[1]) o.act = ''; }
      if (p.way) { const q = p.way.at(s - p.a); o.x = q.x; o.z = q.z; o.y = done ? null : q.y; o.yaw = q.yaw; o.v = done ? 0 : q.v; o.bend = done ? 0 : q.bend; o.walking = !done; o.left = p.way.dur - (s - p.a); }
    }
    if (s > settled) {
      if (laps) Object.assign(o, laps(s - settled));
      if (looks) o.gaze = Math.max(o.gaze, soft(0, 2.5, s - settled));
    }
    o.going = !!ways && now >= t0 && s < ways.a + ways.dur;
    return o;
  } };
}
// Wandering: once round a small circle from where he stopped, a rest there, and round again.
function lapFrom(map, p, toward, extra = []) {
  for (const r of [LAP_R, 1.4, 1, .8]) for (const turn of [0, .5, -.5, 1, -1, 1.6, -1.6, 2.3, -2.3, Math.PI]) for (const side of [1, -1]) {
    const yaw = toward + turn;
    const c = [p[0] + Math.cos(yaw) * r * side, p[1] - Math.sin(yaw) * r * side];
    const spot = a => [c[0] - Math.cos(yaw + a * side) * r * side, c[1] + Math.sin(yaw + a * side) * r * side];
    let ok = true; for (let k = 0; k < 16 && ok; k++) { const q = spot(k / 8 * Math.PI), i = map.at(...q); ok = i >= 0 && map.room[i] >= BODY + .1 && extra.every(([u, v, r]) => Math.hypot(q[0] - u, q[1] - v) - r >= BODY + .1); }
    if (!ok) continue;
    const E = .16, full = 1 / (1 - E), run = k => k < E ? full * k * k / (2 * E) : k > 1 - E ? 1 - full * (1 - k) ** 2 / (2 * E) : full * (k - E / 2);
    return { yaw, at: s => {
      s -= REST * .4; if (s < 0) return {}; const T = LAP_TIME * r / LAP_R, n = s % (T + REST); if (n > T) return { gaze: soft(0, 2, n - T) * soft(T + REST, T + REST - 2, n) };
      const k = n / T, a = run(k) * 2 * Math.PI, [x, z] = spot(a), v = full * Math.min(1, k / E, (1 - k) / E) * 2 * Math.PI * r / T;
      return { x, z, yaw: yaw + a * side, v, bend: v / r * side };
    } };
  }
  return null;
}

// The camp: a ring of stones with a fire, a bedroll, a low shelter, a few books; and his rod at the lake.
function buildCamp(THREE, body, api, root) {
  const { V, group, mesh, oval, tube, panel, paint, bake, lit, aura, random, sides } = body.tools, { mix } = body, tau = Math.PI * 2, { sin, cos, PI } = Math;
  const { p, } = PLACES.camp, yaw = facing(PLACES.camp), put = (at, turn = 0) => { const [x, z] = frame(p, yaw, at), g = group(root, x, api.ground(x, z), z); g.rotation.y = yaw + turn; return g; };
  const hearth = put(FIRE_AT), rng = random(911);
  for (let i = 0; i < 11; i++) { const a = i * tau / 11; oval(hearth, paint([0x5b5650, 0x6e675c, 0x4c4a47][i % 3]), .29 * sin(a), .03, .29 * cos(a), .075 + .018 * sin(i * 5), .06, .066, 0).rotation.y = a; }
  for (let i = 0; i < 5; i++) { const a = i * 1.257 + .3; tube(hearth, i % 2 ? 0x2c211b : 0x46301f, [[.2 * sin(a), .03, .2 * cos(a)], [-.02 * sin(a), .15, -.02 * cos(a)]], [.026, .018], 7); }
  oval(hearth, paint(0x1c1815), 0, .012, 0, .24, .02, .24); bake(hearth);
  const embers = oval(hearth, lit(0xd8481a), 0, .03, 0, .12, .022, .12);
  const flames = [[0xff7a1e, .085, .36], [0xffa637, .06, .29], [0xffd987, .034, .2], [0xff8a28, .05, .25], [0xffb34a, .04, .22]].map(([c, r, h], i) => {
    const g = new THREE.ConeGeometry(r, h, 7, 4); g.translate(0, h / 2, 0);
    const o = mesh(hearth, g, new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity: .82, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false, fog: false }), i < 3 ? 0 : (i === 3 ? .055 : -.05), .03, i < 3 ? 0 : (i === 3 ? .03 : -.035));
    o.userData.rest = g.attributes.position.array.slice(); return o;
  });
  const halo = aura(hearth, 0xff8130, 1.7, .3, 0, .24, 0), sparks = Array.from({ length: 7 }, () => aura(hearth, 0xffa040, .03, .9));
  const glow = new THREE.PointLight(0xff8a3c, 0, 9, 1.6); glow.position.set(0, .45, 0); hearth.add(glow);
  const bed = put([0, -.93]);
  // (laid along the ground as it lies, a finger above it)
  const cloth = (w, l, lift, c, z0 = 0) => { const g = new THREE.PlaneGeometry(w, l, 4, Math.max(1, Math.round(l * 5))); g.rotateX(-PI / 2); g.translate(0, 0, z0); const q = g.attributes.position;
    for (let i = 0; i < q.count; i++) { const [x, z] = frame(p, yaw, [q.getX(i), -.93 + q.getZ(i)]); q.setY(i, api.ground(x, z) - bed.position.y + lift); } g.computeVertexNormals(); mesh(bed, g, paint(c)); };
  cloth(.98, 2.05, .004, 0x5b3f33); for (let i = 0; i < 5; i++) cloth(.98, .035, .0075, 0xa58c62, -.84 + i * .42);
  bake(bed);
  const shelter = put(SHELTER_AT, .5), top = [[-1.05, 1.22, .62], [1.05, 1.16, .62]], low = [[-1.15, 0, -1.05], [1.15, 0, -1.05]];
  for (const [x, h] of [[-1.05, 1.3], [1.05, 1.24]]) for (const s of sides) tube(shelter, 0x5c4029, [[x + s * .22, -.08, .72], [x - s * .05, h, .6]], [.026, .018], 7);
  tube(shelter, 0x6d4d31, [[-1.28, 1.23, .62], [1.28, 1.16, .62]], .024, 7);
  const hide = [], idx = [], n = 8;
  for (let i = 0; i <= n; i++) for (let j = 0; j <= n; j++) {
    const u = i / n, v = j / n, a = top[0].map((q, k) => mix(q, top[1][k], u)), b = low[0].map((q, k) => mix(q, low[1][k], u));
    hide.push([mix(a[0], b[0], v) + .03 * sin(j * 3 + i), mix(a[1], b[1], v) - .1 * sin(PI * v) * (.6 + .4 * sin(PI * u)) + .012 * sin(i * 4 + j * 3) - (j === n ? .05 : 0), mix(a[2], b[2], v)]);
    if (i && j) { const k = i * (n + 1) + j; idx.push(k - n - 2, k - n - 1, k, k - n - 2, k, k - 1); }
  }
  panel(shelter, 0x7a5b3e, hide, idx);
  for (let i = 1; i < 4; i++) tube(shelter, 0x5c4029, [[-1.05 + i * .52, 1.2, .6], [-1.15 + i * .57, .0, -1.02]], .016, 6);
  bake(shelter);
  const things = put([.95, -.75], .5);
  [[0x255358, .2, .27], [0x83412a, .18, .25], [0x6b6335, .17, .23]].forEach(([c, w, d], i) => { mesh(things, new THREE.BoxGeometry(w, .036, d), paint(c), .01 * i, .022 + .037 * i, 0).rotation.y = .24 * i - .2; });
  bake(things);
  let fire = 0;
  return { glow, hearth, tick(now, dt, want, wind, day) {
    fire += (want - fire) * (1 - Math.exp(-dt * .8));
    const flick = .88 + .08 * sin(now * 7.3) + .06 * sin(now * 12.7 + 1);
    glow.intensity = 17 * (1 - .84 * day) * fire * flick; halo.material.opacity = (.36 - .24 * day) * (.12 + .88 * fire) * flick; embers.material.color.setRGB(.75 * flick * (.35 + .65 * fire), .22 * flick * (.2 + .8 * fire), .06);
    flames.forEach((f, k) => {
      f.visible = fire > .04; if (!f.visible) return; const q = f.geometry.attributes.position, r = f.userData.rest;
      for (let i = 0; i < q.count; i++) { const y = r[i * 3 + 1], s = y * y * 6 * (.045 + .03 * wind); q.setX(i, r[i * 3] + s * sin(now * (4.1 + k * .7) + y * 9 + k * 2) + s * wind * 1.6); q.setZ(i, r[i * 3 + 2] + s * cos(now * 3.4 + y * 8 + k)); }
      q.needsUpdate = true; f.scale.y = fire * (.86 + .2 * sin(now * (5.3 + k) + k * 1.7) + .09 * sin(now * 13 + k));
    });
    sparks.forEach((s, i) => { const f = (now * (.23 + .03 * i) + i * .37) % 1; s.visible = fire > .6; s.position.set(.09 * sin(i * 9 + f * 5) + f * wind * .6, .2 + f * 1.15, .08 * cos(i * 7 + f * 4)); s.material.opacity = (1 - f) * .85; });
  } };
}

export function start(api, data, opts = {}) {
  data = tidy(data);                                                  // (before anything of his is made)
  const { THREE, scene } = api, root = new THREE.Group(); scene.add(root);
  try { return living(api, data, opts, root); } catch (e) { scene.remove(root); root.traverse(o => o.geometry?.dispose()); throw e; }
}
function living(api, data, opts, root) {
  const { THREE, scene } = api;
  const body = longHook(THREE, root), { actor, posed } = body, camp = buildCamp(THREE, body, api, root), map = landMap(api, campThings());
  const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), slope = new THREE.Quaternion(), tilt = new THREE.Quaternion(), spin = new THREE.Quaternion(), normal = V(), UP = V(0, 1, 0), hip = V(), none = new THREE.Quaternion();
  let line = [], steps = [], state = null, now = 0, slip = 0, rate = 1, waited = 0, last = null, override = null, known = '', inView = true, rerouted = false;
  const dy = (x, z) => api.ground(x, z), over = (x, z) => { let top = dy(x, z); for (let k = 0; k < 6; k++) top = Math.max(top, dy(x + .34 * Math.sin(k * 1.047), z + .34 * Math.cos(k * 1.047))); return top; };
  const here = { x: PLACES.camp.p[0], z: PLACES.camp.p[1], yaw: facing(PLACES.camp), u: SAT_AT, hover: 0, act: '', w: 0, v: 0, bend: 0, gaze: 0, busy: 0 };
  const still = (place, act) => ({ ...passage(map, { ...here }, { place, act }, 0, [], over).at(1e7), v: 0, bend: 0 });
  // On hold somewhere other than where his records leave him: only until nobody is looking.
  const settle = () => { if (steps[0]?.halt) { steps = stepsOf(state, now); line = []; override = null; } };
  function plan(next) {
    const id = JSON.stringify([next.plan, next.earlier, next.stopped, next.before, next.stopped && next.written]); if (state && id === known) { state = next; return; }
    const t = now - slip, leg = last && steps.length ? during(t) : null; state = next; known = id; steps = stepsOf(next, now || (opts.clock ?? Date.now() / 1000)); line = []; override = null; if (!leg || !steps.length) return;
    // as a page opened now would show him: nearly always just where he is. If not (this page heard late), he goes on from
    // where he is while anyone can see him.
    const o = during(t).at(t), near = (a, b, d) => Math.abs(a - b) < d;
    if (!inView || near(o.x, last.x, .05) && near(o.z, last.z, .05) && near(o.u, last.u, .05) && near(o.hover, last.hover, .05) && near(o.w, last.w, .02) && near(o.v, last.v, .05) && o.act === last.act && (!last.w || near(o.busy, last.busy, .05)) && Math.abs(angle(o.yaw - last.yaw)) < .03) return;
    const [t1, from] = leg.rest(t); from.v *= rate; line = []; override = { from, t: t1 };
    // (his life put on hold while he is on his way, or elsewhere: he stops there, as he is, and sets out for nowhere)
    const [x, z] = PLACES[steps[0].place].p; if (next.stopped && (from.v > .03 || Math.hypot(from.x - x, from.z - z) > .3)) steps = [{ ...steps[0], act: from.u > 16 ? 'sleep' : from.u > STAND ? 'sit' : 'float', halt: true }];
  }
  // the passage for a moment, each made from how the one before it left him
  function during(t) {
    let i = steps.findIndex(s => t < s.t0 + s.dur); if (i < 0) i = steps.length - 1; if (i < 0) return null;
    const first = override ? Math.max(0, steps.findIndex(s => override.t < s.t0 + s.dur)) : 0;
    i = Math.max(i, first);   // (the movement he is finishing may outlast the step it belongs to: then it is the next one he goes on into)
    for (let k = Math.max(first, line.length || first); k <= i; k++) {
      while (line.length < k) line.push(null);
      const s = steps[k], before = line[k - 1], [t, from] = before ? before.rest(s.t0) : override ? [override.t, override.from] : [s.t0, state.before ? still(state.before.place, DOES[state.before.action]) : still(s.place, s.act === 'roam' ? 'float' : s.act)];
      line[k] = passage(map, from, s, t, [], over);
    }
    return line[i];
  }
  // Someone in his way: he waits for them to pass, and if they stay, goes round.
  // (others: what stands or moves near him, as small discs, a few times a second: [x, z, radius, and how fast it goes])
  let near = [], looked = -1, lookedAt = 0; const was = new Map(), c = V(), one = new THREE.Matrix4();
  function lookRound(t, clock) {
    if (t - looked < .3 && t >= looked) return near;
    const dt = clock - lookedAt; looked = t; lookedAt = clock; near = [];
    for (const [id, thing] of api.about()) {
      const cells = new Map(); let n = 0, sx = 0, sz = 0;
      const take = (o, m) => { const g = o.geometry; if (!g.boundingSphere) g.computeBoundingSphere(); const s = g.boundingSphere; c.copy(s.center).applyMatrix4(m); const e = m.elements, r = s.radius * Math.hypot(e[0], e[1], e[2]);
        if (r > 4 || c.y - r > api.ground(c.x, c.z) + 2.3 || Math.hypot(c.x - last.x, c.z - last.z) > 13) return;
        n++; sx += c.x; sz += c.z; const k = `${Math.round(c.x)},${Math.round(c.z)}`, q = cells.get(k); if (!q || q[2] < r) cells.set(k, [c.x, c.z, Math.min(1.4, r)]); };
      if (Math.hypot(thing.position.x - last.x, thing.position.z - last.z) > 90) continue;
      thing.traverseVisible(o => { if (!o.isMesh || o.isSprite || o.material?.transparent || o.material?.depthWrite === false) return; if (o.isInstancedMesh) { for (let i = 0; i < Math.min(o.count, 40); i++) { o.getMatrixAt(i, one); take(o, one.premultiply(o.matrixWorld)); } } else take(o, o.matrixWorld); });
      if (!n) { was.delete(id); continue; }
      const p = [sx / n, sz / n], q = was.get(id), v = q && dt > 0 && dt < 3 ? [(p[0] - q[0]) / dt, (p[1] - q[1]) / dt] : [0, 0]; was.set(id, p); if (Math.hypot(...v) > 4) v[0] = v[1] = 0;
      for (const d of cells.values()) near.push([...d, ...v]);
    }
    return near;
  }
  function clearAhead(leg, t, clock, wall) {
    const at = leg.at(t), soon = leg.at(t + 2); if (!last || at.v < .02 && soon.v < .02) return true;       // (he isn't going anywhere)
    for (const [x, z, r, vx, vz] of lookRound(clock, wall)) {
      const d0 = Math.hypot(x - last.x, z - last.z), room = r + .7;
      for (let s = .5; s <= 4.5; s += .5) { const p = leg.at(t + s), d = Math.hypot(x + vx * s - p.x, z + vz * s - p.z); if (d < room && d < d0) return false; }
    }
    return true;
  }
  function place(s, t, dt) {
    const { x, z } = s, g = dy(x, z);
    actor.root.position.set(x, g + ((s.y ?? over(x, z)) - g) * s.hover, z);
    const e = .55; normal.set(dy(x - e, z) - dy(x + e, z), 2 * e, dy(x, z - e) - dy(x, z + e)).normalize(); slope.setFromUnitVectors(UP, normal); tilt.copy(none).slerp(slope, 1 - s.hover);
    actor.root.quaternion.copy(tilt).multiply(spin.setFromAxisAngle(UP, s.yaw));
    const m = soft(0, .62, s.v * rate), look = .4 * Math.sin(t * .13) + .1 * Math.sin(t * .31 + 1);
    body.waterAt = api.water - actor.root.position.y;
    posed({ m, u: s.u, hover: s.hover, gaze: s.gaze, look, turn: Math.max(-.38, Math.min(.38, s.bend * rate * .42)) }, s.act, s.w, s.busy, t);
  }
  // his rod, left at the lake when he isn't using it, on two forked sticks
  const shore = new THREE.Group(); root.add(shore);
  { const spot = PLACES.lake, yaw = facing(spot), rest = body.actRoot('fish').root, y = dy(...spot.p);
    shore.position.set(spot.p[0], y, spot.p[1]); shore.rotation.y = yaw; body.waterAt = api.water - y;
    place({ ...still('lake', 'fish'), w: .001 }, 0, 0); const copy = rest.clone(); copy.visible = true; copy.traverse(o => { if (o.geometry) o.geometry = o.geometry.clone(); });
    shore.add(copy); shore.userData.rod = copy;
    const { tube, group, bake } = body.tools, sticks = group(shore);
    copy.updateMatrix(); const rod = copy.children[0]; rod.updateMatrix();
    for (const d of [-.19, .42]) { const q = V(0, d, 0).applyMatrix4(rod.matrix).applyMatrix4(copy.matrix), r = .02; for (const s of [1, -1]) tube(sticks, 0x4b3625, [[q.x, q.y - .09, q.z], [q.x + s * .045, q.y + .035, q.z]], .009, 5); tube(sticks, 0x4b3625, [[q.x, -.3, q.z], [q.x, q.y - .08, q.z]], .012, 5); }
    bake(sticks); }
  plan(data);
  // black cloth on a dark night: its folds a little paler then, so he can be made out
  const cloths = []; for (const part of [actor.body, ...actor.arms.map(a => a.sleeve)]) part.traverse(o => { for (const m of [o.material].flat()) if (m?.isMeshStandardMaterial && !cloths.some(c => c[0] === m)) cloths.push([m, m.color.clone()]); });
  const sphere = new THREE.Sphere(V(), 1.9), view = new THREE.Frustum(), pv = new THREE.Matrix4(); let skipped = 0;
  const saying = s => last?.going ? `walking ${TOWARD[s.place]}` : `${SAYS[line.at(-1)?.idle && s.say === 'roam' ? 'float' : s.say]} ${NAMES[s.place]}`;
  const self = {
    root, opts, map, PLACES, actor, body, get line() { return line; }, get now() { return last; }, get state() { return state; },
    update(d) { plan(tidy(d)); }, get here() { return steps.length > 0; }, fresh(d) { opts.clock = null; state = null; last = null; override = null; line = []; now = 0; plan(tidy(d)); },
    focus(out) { return out.copy(actor.root.position).add(hip.set(0, last && last.u > 16 ? .25 : last && last.u > 11 ? .62 : 1.02, 0)); },
    get yaw() { return last?.yaw ?? 0; }, get lying() { return !!last && last.u > 16.5; }, get walking() { return !!last?.walking; }, get slip() { return slip; },
    // his plan as this page shows it, from this moment on: [{ text, from, until }], in seconds, the first of them now
    get nowSays() { const s = steps.find(x => now < x.t0 + x.dur) || steps.at(-1); return s ? s.t0 + saying(s) : ''; },
    agenda(t = now) {
      const i = steps.findIndex(x => t < x.t0 + x.dur); if (i < 0 || state.stopped) return [];
      const rows = steps.slice(i).filter((s, n) => !n || !s.rest); return rows.every(s => s.rest) ? [] : rows.map((s, n) => ({ text: !n && s.t0 <= t ? saying(s) : `${SAYS[s.say]} ${NAMES[s.place]}`, from: s.t0, until: s.t0 + s.dur }));
    },
    // what he is doing, in words; '' until his records are read
    doing(t = now) {
      const s = steps.find(x => t < x.t0 + x.dur) || steps.at(-1); if (!s || !last) return null;
      const live = state.live && t - ms(state.live.time) / 1000 < 1500 && t >= ms(state.live.time) / 1000 ? state.live.text : '';
      const mine = s.thoughts, n = mine.length ? Math.min(mine.length - 1, Math.floor((t - s.t0) / s.dur * mine.length)) : 0;
      if (state.stopped) return { text: '', note: '', thought: '', asleep: s.act === 'sleep', key: 'stopped', stopped: true };
      return { text: saying(s), note: s.note, thought: live || mine[Math.max(0, n)] || '', asleep: s.act === 'sleep' && last.u > 16, key: s.place + '|' + s.act, stopped: !!state.stopped };
    },
    tick(t, dt, clockNow = Date.now() / 1000) {
      const jump = Math.abs(clockNow - now) > 5, el = jump ? 0 : Math.max(0, clockNow - now); now = clockNow; if (!steps.length) { actor.root.visible = false; return; }   // (el: how long it has really been, however slowly the page draws)
      while (steps.at(-1).t0 + steps.at(-1).dur < now + DAY / 4) { const e = steps.at(-1); steps.push(resting(e.t0 + e.dur)); }
      actor.root.visible = true; if (jump) { settle(); slip = waited = 0; rate = 1; if (last && (override || rerouted)) { line = []; override = null; } rerouted = false; }   // (away a while: where anyone else would find him)
      let leg = during(now - slip); const at = leg.at(now - slip), going = at.walking || at.v > .02; if (now - slip > leg.t0 + 6) leg.forget();
      const free = !last || jump || clearAhead(leg, now - slip, t, now), want = free ? (slip > .2 && at.walking ? 1.15 : 1) : 0;
      rate += (want - rate) * (1 - Math.exp(-el * 2.6)); if (rate < .01 && !want) rate = 0; if (!going && free) rate = 1;
      slip = Math.max(0, slip + el * (1 - rate)); waited = free ? 0 : waited + el;
      if (waited > 5) {                                               // (they are staying)
        const k = line.indexOf(leg), extra = near.map(([x, z, r]) => [x, z, r + .35]);
        leg = line[k] = passage(map, { ...last, v: 0 }, leg.step, now - slip, extra, over); waited = 0; rerouted = true;
      }
      last = leg.at(now - slip); if (!rate) last.bend = 0;
      const s = steps.find(x => now < x.t0 + x.dur) || steps.at(-1), home = s.place === 'camp' && !last.walking;
      camp.tick(t, dt, state.stopped ? 0 : home ? (s.act === 'sleep' ? .45 : 1) : 0, Math.min(1, (api.wind?.s || 0) * 1.5), api.day ?? 1);
      { const dark = 1 - (api.day ?? 1); for (const [m, was] of cloths) { m.color.copy(was).multiplyScalar(1 + 2.2 * dark); m.emissive.setRGB(.0075 * dark, .0095 * dark, .0145 * dark); } }
      shore.userData.rod.visible = !(last.act === 'fish' && last.w > 0);
      sphere.center.set(last.x, dy(last.x, last.z) + 1, last.z);
      const cam = api.camera; view.setFromProjectionMatrix(pv.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse));
      const seenNow = view.intersectsSphere(sphere) || opts.always, d = cam.position.distanceTo(sphere.center); inView = opts.always || seenNow && d < 45; if (!inView) settle();
      if (seenNow && (d < 26 || opts.always || ++skipped % 3 === 0)) place(last, t, dt); else { actor.root.position.set(last.x, last.y ?? dy(last.x, last.z), last.z); }   // (his cloth is worked out only while he can be seen)
    },
    remove() { scene.remove(root); root.traverse(o => o.geometry?.dispose()); },
  };
  return self;
}

// A made-up day, for previews: 'read:lake' for one thing, or nothing for a little of everything.
export function demo(what) {
  const [asked, place] = (what || '').split(':'), act = { float: 'stand', roam: 'pace' }[asked] || asked, now = Date.now(), one = act && act !== 'day';
  const day = [['read', 'camp', 3], ['gaze', 'plain', 3], ['sit', 'lake', 3], ['write', 'forest', 3], ['pace', 'meadow', 3], ['vigil', 'road', 3], ['draw', 'hills', 4], ['work', 'camp', 4], ['sleep', 'camp', 5]];
  const step = ([action, place, minutes]) => ({ action: action === 'fish' ? 'sit' : action, place, minutes, fishing: place === 'lake' && (action === 'fish' || !one), note: 'A made-up day, for looking at.', thoughts: ['A thought of his would show here.'] });
  return { name: 'The other one', epithet: 'a made-up day', lag: 0, before: one ? { place: place || 'camp', action: 'sit' } : null, plan: { start: new Date(now - (one ? 60000 : 5000)).toISOString(), steps: one ? [step([act, place || 'camp', 600])] : day.map(step) },
    entry: { time: new Date(now).toISOString(), mood: 'calm', text: 'His diary would show here.' } };
}
