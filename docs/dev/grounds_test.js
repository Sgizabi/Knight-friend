async () => {
  const {scene, PLOTS, buildingZones, route, applyState, beings, creatureApi, params}=lab;
  const {survey, crosses}=roster, api=creatureApi(), T=api.THREE;
  const check=(ok,msg)=>{if(!ok) throw Error(msg)};
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const full=structuredClone(k.outside.state);
  const update=patch=>applyState({...k.outside.state,keep:{...full.keep,...patch}});
  const four=full.keep.buildings.slice(0,4);
  check(buildingZones.length===7,'crowded');
  const doors=()=>buildingZones.map(z=>z.front.toArray());
  const original=doors();
  update({buildings:four});
  check(same(doors(),original.slice(0,4)),'courtyard');
  const start=[-19,-10], goal=[-14,-10], obstacle=[-15,-13,-11,-9];
  check(same(survey(start,goal,[],[]),[goal]),'safe original');
  const detour=survey(start,goal,[],[obstacle]);
  check(same(detour.at(-1),[-16,-10]) && same(detour,survey(start,goal,[],[obstacle])),'stable tie');
  check(!survey(start,goal,[],[[-17.5,-10,-14,-6]]).length,'no site');
  check(!same(survey(start,goal,[goal],[]).at(-1),goal),'other arrival');
  check(!same(survey([10,12],[16.9,21.9],[],[]).at(-1),[16.9,21.9]),'shore');
  const around=survey(start,[-9,-10],[],[obstacle]);
  check(around.length>1 && same(around.at(-1),[-9,-10]),'approach');
  let prev=start;
  for(const p of around){check(!crosses(prev,p,obstacle,.85),'swept clearance');prev=p}
  const future={...visit('well'),start:new Date(now+5000).toISOString()};
  await k.setCreatures([visit('jester'),visit('glassy2'),future]);
  const j=k.beingRoot('jester'), st=j.userData.jest.st, scout=k.beingRoot('glassy2');
  check(!k.beingRoot('well'),'early');
  const saved=[st.x,st.z];
  [st.x,st.z]=PLOTS[4]; st.popTo=PLOTS[5];
  update({});
  check(buildingZones.length===5 && k.beingRoot('jester')===j,'occupied and pending');
  [st.x,st.z]=saved;st.popTo=null;
  now+=5000;await lab.showBeings();await lab.showBeings();
  check(k.beingsHere.length===3 && k.beingRoot('well') && k.beingRoot('glassy2')===scout,'delayed once');
  check(same(original,doors()),'recheck');
  const v=([x,z])=>new T.Vector3(x,0,z);
  for(const z of buildingZones.slice(4)){
    const p=v(lab.SPOTS[z.b.place].p), h=v([0,2]);
    const path=route(h,p);
    check(path.at(-2).equals(z.front) && route(p,h)[0].equals(z.front),'door');
    for(const other of buildingZones.slice(4)){
      if(other===z)continue;
      const steps=route(p,v(lab.SPOTS[other.b.place].p));
      check(steps[0].equals(z.front)&&steps.at(-2).equals(other.front),'lane');
    }
  }
  k.view([-9,2,9],[-9,1,6]);k.advance(12,.05);
  const title=document.title;
  Object.defineProperty(document,'hidden',{configurable:true,value:true});
  document.dispatchEvent(new Event('visibilitychange'));
  check(document.title!==title,'Jester away');
  delete document.hidden;document.dispatchEvent(new Event('visibilitychange'));
  check(document.title===title && j===k.beingRoot('jester'),'visibility');
  for(const q of ['low','medium','high']){
    k.setQuality(q);k.view([0,2,0],[0,1,-20]);k.advance(3,.05);
    k.view([-9,2,9],[-9,1,6]);k.advance(3,.05);
    check(j===k.beingRoot('jester') && scout===k.beingRoot('glassy2'),'quality');
  }
  await k.setCreatures([]);
  const outdoor={};
  for(const where of ['forest','lake']){
    const list=['listener','glassbeak','bloom'].map(kind=>({...visit(kind),where}));
    await k.setCreatures(list);
    const spots=()=>list.map(a=>beings.get(a.id).meeting);
    const first=spots();
    check(first.every(m=>m.safe),where+' habitat');
    for(let i=0;i<3;i++)for(const q of first.slice(i+1)){
      const p=first[i];check(Math.abs(p.x-q.x)>=p.w+q.w || Math.abs(p.z-q.z)>=p.d+q.d,where+' overlap');
    }
    await k.setCreatures([]);await k.setCreatures(list.reverse());
    check(same(first,spots().reverse()),where+' stable');
    outdoor[where]=first;
    await k.setCreatures([]);
  }
  // Sample moving solids, not just the original view targets.
  for (const where of ['forest','lake']) {
    const keys = ['warden','basilisk','glassbeak','ashwolves','listener',where==='lake'?'bellcrab':'thorn'];
    for (const key of keys) {
      const pair = [key,'bloom'].map(kind => ({...visit(kind),where,variant:{size:1.15,age:'old'}}));
      await k.setCreatures(pair);
      const models=pair.map(a=>beings.get(a.id));
      const [p,q]=models.map(b=>b.meeting);
      check(p.safe && q.safe, where+' '+key+' habitat '+JSON.stringify([p,q]));
      check(Math.abs(p.x-q.x)>=p.w+q.w || Math.abs(p.z-q.z)>=p.d+q.d,where+' '+key+' overlap');
      for(let i=0;i<240;i++){
        k.advance(.49,.1);
        for(const {root,meeting:m} of models)for(const [,x,X,,,z,Z] of scan(root)){
          check(x>=m.x-m.w&&X<=m.x+m.w&&z>=m.z-m.d&&Z<=m.z+m.d,
                where+' '+key+' bounds '+JSON.stringify({m,x,X,z,Z}));
        }
      }
      await k.setCreatures([]);
    }
  }
  const labels=new Set();
  for(let seed=41;seed<=58;seed++){
    labels.add(await k.passer(seed));
    const p=lab.passers.get('test-'+seed);
    k.advance(2,.1);check(p.root.visible,'arrival');
    k.advance(165,.1);check(p.done,'departure '+seed);
    p.remove(); lab.passers.delete('test-'+seed);
  }
  const get=name=>scene.getObjectsByProperty('name',name);
  const patina=Array.from({length:365},(_,i)=>({day:i+1,id:'well'}));
  for(const where of ['table','shelf','store','decline','shelf']){
    update({keepsake:{where,origin:'unique'}});
    const birds=get('keepsake');
    check(['table','shelf'].includes(where)?birds.length===1&&birds[0].userData.origin==='unique':!birds.length,where);
  }
  const objects=Array.from({length:4},()=>full.keep.objects.find(o=>o.placement==='shelf'));
  params.set('day','365');
  update({objects,keepsake:{where:'shelf'},patina});
  check(!get('keepsake').length && get('well-inlay')[0].children.length===22,'full, wet');
  params.set('day','366');
  update({patina:[...patina,...patina]});
  check(get('well-inlay').length===1 && get('well-inlay')[0].children.length===18,'retry, dry');
  const churn=[];
  for(let i=0;i<6;i++){
    await k.setCreatures([visit('bellcrab'),visit('well')]);k.advance(.5);k.render();
    await k.setCreatures([]);k.render();churn.push({...lab.renderer.info.memory});
  }
  check(churn.every(c => same(c,churn[0])),'renderer allocations');
  params.set('weather','rain');
  const motions=[];
  for (const level of ['low','high']) {
    k.setQuality(level);reseed();
    await k.setAnimals(['ducks','geese','herd','flock','fireflies']);
    const animals=[...lab.animalMarks.values()];
    const signature=[];
    for(let i=0;i<120;i++){
      lab.weatherTick(i*.1,.1);
      for (const animal of animals) animal.tick(i*.1,.1);
      if(i%20===0)for(const a of animals) signature.push(a.root.userData.focus());
    }
    motions.push(signature);
    await k.setAnimals([]);
  }
  check(same(...motions),'ambient clocks');
  // Simulate slow automatic windows and recovery with the very same visit.
  await k.setCreatures([visit('jester')]);
  const root=k.beingRoot('jester');
  k.setQuality('high');
  let t=performance.now()+5000;
  for(let i=0;i<120;i++)lab.watchSpeed(t+=100);
  check(k.quality==='low','auto downshift');
  for(let i=0;i<4000;i++)lab.watchSpeed(t+=10);
  check(k.quality==='high' && root===k.beingRoot('jester'),'auto recovery');
  await k.setCreatures([]);
  return {doors:original,outdoor,passers:[...labels],churn};
}
