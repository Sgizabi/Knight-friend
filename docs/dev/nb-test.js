// For testing the Neighbours on the live keep page (keep.html?demo): in the console,
//   const T = await import('./dev/nb-test.js?v=' + Date.now());
//   await T.visit({ visit: 'pair', spot: 'wall', members: [...], ... }, { ago: 60 })   // a visit, started `ago` seconds back
//   T.measure()   // where each one is: feet to the ground, nearest the keep (z), height, the sack's lowest point
// The nb fields are as brain/neighbours.py writes them (see docs/dev/neighbours-book.md §9-10).
const K = () => window.__keep;
export const kid = (costume, o = {}) => ({ costume, name: o.name || 'Pip', wear: o.wear ?? .1, ...o });
export function visit(nb, o = {}) {
  const now = Date.now(), ago = (o.ago ?? 120) * 1000;
  const a = { id: o.id || 'nb-test-' + Math.random().toString(36).slice(2, 6), kind: 'neighbours', render: 'neighbours', nature: o.nature || 'gentle',
    start: new Date(now - ago).toISOString(), end: new Date(now - ago + (o.len ?? 1800) * 1000).toISOString(), variant: { kind: nb.visit },
    nb: { stage: 2, tells: [], ambient: null, beats: [], sack: false, ...nb }, ...(o.where ? { where: o.where } : {}), ...(o.extra || {}) };
  window.__nbLast = a;
  return K().setCreatures([a], o.traces || []);
}
// what he chose, and what they did, as the brain writes it back mid-visit (seconds from now: at)
export function choose(choice, nbAdd = {}, at = 0) {
  const a = window.__nbLast; a.chose = { choice, at: new Date(Date.now() + at * 1000).toISOString() }; a.met = true; Object.assign(a.nb, nbAdd);
  return K().setCreatures([a], []);
}
export function root() { return K().beingRoot(K().beingsHere[0]); }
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
