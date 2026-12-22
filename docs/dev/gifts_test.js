// Offline fixture for grounds_check.py gifts. Fill every artwork and object slot.
() => {
  const {applyState, clickables, route, SPOTS, GATE_IN, GUEST_SEAT, DOOR_IN, creatureApi} = lab;
  const T = creatureApi().THREE;
  const check = (ok, message) => { if (!ok) throw Error(message); };
  const s = structuredClone(k.outside.state);
  s.gallery = [...s.gallery, ...s.gallery.slice(0, 3)];
  s.projects = Array(14).fill(s.projects[0]);
  s.writings = Array(6).fill(s.writings[0]);
  s.keep.objects = ['shelf', 'table', 'wall', 'floor'].flatMap((placement, i) =>
    Array([2, 4, 2, 8][i]).fill({placement, name: 'Full ' + placement, parts: [
      {shape:'box', size:[.5,.5,.5], pos:[0,0,0], rot:[0,0,0], color:'#875439'}]}));
  s.gifts = ['pebble'];
  const pieces = () => clickables.filter(m => m.userData.info.sub.startsWith('A gift the knight'));
  const update = display => {
    applyState({...s, display});
    lab.scene.updateMatrixWorld(true);
    check(pieces().length === Object.keys(display).length, 'extra or missing gift');
  };
  update({});
  const calls = () => { k.render(); return lab.renderer.info.render.calls; };
  const plain = calls();
  let extra = 0, gap = Infinity, pathGap = Infinity;
  const v = ([x,z]) => new T.Vector3(x,0,z);
  const places = ['fire','desk','window','bookshelf','workbench','bedroll','easel','courtyard','tower']
    .map(p => v(SPOTS[p].p)).concat([DOOR_IN, GUEST_SEAT, GATE_IN]);
  const routes = places.flatMap(a => places.flatMap(b => {
    const points = [a, ...route(a,b)];
    return points.slice(1).map((end, i) => new T.Line3(points[i],end));
  }));
  for (const item of ['book:sea','book:stars','book:birds','book:tools','oak','candle','feather','pebble']) {
    update({bookshelf:item, workbench:item});
    extra = Math.max(extra, calls() - plain);
    for (const m of pieces()) {
      const box = new T.Box3().setFromObject(m);
      for (const other of clickables.filter(o => o.userData.info.title.startsWith('Full '))) {
        const object = new T.Box3().setFromObject(other.parent.children[0], true);
        gap = Math.min(gap, Math.max(object.min.x-box.max.x, box.min.x-object.max.x,
          object.min.y-box.max.y, box.min.y-object.max.y, object.min.z-box.max.z, box.min.z-object.max.z));
      }
      for (const line of routes) {
        if (!line.distance()) continue;
        const at = line.closestPointToPoint(m.position,true,new T.Vector3());
        const radius = Math.hypot(box.max.x - m.position.x, box.max.z - m.position.z);
        pathGap = Math.min(pathGap, Math.hypot(m.position.x - at.x, m.position.z - at.z) - radius);
      }
    }
  }
  check(gap > 0 && pathGap > .5, 'object or path blocked');
  update({bookshelf:'pebble'});
  update({workbench:'pebble'});
  check(pieces()[0].userData.info.sub.endsWith('workbench'), 'move without pile change');
  update({});
  for (const r of Object.values(s.keep.repairs)) r.done = r.needed;
  update(innerWidth < 500 ? {bookshelf:'candle', workbench:'pebble'} : {bookshelf:'book:sea', workbench:'feather'});
  return {gap, pathGap, extra, buildings:s.keep.buildings.length};
}
