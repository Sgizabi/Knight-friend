async () => {
  window.change=lab.params.has('switch');
  window.size=Number(lab.params.get('sizeFactor')||1);
  const {BEASTS,AGED,ANIMALS}=roster;
  const base=now;
  const sites=[[-14,-15],[-9,-15],[-4,-15],[1,-15],[-14,-10],[-9,-10],[-4,-10]];
  const check=(v,msg)=>{if(!v)throw Error(msg)};
  const failures=[];
  const {THREE:T}=lab.creatureApi();
  const matrix=new T.Matrix4(), bounds=new T.Box3();
  function instances(root,boxes){
    root.traverseVisible(m=>{
      if(!m.isInstancedMesh)return;
      const g=m.geometry;
      if(!g.boundingBox)g.computeBoundingBox();
      for(let i=0;i<m.count;i++){
        m.getMatrixAt(i,matrix);
        bounds.copy(g.boundingBox).applyMatrix4(matrix.premultiply(m.matrixWorld));
        const {min:a,max:b}=bounds;
        if(b.y-a.y>.05)boxes.push([m,a.x,b.x,a.y,b.y,a.z,b.z]);
      }
    });
  }
  const test=async (kind,age='',form='',animal=false)=>{
    now=base;reseed();k.view([2.2,2.6,7.2],[0,.9,0]);
    const a={...visit(kind),variant:{size:window.size||1,age,kind:form},nature:'neutral'};
    if(animal)await k.setAnimals([kind]);else await k.setCreatures([a]);
    const root=animal?[...lab.animalMarks.values()][0]?.root:k.beingRoot(kind);
    check(root,kind);
    const hits=new Set(), counts=[];
    for(let t=0;t<180;t++){
      now=base+t*1000;k.advance(.999,.1);
      const boxes=scan(root).filter(b=>!b[0].isInstancedMesh);
      instances(root,boxes);
      if(t%30===0) counts.push(boxes.length);
      for(const [,x,X,y,Y,z,Z] of boxes){
        if(y>4.6||Y<-.1||z>-7||Z< -17)continue;
        for(const [i,[u,v]] of sites.entries())if(X>u-2.35&&x<u+2.35&&Z>v-1.95&&z<v+3)hits.add(i);
      }
      if(t===2 && window.change)k.setQuality('low');
      if(t===30 && window.change)k.setQuality('medium');
      if(t===60 && window.change)k.setQuality('high');
      if(t===25)k.view([27,8,22],[60,1,50]);
      if(t===50)k.view([-25,6,-9],[-9,0,0]);
    }
    now=base+3700000;
    if(animal)await lab.showAnimals();else await lab.showBeings();
    check(!root.parent,'departure '+kind);
    console.log(JSON.stringify([kind,age,form,counts,[...hits]]));
    check(![...hits].some(i=>i<3),'north bounds '+kind+'/'+age+'/'+form);
  };
  for(const [key,d] of Object.entries(BEASTS)){
    for(const [form] of d.variants||[['']])for(const age of AGED.includes(key)?['','young','old']:['']){
      try{await test(key,age,form)}catch(e){failures.push(e.message);console.log(key+' FAILED '+e.stack);await k.setCreatures([])}
    }
  }
  for(const key of Object.keys(ANIMALS))await test(key,'','',true);
  check(!failures.length,failures.join(', '));
}
