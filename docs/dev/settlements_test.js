async () => {
  const { scene, renderer, buildingZones, route, creatureApi, SPOTS } = lab;
  const { THREE: T, water, meshGround, onTick } = creatureApi();
  const check = (ok, msg) => { if (!ok) throw Error(msg); };
  const home = new T.Vector3(0, 0, 2);
  const routes = () => JSON.stringify(buildingZones.map(z => {
    const [x, y] = SPOTS[z.b.place].p, p = new T.Vector3(x, 0, y);
    return [z.front, route(home, p), route(p, home)];
  }));
  const original = routes();
  const base = ['village', 'hollow'].map(kind => ({kind, id:'place-' + kind + '-6', grown:1}));
  const marks = (beds, wear) => [
    ...['logbeds','reedbeds'].map(kind => ({kind, beds, id:kind + '-' + beds.join('')})),
    ...['landing','tunnel'].map(kind => ({kind, wear, id:kind + '-' + wear}))
  ];
  const roots = () => scene.children.filter(o => o.name.startsWith('land-'));
  const gl = renderer.getContext(), pixel = new Uint8Array(4);
  const measure = label => {
    const times = [];
    for (let i = -6; i < 30; i++) {
      k.view(i % 2 ? [13, 6, 12] : [-3, 10, 5], i % 2 ? [21, 0, 18] : [-6, 0, 11]);
      const start = performance.now();
      k.advance(1/60, 1/60); k.render();
      gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);
      if (i >= 0) times.push(performance.now() - start);
    }
    times.sort((a,b) => a-b);
    const r = renderer.info;
    return [label, times[15], times[28], r.render.calls, r.render.triangles, r.memory.geometries, r.memory.textures];
  };
  await k.setCreatures([], base);
  const ticks = onTick.length;
  k.setHour(12); k.play(.3);
  const baseline = measure('base');
  const rotation = [[3,2,1], [1,3,2], [2,1,3]];
  let maxTriangles = 0, depth = Infinity, mother = Infinity, rise = 0, duck = Infinity;
  for (let day = 1; day <= 365; day++) {
    const beds = day < 7 ? [] : day < 14 ? [1] : day < 21 ? [2,1] : rotation[Math.floor(day/7) % 3];
    const changes = marks(beds, Math.min(2,day)).filter(t => !t.beds || t.beds.length);
    if (day > 2) Object.assign(changes.find(t => t.kind === 'landing'), {wear:3,id:'landing-3'});
    const traces = base.concat(changes);
    await k.setCreatures([], traces);
    const current = roots();
    check(current.length === changes.length && onTick.length === ticks, 'growth or tick leak');
    await k.setCreatures([], traces);
    check(current.every((root,i) => root === roots()[i]), 'retry');
    if (day === 1 || day % 7 === 0) {
      check(routes() === original, 'route changed');
      let triangles = 0;
      for (const o of current) {
        const p = o.children[0].geometry.attributes.position;
        triangles += p.count / 3;
        for (let i = 0; i < p.count; i++) {
          const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
          check(Number.isFinite(x+y+z), 'nonfinite');
          if (o.name === 'land-reedbeds') {
            depth = Math.min(depth, Math.min(y,water) - meshGround(x,z));
            duck = Math.min(duck, 6.8 * (Math.hypot((x-27)/8.6, (z-23)/6.8) - 1));
          } else if (o.name === 'land-logbeds') {
            for (const [u,v] of [[-6.6,14.2],[-9.4,10.2],[-8.4,11.8]]) mother = Math.min(mother, Math.hypot(x-u,z-v));
          } else {
            rise = Math.max(rise, y-meshGround(x,z));
            if (day === 1 && o.name === 'land-tunnel') check(z > 9, 'short trail passed the road');
          }
        }
      }
      maxTriangles = Math.max(maxTriangles, triangles);
      k.render();
    }
  }
  const result = {doors:buildingZones.length, depth, duck, mother, rise, maxTriangles, baseline, after:measure('year')};
  console.log(JSON.stringify(result));
  check(depth > 0 && duck > .15 && mother > 3.9 && rise < .03, 'clearance ' + JSON.stringify(result));
  for (const regard of [-1, 0, 1]) {
    const pair = ['burrow4','tidekin3'].map(kind => ({...visit(kind), regard, start:new Date(now-65000).toISOString()}));
    await k.setCreatures(pair, base.concat(marks([3,2,1], 2)));
    k.play(.2); k.render();
    check(k.beingsHere.length === 2 && routes() === original, 'overlap');
  }
  await k.setCreatures([], base);
  check(!roots().length && onTick.length === ticks, 'cleanup');
  return result;
}
