// For testing the Neighbours on the live keep page (keep.html?demo): in the console,
//   const T = await import('./dev/nb-test.js?v=' + Date.now());
//   await T.visit({ visit: 'pair', spot: 'wall', members: [...], ... }, { ago: 60 })   // a visit, started `ago` seconds back
//   T.measure()   // where each one is: feet to the ground, nearest the keep (z), height, the sack's lowest point
// The nb fields are as brain/neighbours.py writes them (see docs/dev/neighbours-book.md §9-10).
const K = () => window.__keep;
export const kid = (costume, o = {}) => ({ costume, name: o.name || 'Pip', wear: o.wear ?? .1, ...o });
export function visit(nb, o = {}) {
  const now = Date.now(), ago = (o.ago ?? 120) * 1000;
  const a = { id: o.id || 'nb-test-' + Math.random().toString(36).slice(2, 6), kind: o.kind || 'neighbours', render: 'neighbours', nature: o.nature || 'gentle',
    start: new Date(now - ago).toISOString(), end: new Date(now - ago + (o.len ?? 1800) * 1000).toISOString(), variant: { kind: nb.visit },
    nb: { stage: 2, tells: [], ambient: null, beats: [], sack: false, ...nb }, ...(o.where ? { where: o.where } : {}), ...(o.extra || {}) };
  window.__nbLast = a;
  return K().setCreatures([a], o.traces || [], undefined, o.seeing ?? 4);
}
// what he chose, and what they did, as the brain writes it back mid-visit (seconds from now: at)
export function choose(choice, nbAdd = {}, at = 0) {
  const a = window.__nbLast; a.chose = { choice, at: new Date(Date.now() + at * 1000).toISOString() }; a.met = true; Object.assign(a.nb, nbAdd);
  return K().setCreatures([a], [], undefined, window.__nbSeeing ?? 4);
}
export function root() { return K().beingRoot(K().beingsHere[0]); }
// the Parent (session C): a visit, then the same visit again started so that `what` happens `before` seconds from now
// (what: an act's name: look, point, count, straighten, listen, breath; or arrive, dawdle, mistake, sit, puppet, leave)
let npN = 0;
export async function parentAt(nb, o = {}, what = null, before = 3) {
  await visit(nb, { ...o, ago: 0, id: 'np-test-' + (++npN) });
  for (let i = 0; i < 3; i++) { K().advance?.(.05); await new Promise(r => setTimeout(r, 60)); }
  const P = root()?.userData.npPlan?.(); if (!P || !what) return P;
  const leg = P.ph.find(p => p.leg?.dw != null);
  const t = what === 'sit' ? P.stand.sit?.[0] : what === 'mistake' ? P.ph.find(p => p.mistake)?.t0 : what === 'dawdle' ? (leg ? leg.t0 + leg.leg.dw : null)
    : what === 'puppet' ? P.pup?.t0 : what === 'leave' ? P.stand.t1 : what === 'arrive' ? P.stand.t0 : P.acts.find(x => x.name === what && x.st === P.stand)?.t0 ?? P.acts.find(x => x.name === what)?.t0;
  window.__npWhen = t;
  return visit(nb, { ...o, ago: Math.max(0, (t ?? 0) - before), id: 'np-test-' + (++npN) });
}
// where the Parent's parts are: feet to the ground, the crook's foot, the grips, the child's hand in its hand
export function npMeasure() {
  const r = root(), Pa = r.userData.np, gy = K().outside.meshHeight, V = (x, y, z) => new Pa.g.position.constructor(x, y, z); r.updateMatrixWorld(true);
  const w = o => o.getWorldPosition(V()), f = v => +v.toFixed(3);
  const feet = [1, -1].map(sx => { const b = Pa.leg[sx].an.localToWorld(V(0, -.066, .085)); return f(b.y - .009 * Pa.sc - gy(b.x, b.z)); });
  const st = Pa.staff, foot = st.localToWorld(V(0, -2.0, 0)), hook = st.localToWorld(V(0, .55, 0));
  const kid = r.userData.npKids?.[0], ch = kid ? kid.N.B.arm[-1].wr.localToWorld(V(0, -.045, 0)) : null, ph = Pa.arm[1].wr.localToWorld(V(0, -.1, .02));
  return { at: [f(Pa.g.position.x), f(Pa.g.position.z)], hips: f(Pa.hips.position.y), feet, crookFoot: f(foot.y - gy(foot.x, foot.z)), hookUp: f(hook.y - foot.y),
    head: f(w(Pa.head).y - gy(Pa.g.position.x, Pa.g.position.z)), childHand: ch ? f(ch.distanceTo(ph)) : null };
}
export function measure() {
  const r = root(), gy = K().outside.meshHeight; r.updateMatrixWorld(true);
  const box = (obj, skip) => { const mn = [1e9, 1e9, 1e9], mx = [-1e9, -1e9, -1e9];
    obj.traverse(o => { if (!o.isMesh || (skip && skip(o))) return; for (let v = o; v; v = v.parent) if (!v.visible) return; o.geometry.computeBoundingBox();
      const b = o.geometry.boundingBox.clone().applyMatrix4(o.matrixWorld); ['x', 'y', 'z'].forEach((k, j) => { mn[j] = Math.min(mn[j], b.min[k]); mx[j] = Math.max(mx[j], b.max[k]); }); });
    return [mn, mx]; };
  return r.userData.nbm.map(x => { const B = x.N.B; if (!B.g.visible) return { i: x.i, hidden: true };
    const p = B.g.position, inSack = o => { for (let v = o; v; v = v.parent) if (v === x.N.sack) return true; return false; };
    const [mn, mx] = box(B.g, inSack), [smn] = x.N.sack.visible ? box(x.N.sack) : [null];
    return { i: x.i, c: x.m.costume, at: [+p.x.toFixed(2), +p.z.toFixed(2)], feet: +(mn[1] - gy(p.x, p.z)).toFixed(3), zmin: +mn[2].toFixed(2), top: +(mx[1] - gy(p.x, p.z)).toFixed(2),
      sack: smn && smn.map(v => +v.toFixed(2)), ask: x.askK != null ? +x.askK.toFixed(2) : null }; });
}

// ---- the scenario panel: keep.html?demo&outdoors=fish&at=0.4&nbtest ------------------------------------
// One dropdown with every part of the Neighbours' live visits (session B): pick one and it plays, with the
// camera where you can see it. "Again" replays it. (Rooken is out at the lake, so the turn can happen there;
// at the keep they look over at the courtyard as usual.)
const L = 300, MID = .5 * L;   // (the tells and beats are put at the middle of a 5-minute visit)
const tellAt = (t, extra = {}) => ({ tell: t, who: null, at: .5, ...extra });
const WALL = [[-14.6, 2.4, 1.7], [-16.1, 1.0, 5.3]], WIDE = [[-14.9, 2.3, 1.9], [-13.9, 1.1, 5.4]];
const pair = () => [kid('pumpkin', { grin: .5, wear: .3 }), kid('witch', { name: 'Ned', wear: .45 })];
const four = () => ['ghost', 'cat', 'pumpkin', 'robot'].map((c, i) => kid(c, { name: 'K' + i, wear: .15 }));
const ALL = ['ghost', 'skeleton', 'pumpkin', 'mummy', 'scarecrow', 'witch', 'cat', 'robot', 'vampire', 'paperbag', 'bunny', 'oldmask', 'spider', 'fish', 'bush'];
const night = () => ({ visit: 'allhallows', spot: 'wide', sack: true, parent: true, members: [{ costume: 'ghost', name: 'Big', wear: .3, sib: 'tallghost' }, ...ALL.map((c, i) => kid(c, { name: 'K' + i, wear: .05 + (i % 5) * .1, grin: .9 }))] });
const trick = k => ({ trace: { kind: 'trick', id: 'neighbours-t' + k, since: new Date(Date.now() - 1800e3).toISOString(), trick: k, hours: 4 } });
// the Parent's moments (session C): a walk with one child, its count, the dawdle, listening, the long breath, the
// mistaken thing, the pocket, the hands in its shadow; sat at the forest edge and by the lake; standing back while the children are at the wall
const NPK = [[-4.6, 2.3, -1.4], [-7.6, 2.6, 9.4]], NPL = [[9.6, 3.2, 2.6], [15.2, 2.4, 9.8]];
const pwalk = (beats, o = {}) => ({ visit: 'walk', spot: 'road', parent: true, stage: 3, members: [kid(o.costume || 'pumpkin', { grin: .4, wear: .2 })], beats });
const P1 = [{ beat: 'point', at: ['the keep', 'the lake'] }];
const PSIT = (spot, n = 2) => ({ visit: 'sit', spot, parent: true, stage: 3, members: [kid('ghost', { name: 'Ada' }), kid('witch', { name: 'Ned' })].slice(0, n), beats: [{ beat: 'point', at: ['the keep'] }, { beat: 'listen' }, { beat: 'breath' }] });
export const PSCENES = [
  ['Parent: the walk, arriving by the keep', 'Up the old road with the child by the hand; it stops, turns them both to the keep, looks it over (side-on: one eye), points it out with the crook.', { hour: 15, view: NPK, kind: 'parent', len: 900, nb: pwalk([...P1, { beat: 'count', really: 1, says: 3 }]), parent: 'arrive', before: 6 }],
  ['Parent: the count (wrong)', 'Lets go, taps the child\'s head, then the empty air beside it twice; raises its hand past its side and holds up three.', { hour: 15, view: NPK, kind: 'parent', len: 900, nb: pwalk([...P1, { beat: 'count', really: 1, says: 3 }]), parent: 'count', before: 1 }],
  ['Parent: the count, and one more for him', 'Counts the child right (one), then turns an eye on the keep and puts up one more finger: it counts him too.', { hour: 15, view: NPK, kind: 'parent', len: 900, nb: pwalk([...P1, { beat: 'count', really: 1, says: 1 }, { beat: 'counted' }]), parent: 'count', before: 1 }],
  ['Parent: the dawdle', 'Between the keep and the lake the child stops to look at something off the road; the drover walks on, stops, twists round, one eye back on it; holds out its hand as the child trots up.', { hour: 15, view: [[3.5, 3.4, 19.5], [-1.0, 2.0, 9.6]], kind: 'parent', len: 900, nb: pwalk([...P1, { beat: 'dawdle', who: 0 }, { beat: 'straighten', who: 0 }]), parent: 'dawdle', before: 1 }],
  ['Parent: the costume put straight', 'By the lake: the child\'s head, knocked askew in the dawdle, set straight by the big fingers.', { hour: 15, view: NPL, kind: 'parent', len: 900, nb: pwalk([...P1, { beat: 'dawdle', who: 0 }, { beat: 'straighten', who: 0 }]), parent: 'straighten', before: 1 }],
  ['Parent: listening upward', 'Still; its head tips to turn one eye to the sky, as if something were said far above; its breath held; the child goes still too.', { hour: 15, view: NPK, kind: 'parent', len: 600, nb: pwalk([...P1, { beat: 'listen' }]), parent: 'listen', before: 1 }],
  ['Parent: the long breath (rare)', 'Its head down in front of the child; one long sigh of mist rolls over the wall toward the keep; the light in the broken horn swells and fades.', { hour: 17.5, view: NPK, kind: 'parent', len: 600, nb: pwalk([...P1, { beat: 'breath' }]), parent: 'breath', before: 1 }],
  ['Parent: a thorn bush taken for a child', 'By the barrow it lets go, holds its open hand out low to the bush and waits; taps its top twice; looks from the bush to the child; takes the child\'s hand and goes on.', { hour: 15, view: [[-19.5, 3.0, 11.5], [-23.4, 1.4, 4.6]], kind: 'parent', len: 900, nb: pwalk([...P1, { beat: 'mistake', thing: 'a thorn bush by the barrow' }]), parent: 'mistake', before: 1 }],
  ['Parent: the old milestone taken for a child', 'The same, at a milestone by the road.', { hour: 15, view: [[-16.5, 3.0, 12.4], [-19.6, 1.4, 5.6]], kind: 'parent', len: 900, nb: pwalk([...P1, { beat: 'mistake', thing: 'the old milestone by the road' }]), parent: 'mistake', before: 1 }],
  ['Parent: something of his in its pocket', 'A thing taken from him sticks out of its coat pocket (here: his whetstone).', { hour: 15, view: [[-6.2, 2.1, 6.6], [-7.2, 1.5, 9.4]], kind: 'parent', len: 900, nb: pwalk([...P1, { beat: 'pocket', thing: 'a whetstone' }]), parent: 'arrive', before: -20 }],
  ['Parent: hands in its shadow (dusk)', 'At dusk, for a while, its shadow shows two big hands above it, holding it by strings, like a puppet. Only in the shadow.', { hour: 17.6, view: [[0, 10, 24], [-10, 0, 14]], kind: 'parent', len: 900, nb: pwalk([...P1, { beat: 'puppet' }]), parent: 'puppet', before: -4 }],
  ['Parent: sitting down at the forest edge', 'It walks off the road to the trees with two children, lets go, sits down on the ground (its crook set down beside its foot, held lower), and watches the keep.', { hour: 15, view: [[-24.5, 3.4, 18.5], [-31.4, 1.6, 13.2]], kind: 'parent', len: 1200, nb: PSIT('forest'), parent: 'sit', before: 3 }],
  ['Parent: sat by the lake', 'Sat by the water, its left side to the keep, one eye on it; the children about it.', { hour: 16, view: [[6.5, 3.4, 21], [13.0, 1.4, 24.6]], kind: 'parent', len: 1200, nb: PSIT('lake', 1), parent: 'sit', before: -12 }],
  ['Parent: standing back while they ask (supervising)', 'The children at the wall; it stands back on the road; it counts them with its crook (one at a time, a small push at each; four, though there are three) and they go still.', { hour: 16, view: [[-6.4, 4.2, 15.6], [-14.0, 1.6, 6.6]], len: 900, nb: { visit: 'supervise', spot: 'wall', parent: true, sack: true, stage: 2, members: [kid('ghost'), kid('cat', { name: 'Ned' }), kid('robot', { name: 'Ivy' })], beats: [{ beat: 'point', at: ['the gate'] }, { beat: 'count', really: 3, says: 4 }] }, parent: 'count', before: 1 }],
  ['Parent: October 31, watching them all', 'All 15 about the place and an older sibling; the Parent stands on the road east of them, counting them with its crook, a full hand flashed for each five.', { hour: 17, view: [[-1.5, 7.0, 18.0], [-13.0, 0, 7.0]], len: 4800, nb: { ...night(), beats: [{ beat: 'count', really: 15, says: 17 }, { beat: 'listen' }] }, parent: 'count', before: 2 }],
];
export const SCENES = [
  ['A pair at the wall, asking for a treat', 'One holds its sack out over the low stretch; the other waits beside it.', { hour: 16.5, view: WALL, nb: { visit: 'pair', spot: 'wall', sack: true, members: pair() }, ago: 22 }],
  ['A group along the wall, an older sibling minding them', 'Four with sacks along the longer low stretch, two a step back, the tall one behind.', { hour: 16.5, view: WIDE, nb: { visit: 'minding', spot: 'wide', sack: true, members: [{ costume: 'oldmask', name: 'Big', wear: .2, sib: 'tallmask' }, ...['ghost', 'skeleton', 'mummy', 'scarecrow', 'cat', 'robot'].map((c, i) => kid(c, { name: 'K' + i, wear: .1 }))] }, ago: 18 }],
  ['October 31: the whole family, about the place', 'All 15 and an older sibling: three at the wall with sacks; the rest on the road, on the wall, at the gate, chasing, crouched in the grass; the sibling minding them (the Parent comes in session C).', { hour: 17, view: [[-6.5, 9.0, 17.0], [-19.0, 0, 5.0]], nb: night(), ago: 400, len: 4800 }],
  ['October 31: the wall and the gate', 'A closer look along the south wall to the west gate: who is sat on the low stretch, who is peering in.', { hour: 17, view: [[-12.6, 3.2, 9.4], [-17.6, .6, 3.0]], nb: night(), ago: 400, len: 4800 }],
  ['October 31: the one by the tree', 'One stands at the lone tree to the west all night, facing the keep, perfectly still.', { hour: 17, view: [[-27.5, 2.6, 7.5], [-35.2, 1.0, 12.2]], nb: night(), ago: 400, len: 4800 }],
  ['Worn costumes: new to worn out', 'Wear 0, .4, .7 and 1 (patches past half); the pumpkin grin at its widest.', { hour: 15, view: WIDE, nb: { visit: 'group', spot: 'wide', sack: false, members: [kid('skeleton', { wear: 0 }), kid('scarecrow', { wear: .4 }), kid('witch', { wear: .7 }), kid('pumpkin', { wear: 1, grin: 1 })] }, ago: 60 }],
  ['The treat: food, eaten', 'Something drops into the sack; they look in; the food goes up to the mouth hole (wherever this costume has it) and is gone.', { hour: 16.5, view: [[-15.0, 1.9, 3.3], [-16.2, 1.2, 4.9]], nb: { visit: 'solo', spot: 'wall', sack: true, members: [kid('pumpkin', { grin: .6 })] }, ago: 40, choose: [3, 'treat', { treated: true, given: { kind: 'food', name: 'an apple' } }] }],
  ['The treat: handed back', 'They look in the sack, hold it out again, and leave your treat on the wall.', { hour: 16.5, view: [[-15.0, 1.9, 3.3], [-16.2, 1.0, 4.8]], nb: { visit: 'solo', spot: 'wall', sack: true, members: [kid('cat')] }, ago: 40, choose: [3, 'treat', { treated: true, given: null }] }],
  ['A gift left on the wall', 'After a good meeting one of them leaves something on the wall top (here: the cold candle).', { hour: 16.5, view: [[-15.1, 1.7, 3.4], [-16.2, .6, 4.6]], nb: { visit: 'pair', spot: 'wall', sack: false, members: pair() }, ago: 50, choose: [1, 'speak', { gift: 'a candle that burns cold' }] }],
  ['Warning sign: too still', 'They stop. No fidgeting, no breath, for twenty seconds.', { hour: 16.5, view: WIDE, nb: { visit: 'group', spot: 'wide', members: four(), tells: [tellAt('still')] }, ago: MID - 4, len: L }],
  ['Warning sign: laughing a beat late', 'They laugh at nothing (heads back, shaking, "ha ha" over them); one laughs on its own once the others have stopped.', { hour: 16.5, view: WIDE, nb: { visit: 'group', spot: 'wide', members: four(), tells: [tellAt('late')] }, ago: MID - 4, len: L }],
  ['Warning sign: the mask slips', 'An edge lifts on dark; a hand pushes it back.', { hour: 16.5, view: [[-15.0, 1.9, 3.3], [-16.2, 1.5, 4.9]], nb: { visit: 'solo', spot: 'wall', members: [kid('oldmask')], tells: [tellAt('slip', { who: 0 })] }, ago: MID - 4, len: L }],
  ['Warning sign: every head at once', 'All heads turn to the same point together (to you, unless "No tricks, please").', { hour: 16.5, view: WIDE, nb: { visit: 'group', spot: 'wide', members: four(), tells: [tellAt('unison')] }, ago: MID - 4, len: L }],
  ['Warning sign: the shadow', 'The ghost\'s shadow unfolds into the true shape for twenty seconds; the cat\'s stays a cat.', { hour: 15.5, view: [[-13.0, 4.5, 9.8], [-15.6, 0, 5.4]], seeing: 1, nb: { visit: 'pair', spot: 'wall', members: [kid('cat'), kid('ghost', { name: 'Hal' })], tells: [tellAt('shadow', { who: 1 })] }, ago: MID - 4, len: L }],
  ['Seeing 2 (or the lantern): true shadows always', 'Once he can see it, every shadow shows what is under the costume.', { hour: 15.5, view: [[-13.0, 4.5, 9.8], [-15.6, 0, 5.4]], seeing: 2, nb: { visit: 'pair', spot: 'wall', members: [kid('cat'), kid('ghost', { name: 'Hal' })] }, ago: 60 }],
  ['The knock at the west gate', 'The first one goes round to the gate and knocks in a rhythm; the other comes once it is on its way back.', { hour: 17, view: [[-22.0, 2.2, 4.2], [-18.0, .8, 1.6]], nb: { visit: 'pair', spot: 'wall', sack: true, members: pair(), beats: [{ beat: 'knock' }] }, ago: 18, len: L }],
  ['The call from below the mountain', 'Every head turns west at once, then they all go, quickly, mid-sentence.', { hour: 18, view: [[-13.4, 3.0, 1.0], [-17.0, 1.0, 5.8]], nb: { visit: 'group', spot: 'wide', sack: true, members: four(), beats: [{ beat: 'call', at: .5 }] }, ago: MID - 4, len: L }],
  ['Lights going down the mountain', 'After they go: two dozen or more warm lights coming slowly down the north-west face, where there is no path. About 30 s in, every one stops at once and hangs there; again a minute later.', { hour: 19.5, view: [[-4, 7, 16], [-98, 24, -78]], nb: { visit: 'solo', spot: 'wall', members: [kid('ghost')], ambient: 'lights' }, ago: L - 145, len: L }],
  ['Caught in their lie', 'Very still, then away backwards, one after another, still facing the keep.', { hour: 16.5, view: [[-13.2, 2.6, 2.0], [-17.5, 1.0, 5.8]], nb: { visit: 'pair', spot: 'wall', sack: true, members: pair() }, ago: 60, choose: [2, 'speak', { caught: true }] }],
  ['The turn, out at the lake', 'One goes still, flings its costume away, unfolds, rears up; then comes toward him slowly, never too near.', { hour: 16, view: [[20.6, 2.3, 21.2], [15.8, 1.1, 22.3]], where: 'lake', nb: { visit: 'out', spot: 'lake', stage: 3, members: [kid('scarecrow', { wear: .3 }), kid('mummy', { name: 'Hal', wear: .4 }), kid('bunny', { name: 'Wren' })], tells: [{ tell: 'still', who: null, at: .3 }], turn: { who: 1, at: .55 } }, ago: .55 * L - 5, len: L, choose: [0, 'speak', { turned: true }] }],
  ['The turn averted, at the lake', 'He sees through them: very still, then they back away the way they came.', { hour: 16, view: [[20.6, 2.3, 21.2], [15.8, 1.1, 22.3]], where: 'lake', nb: { visit: 'out', spot: 'lake', stage: 3, members: [kid('fish'), kid('ghost', { name: 'Hal' })], turn: { who: 1, at: .55 } }, ago: 60, len: L, choose: [2, 'drive_off', { averted: true }] }],
  ['Trick: the woodpile pulled down', 'Logs rolled out over the grass by the pile (fewer as the hours go: he stacks them back).', { hour: 13, view: [[-11.0, 4.6, 1.8], [-14.6, 0, -2.6]], ...trick('woodpile') }],
  ['Trick: the buckets', 'Every bucket upside down by the well, and one full of pinecones.', { hour: 13, view: [[-7.0, 4.5, 5.0], [-9.2, 0, 1.8]], ...trick('buckets') }],
  ['Trick: his name chalked on the gate', 'Spelled wrong, one letter backwards, on the gate\'s outside; it fades.', { hour: 13, view: [[-19.6, 1.0, .2], [-17.2, .65, .05]], ...trick('chalk') }],
  ['Trick: the gate tied shut', 'Orange costume string knotted from the gate to its post (cut when he opens it).', { hour: 13, view: [[-19.2, 1.2, 2.0], [-17.4, .7, .7]], ...trick('tied') }],
];
let timers = [];
const ALL_SCENES = () => [...PSCENES, ...SCENES];
export async function play(i) {
  timers.forEach(clearTimeout); timers = [];
  const [, , o] = ALL_SCENES()[i], k = K();
  k.setHour(o.hour);
  if (o.parent) { window.__nbSeeing = o.seeing ?? 4; await parentAt(o.nb, { len: o.len ?? 900, kind: o.kind, seeing: window.__nbSeeing }, o.parent, o.before ?? 3); }
  else if (o.trace) await k.setCreatures([], [o.trace]);
  else { window.__nbSeeing = o.seeing ?? 4; await visit(o.nb, { ago: o.ago ?? 60, len: o.len ?? 1800, where: o.where, seeing: window.__nbSeeing }); }
  if (o.choose) { const [after, choice, add] = o.choose; timers.push(setTimeout(() => choose(choice, add, -.5), after * 1000)); }
  k.view(...o.view);
}
export function panel() {
  if (document.getElementById('nbpanel')) return;
  const el = document.createElement('div'); el.id = 'nbpanel'; el.className = 'panel';
  el.style.cssText = 'position:fixed;left:12px;bottom:64px;z-index:6;max-width:min(440px,calc(100vw - 24px));padding:10px 12px;font-size:17px;line-height:1.2';
  el.innerHTML = `<div style="display:flex;gap:8px;align-items:center"><b style="flex:1;color:#f0e2c4">The Neighbours and their Parent (live)</b><button>Again</button></div>
    <select style="width:100%;margin-top:6px;font:inherit;font-size:16px;color:var(--ink);background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:2px 6px">${ALL_SCENES().map(([n], i) => `<option value="${i}">${n}</option>`).join('')}</select>
    <p style="margin:6px 0 0;color:var(--dim)"></p>`;
  document.body.append(el);
  const sel = el.querySelector('select'), note = el.querySelector('p'), go = () => { note.textContent = ALL_SCENES()[+sel.value][1]; play(+sel.value); sel.blur(); };
  sel.onchange = go; el.querySelector('button').onclick = go;
  for (const ev of ['pointerdown', 'keydown', 'wheel']) el.addEventListener(ev, e => e.stopPropagation());
  setTimeout(go, 1500);
}
