// The second resident, on the page: his body, how he gets about, and his camp. Fetched only when he is shown.
// Built by studies/resident-site/build.py; change the parts there, not this file.
function longHook(THREE, scene) {
// Small faceted shapes shared by the watch and the wall. Units are metres, +Z faces the viewer.
const T = THREE, {sin, cos, PI, abs, min, max, sqrt, pow} = Math, tau = 2 * PI;
const V = (x=0,y=0,z=0) => new T.Vector3(x,y,z), up = V(0,1,0);
const clamp = (x,a=0,b=1) => min(b,max(a,x)), mix = (a,b,t) => a+(b-a)*t;
function ease(lo,hi,x) { const u=clamp((x-lo)/(hi-lo)); return u*u*(3-2*u); }
function random(seed) { return () => (seed = Math.imul(1664525,seed)+1013904223 >>> 0)/4294967296; }
function add(parent,obj,x=0,y=0,z=0) { parent.add(obj); obj.position.set(x,y,z); return obj; }
const group = (p,...pos) => add(p,new T.Group(),...pos);
function mesh(p,g,m,...pos) {
  const o=add(p,new T.Mesh(g,m),...pos);
  o.castShadow = o.receiveShadow = !m.transparent && !m.isMeshBasicMaterial;
  return o;
}
function surface(color,metalness=0,roughness=.83,extra={}) {
  return new T.MeshStandardMaterial({color,metalness,roughness,flatShading:true,side:T.DoubleSide,...extra});
}
const lit = color => new T.MeshBasicMaterial({color, toneMapped:false});
function oval(p,m,x,y,z,w,h=w,d=w,detail=1) {
  const o=mesh(p,new T.IcosahedronGeometry(1,detail),m,x,y,z);
  o.scale.set(w,h,d); return o;
}
function bar(p,m,a,b,r,r2=r,n=8) {
  const o=mesh(p,new T.CylinderGeometry(r2,r,1,n),m);
  return link(o,a,b);
}
function link(o,a,b) {
  o.position.lerpVectors(a,b,.5);
  o.scale.y=a.distanceTo(b);
  o.quaternion.setFromUnitVectors(up,b.clone().sub(a).normalize());
  return o;
}
function cord(p,m,pts,r,closed=false,segments=pts.length*2,n=5) {
  return mesh(p,new T.TubeGeometry(new T.CatmullRomCurve3(pts,closed),segments,r,n,closed),m);
}
function ring(p,m,y,r,w,n=32) {
  const o=mesh(p,new T.TorusGeometry(r,w,6,n),m,0,y,0); o.rotation.x=PI/2; return o;
}
// Rows [height, horizontal radius, depth radius, depth offset, horizontal offset].
// Tailor each vertex in place, allowing cutaway fronts, bias seams and hems.
function loft(p,m,rows,n=24,shape=null,open=0) {
  const pos=[],idx=[],uv=[];
  for(let j=0;j<rows.length;j++) {
    const [y,rx,rz=rx,z=0,x=0]=rows[j];
    for(let i=0;i<=n;i++) {
      const a=open+(tau-2*open)*i/n;
      const v=V(x+rx*sin(a),y,z+rz*cos(a));
      if(shape)shape(v,a,j,i);
      pos.push(...v.toArray());uv.push(i/n,j/(rows.length-1));
      const k=j*(n+1)+i;
      if(i&&j)idx.push(k-n-2,k-n-1,k, k-n-2,k,k-1);
    }
  }
  const geo=new T.BufferGeometry();
  geo.setAttribute('position',new T.Float32BufferAttribute(pos,3));
  geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2));
  geo.setIndex(idx);geo.computeVertexNormals();
  return mesh(p,geo,m);
}
function edge(o,j,count) {
  const pos=o.geometry.attributes.position, start=j*(count+1);
  return Array.from({length:count+1},(_,i)=>V().fromBufferAttribute(pos,start+i));
}
function glowMap() {
  const size=128, pixels=new Uint8Array(size*size*4);
  for(let i=0;i<size*size;i++){
    const d=Math.hypot((i%size)-63.5,Math.floor(i/size)-63.5)/64;
    pixels.set([255,255,255,255*pow(max(0,1-d),2.8)],4*i);
  }
  const t=new T.DataTexture(pixels,size,size);
  t.magFilter=t.minFilter=T.LinearFilter; t.needsUpdate=true;return t;
}
const glowTex=glowMap();
function aura(p,color,diameter,alpha,x=0,y=0,z=0) {
  const m=new T.SpriteMaterial({map:glowTex,color,transparent:true,opacity:alpha,blending:T.AdditiveBlending,depthWrite:false,fog:false});
  const o=add(p,new T.Sprite(m),x,y,z);o.scale.setScalar(diameter);return o;
}

// Shapes for the studies. Parts within a joint share one vertex-coloured mesh.
const cache=new Map(), sides=[-1,1];
function paint(hex) {
  if (!cache.has(hex)) cache.set(hex,surface(hex));
  return cache.get(hex);
}
function bake(p) {
  const pos=[],col=[];
  for (const o of p.children.slice()) {
    if (!o.isMesh || o.material.userData.separate) continue;
    o.updateMatrix();
    const g=o.geometry.index?o.geometry.toNonIndexed():o.geometry;
    g.applyMatrix4(o.matrix);
    for(const v of g.attributes.position.array)pos.push(v);
    const c=o.material.color;
    for(let i=0;i<g.attributes.position.count;i++)col.push(c.r,c.g,c.b);
    p.remove(o);
    g.dispose();o.geometry.dispose();
  }
  if (!pos.length)return;
  const g=new T.BufferGeometry();
  g.setAttribute('position',new T.Float32BufferAttribute(pos,3));
  g.setAttribute('color',new T.Float32BufferAttribute(col,3));g.computeVertexNormals();
  mesh(p,g,surface(0xffffff,.09,.78,{vertexColors:true}));
}
function panel(p,c,points,idx) {
  const g=new T.BufferGeometry();
  g.setAttribute('position',new T.Float32BufferAttribute(points.flat(),3));
  g.setIndex(idx);g.computeVertexNormals();
  return mesh(p,g,paint(c));
}
function tube(p,c,pts,r,n=5) {
  for(let i=1;i<pts.length;i++)bar(p,paint(c),V(...pts[i-1]),V(...pts[i]),r[i-1]??r,r[i]??r,n);
}
// A forged blade, with separate bevel, spine and sharpened edge along the curve.
function blade(p,rows,old=false,black=false) {
  const colors=black?[0x404454,0x202332,0x99a1a9]:old?[0x693623,0x8e6954,0xf0cd99]:[0x35393c,0x748088,0xe2e9eb];
  for(const s of sides)for(let j=0;j<3;j++){
    const points=[],idx=[];
    rows.forEach(([x,y,dx,dy],i)=>{
      for(let k=j;k<=j+1;k++){
        const f=[0,.14,.84,1][k];
        points.push([x+dx*f,y+dy*f,s*[.008,.016,.007,.001][k]]);
      }
      const a=i*2;
      if(i)idx.push(a-2,a-1,a,a,a-1,a+1);
    });
    panel(p,colors[j],points,idx);
  }
  const edge=rows.flatMap(([x,y])=>[[x,y,.008],[x,y,-.008]]);
  panel(p,0x45474a,edge,rows.slice(1).flatMap((_,i)=>{let k=2*i;return [k,k+1,k+2,k+2,k+1,k+3]}));
}
function hand(p,c,size) {
  const g=group(p);g.scale.setScalar(size);
  oval(g,paint(c),.052,0,-.009,.029,.066,.039);
  for(let i=0;i<4;i++){
    const y=.04-i*.027;
    tube(g,c,[[.05,y,.006],[.025,y,.038],[-.018,y,.039],[-.037,y,.014]],[.015,.014,.012,.01]);
  }
  tube(g,c,[[.043,.043,-.036],[-.016,.048,-.044],[-.038,.016,-.014]],[.019,.017,.012]);
  bake(g);return g;
}

// The long hook, study 02. Original cut, cowl, folded mantle and forged hook.
function draped(a) {
  const {body,head}=a;
  const wool=0x12141e,fold=0x202431;
  const shoulder=1.545;
  const cut=.884;
  const rows=[
    [.007,.369,.283,-.042],[.084,.365,.284,-.039],[.212,.351,.28,-.026],
    [.475,.318,.254,-.014],[.74,.283,.231],[.91,.254,.208],
    [1.045,.227,.183],[1.162,.237,.198],[shoulder-.157,.271,.184],
    [shoulder-.06,.295,.165],[shoulder,.239,.127],[shoulder+.063,.127,.12],[shoulder+.08,0,0]
  ];
  const robe=loft(body,surface(wool),rows,88,(p,u,j)=>{
    const skirt=clamp(1.15-p.y),f=sin(13*u+.66*p.y+sin(u*3))*.078+
      .041*sin(21*u-p.y*2)+.061*cos(7*u+p.y*1.5)+.031*sin(36*u);
    p.x*=cut*(1+f);p.z*=1+.94*f;
    if(j<2)p.y+=(1+sin(u*7)+.39*(1+cos(17*u)))*.009;
    if(j>3)p.y+=.027*cos(3*u+j*.62)+.016*sin(u*6-.3*j);
    p.z-=skirt*max(0,-cos(u))*(.173);
  });
  robe.material.userData.separate=true;
  const attr=robe.geometry.attributes.position,rest=attr.array.slice();
  // Deep folds from the crown over the nape fall to different lengths on each side.
  head.position.set(0,shoulder-.066,.035);
  const mantle=loft(body,paint(wool),[
    [shoulder-.246,.36,.25,-.021],[shoulder-.131,.346,.22],
    [shoulder+.012,.27,.195],[shoulder+.153,.201,.164],[shoulder+.223,.157,.127]
  ],54,(v,u,j)=>{
    const f=.073*sin(11*u+j*.39)+.031*cos(19*u);
    v.x*=(1+f)*(1.09);v.z*=1+f;
    const front=max(0,cos(u));
    v.z+=(.091-.086*(1-j/4))*front;
    if(!j)v.y-=(.19)*front**2+.039*cos(3*u+.62)+.018*sin(8*u);
    if(j===1)v.y-=.066*front;
  },.293);
  for(const k of [0,54])tube(body,fold,[0,1,2,3,4].map(j=>edge(mantle,j,54)[k].toArray()),.005,4);
  drapedHood(a,wool,fold);
  a.robe=robe;
  a.cloth=tailor(robe,rest);
  a.pole=group(a.root);
  hookedTool(a.pole);
  bake(a.pole);
  for(const s of sides)a.arms.push(makeArm(a,s,wool,fold));
  bake(body);
}
function drapedHood(a,wool,fold) {
  const h=group(a.head,0,.233,.036);
  const width=.128,height=.209;
  // Opening, rolled lip, crown and back. Lower edges flare over the shoulders.
  const rings=[[.84,.91,.093,0],[.975,1,.224,0],[1.016,1.023,.226,0],
    [1.18,1.192,.147,.023],[1.38,1.31,.034,.039],[1.47,1.24,-.084,.033],
    [1.36,1.11,-.177,.01],[.81,.74,-.243,-.01],[0,0,-.27,-.03]];
  let previous;
  const n=52;
  rings.forEach(([w,l,z,y],j)=>{
    const row=[];
    for(let i=0;i<=n;i++){
      const u=tau*i/n,f=cos(u),lower=max(0,-f),ridge=max(0,f)**6;
      const crease=(.034*sin(10*u+j*.43)+.034*cos(15*u+j*.16))*(1-.62*ridge);
      row.push([width*w*sin(u)*(1+crease-.19*f)+.017*ridge,
        y+height*l*(f+.29*min(0,f)+.044*sin(7*u+j*.3)+(.133)*ridge)-lower*.102*min(1,j/4),
        z+.062*f+.016*sin(u*8+.46*j)-lower*.055]);
    }
    if(previous)for(let k=1;k<=n;k++)
      panel(h,j===1?0x090910:j===2?fold:wool,[previous[k-1],previous[k],row[k],row[k-1]],[0,1,2,0,2,3]);
    previous=row;
  });
  const voidMaterial=lit(0x010105);voidMaterial.userData.separate=true;voidMaterial.fog=false;
  oval(h,voidMaterial,0,-.014,.057,width*1.035,height*1.143,.131,3);
  bake(h);
}
function hookedTool(p) {
  const h=.963;
  tube(p,0x26272d,[[0,-1.18,0],[0,h+.075,0]],[.02,.024],10);
  for(const y of [-1.16,h-.051,h+.047])tube(p,0x50525e,[[0,y-.022,0],[0,y+.022,0]],.03,10);
  const ironwork=group(p,0,h,0);
  const rows=[[.04,.018,0,-.074],[-.089,.024,0,-.083],[-.179,.035,0,-.069],[-.226,.052,0,-.091],
    [-.239,.094,0,-.164],[-.282,.081,0,-.194],[-.306,.079,0,-.267],[-.377,.067,0,-.207],
    [-.51,.023,.019,-.158],[-.671,-.047,.033,-.113],[-.849,-.167,.042,-.087],
    [-.989,-.31,.038,-.047],[-1.09,-.453,.027,-.023],[-1.157,-.588,0,0]];
  blade(ironwork,rows,false,true);
  oval(ironwork,paint(0x343441),0,.056,0,.047,.075,.043,0);
  bake(ironwork);
}

let clock=0;
function phaseAt(t,rate){return clock*rate}
// Metres in the root frame. Hip is the pivot for bowing and reclining.
// With weight on the ground the back of each ring flattens while the
// front travels over the folded knees. The first three rings pool in folds.
function tailor(robe,rest){
  const attr=robe.geometry.attributes.position, point=V(), inverse=new T.Matrix4();
  const hem=[[.53,.58,.10,.004,0],[.46,.524,.105,.029,.03],
    [.424,.50,.115,.061,.11],[.369,.455,.117,.13,.161],[.314,.38,.105,.188,.152],
    [.269,.279,.048,.217,.123]];
  const rows=[];
  for(let i=0;i<6*89;i++){
    const j=Math.floor(i/89),u=tau*(i%89)/88, c=cos(u), front=max(0,c);
    const [w,d,z,y,rise]=hem[j], ridge=sin(13*u+.43*j+sin(3*u))+.44*cos(7*u-j*.6);
    rows.push(V(w*sin(u)*(1+.085*ridge),y+.013*(1+ridge*.65)*(j?1:.28)+rise*front,
      z+d*c*(1+.059*ridge)));
  }
  robe.frustumCulled=false;
  return function(t,m,down,sleep,body){
    body.updateMatrix();inverse.copy(body.matrix).invert();
    for(let i=0;i<attr.count;i++){
      const j=i*3,x=rest[j],y=rest[j+1],z=rest[j+2],f=clamp(1-y/.97)**2;
      const wave=sin(phaseAt(t,3.2)+8*x+4*z-3*y);
      point.set(x+f*(.008+.032*m)*wave,y+f*m*(.07*max(0,-z)+.009*wave),
        z+f*(.009*wave-m*(.092+.064*cos(t*2.9+3*z)))).applyMatrix4(body.matrix);
      if(i<rows.length){
        const row=Math.floor(i/89),target=rows[i];
        // Retain loft throughout the landing. Raised folds settle last.
        const weight=down*(1+(1-down)*.65);
        point.x=mix(point.x,target.x,weight);
        point.y=mix(point.y,target.y+sleep*max(0,row-2)*.019,down);
        point.z=mix(point.z,target.z+sleep*max(0,row-1)*.016,weight);
        // As he lies down the train spreads beneath his back.
        const back=max(0,-cos(tau*(i%89)/88));
        point.z-=sleep**2*back*[.82,.83,.79,.67,.43,.17][row];
        point.x*=1+sleep*.29*back;
        point.y=mix(point.y,[.004,.023,.067,.112,.145,.165][row],back*sleep);
        if(row<3)point.y+=down*(1-down)*(.19+.058*wave);
      }
      if(i>=rows.length)point.y-=sleep*.125*ease(-.045,-.155,z);
      point.y=max(.003,point.y);
      point.applyMatrix4(inverse);
      attr.setXYZ(i,point.x,point.y,point.z);
    }
    attr.needsUpdate=true;robe.geometry.computeVertexNormals();
  };
}

// Each hand has matching grip, release and resting poses. Knuckles uncurl just
// before the shaft comes to rest. The cuff ends behind the wrist.
function makeArm(a,s,wool,fold){
  const palm=group(a.root),fingers=hand(palm,0xe3d6bd,1.08);
  fingers.scale.x*=s;
  const geo=fingers.children[0].geometry;
  const open=geo.attributes.position.clone(),spread=open.clone();
  for(let i=0;i<open.count;i++){
    const x=open.getX(i),z=open.getZ(i);
    const curl=ease(.04,-.034,x),y=open.getY(i);
    // Splay around the handle first. The thumb opens on its own side.
    const thumb=i>=open.count-120;
    const digit=clamp(Math.floor((i-240)/180),0,3);
    const width=[.043,.068,.071,.052][digit];
    spread.setXYZ(i,x,y,z+(thumb?-.05:.041)*ease(.032,-.02,x));
    open.setXYZ(i,x-(thumb?.006:width)*curl,y*(1+.24*curl),
      thumb?z+.004*curl:z*(1-.5*curl)-.008*curl);
  }
  const relaxed=open.clone();
  for(let i=0;i<relaxed.count;i++){
    const x=open.getX(i);
    const thumb=i>=relaxed.count-120;
    const finger=clamp(Math.floor((i-240)/180),0,3);
    const bend=(s<0?[.012,.017,.012,.009]:[.027,.034,.023,.021])[finger];
    relaxed.setZ(i,open.getZ(i)+(thumb?(s<0?-.006:.004):-bend)*ease(.035,-.066,x));
  }
  geo.morphAttributes.position=[spread,open,relaxed];fingers.children[0].updateMorphTargets();
  const rings=[[0,.092],[.22,.095],[.48,.097],[.84,.092],[1,.092],[1.15,.089],
    [1.45,.078],[1.72,.064],[1.82,.062],[1.86,.061],[1.87,.041],[2,.033]];
  const n=18, sleeve=loft(a.root,surface(wool),rings,n);
  const g=sleeve.geometry,step=n*6;
  g.clearGroups();
  g.addGroup(0,step*8,0);g.addGroup(step*8,step,1);g.addGroup(step*9,step*2,2);
  sleeve.material=[paint(wool),paint(fold),paint(0x101016)];
  sleeve.frustumCulled=false;
  const shoulder=V(),elbow=V(),wrist=V(),axis=V(),bend=V(),along=V(),right=V(),normal=V(),centre=V();
  const upper=.36,lower=.362;
  const trig=rings.map(([u,r])=>Array.from({length:n+1},(_,i)=>{
    const angle=i*tau/n, radius=r*(1+.089*sin(angle*7+u*1.5)+.051*cos(16*u+angle*2));
    return [radius*cos(angle),radius*sin(angle)];
  }));
  function solve(a,down,sleep,release,openHand,target=null){
    shoulder.set(s*.233,1.529,.005).applyMatrix4(a.body.matrix);
    fingers.children[0].morphTargetInfluences[0]=release-openHand;
    fingers.children[0].morphTargetInfluences[1]=openHand-sleep;
    fingers.children[0].morphTargetInfluences[2]=sleep;
    wrist.set(s*.061,0,-.015).applyQuaternion(palm.quaternion).add(palm.position);
    if(target)wrist.copy(target);
    axis.subVectors(wrist,shoulder);
    const d=axis.length(),len=min(d,upper+lower-.0001);
    axis.normalize();
    bend.set(s*(.54+.77*down-.30*sleep),-.94,-.55).applyQuaternion(a.body.quaternion);
    bend.addScaledVector(axis,-bend.dot(axis)).normalize();
    const proj=(upper**2-lower**2+len**2)/(2*len);
    elbow.copy(shoulder).addScaledVector(axis,proj).addScaledVector(bend,sqrt(max(0,upper**2-proj**2)));
    const pos=g.attributes.position;
    right.crossVectors(axis,bend).normalize();
    for(let j=0;j<rings.length;j++){
      const [u]=rings[j];
      if(u<1)centre.lerpVectors(shoulder,elbow,u);else centre.lerpVectors(elbow,wrist,u-1);
      along.subVectors(elbow,shoulder).normalize().lerp(normal.subVectors(wrist,elbow).normalize(),ease(.77,1.23,u)).normalize();
      normal.crossVectors(along,right).normalize();
      const sag=.035*sin(PI*u*.5)**2-sleep*.043*ease(1.1,1.7,u)*ease(2,1.83,u);
      for(let i=0;i<=n;i++){
        const [x,z]=trig[j][i];
        pos.setXYZ(j*(n+1)+i,centre.x+x*right.x+z*normal.x,centre.y+x*right.y+z*normal.y-sag,centre.z+x*right.z+z*normal.z);
      }
    }
    pos.needsUpdate=true;g.computeVertexNormals();
  }
  return {s,palm,shoulder,elbow,wrist,sleeve,solve,along:s<0?.233:-.188};
}
const actor={root:group(scene),arms:[]};
actor.body=group(actor.root);actor.head=group(actor.body);
draped(actor);
// Only the outer cloth yields where the back and the hood meet the floor.
actor.soft=[];
actor.body.traverse(o=>{
  if(!o.isMesh||o===actor.robe||o.material.isMeshBasicMaterial)return;
  const p=o.geometry.attributes.position,rest=p.array.slice(),v=V(),inv=new T.Matrix4(),rel=new T.Matrix4();
  let changed=false;
  actor.soft.push(sleep=>{
    if(!sleep&&!changed)return;
    changed=sleep>0;
    o.updateWorldMatrix(true,false);rel.copy(actor.root.matrixWorld).invert().multiply(o.matrixWorld);inv.copy(rel).invert();
    for(let i=0;i<p.count;i++){
      v.fromArray(rest,i*3).applyMatrix4(rel);
      v.y=max(v.y,.003);v.applyMatrix4(inv);p.setXYZ(i,v.x,v.y,v.z);
    }
    p.needsUpdate=true;o.geometry.computeVertexNormals();
  });
});

// q: how much he is moving (m), how far he floats (hover), where he is between standing and lying (u), looking about
// (gaze, look), turning his head (turn), and his hands on their way to something he is about to hold (tuck, to)
function settle(a,q){
  a.pole.visible=true;
  for(const arm of a.arms)arm.palm.visible=true;
  const t=clock,m=q.m;
  const u=q.u,down=ease(8.4,10.8,u),place=ease(9.1,11.61,u);
  const bow=ease(9.48,11.08,u)*ease(13.4,11.8,u),lap=ease(11.6,13.37,u);
  const release=ease(11.26,11.71,u),sleep=ease(15.2,17.83,u);
  const rate=2.72,wave=sin(phaseAt(t,rate))+.22*sin(phaseAt(t,rate*1.93));
  const gaze=q.gaze;
  const hover=q.hover*(.112+.015*wave);
  const tilt=m*(.086+.012*sin(t*rate-.71));
  const breath=.009*sin(phaseAt(t,1.83));
  const {body,head,pole}=a;
  body.rotation.set(mix(tilt+down*(.168+.65*bow)+breath,-1.583+breath*.37,sleep),
    .023*sin(phaseAt(t,1.43))*(1-down),.01*m*sin(t*2));
  body.position.set(0,mix(.91+hover,.206-.003*sleep,down),-.055*down)
      .sub(V(0,.91,0).applyQuaternion(body.quaternion));
  body.updateMatrix();
  head.rotation.set(.07+.016*sin(phaseAt(t,1.67))-tilt*.61+.19*down-.21*bow-.218*sleep,
    -.086+.087*sin(phaseAt(t,1.04))-.41*sleep,.019*sin(phaseAt(t,1.251))+.08*sleep);
  head.rotation.y+=gaze*q.look+q.turn;
  head.rotation.x-=gaze*.18;
  a.cloth(t,m,down,sleep,body);
  for(const settle of a.soft)settle(sleep);
  // Rotate the hook away from the hem before the shaft touches the stones.
  const carried=V(.113,1.207,.451).applyMatrix4(body.matrix);
  const roll=ease(8.22,10.56,u);
  pole.position.set(mix(carried.x,.019,roll),mix(carried.y+.429*bow,.038,place)+.023*bow*(1-ease(11.43,11.64,u)),
    mix(carried.z,.797,ease(9.35,10.9,u)));
  pole.rotation.set((tilt*.49+.018*sin(phaseAt(t,2.3)))*(1-roll),
    .024*sin(phaseAt(t,1.62)+.4)*(1-roll)+PI/2*roll,mix(.575+.014*sin(phaseAt(t,1.92)),PI/2,roll),'ZXY');
  pole.updateMatrix();
  for(const arm of a.arms){
    const {s,palm}=arm;
    palm.position.set(0,arm.along,0).applyMatrix4(pole.matrix);
    palm.position.lerp(V(s*.188,.424,.403),lap);
    palm.position.y+=.139*ease(11.36,11.85,u)*(1-lap)+.135*sin(PI*lap);
    palm.position.lerp(V(s*.148,s<0?1.007:.949,s<0?.196:.201).applyMatrix4(body.matrix),sleep);
    palm.position.y+=.095*sin(sleep*PI);
    palm.quaternion.copy(pole.quaternion);
    palm.rotateY(s*.66 - PI/2*roll + (s<0?-2.48:-.66)*ease(8.3,10.42,u));
    const rest=new T.Quaternion().setFromEuler(new T.Euler(-.99,0,1.49*s));
    palm.quaternion.slerp(rest,lap);
    if(q.tuck){palm.position.lerp(q.to[s<0?0:1].p,q.tuck);palm.position.z+=.07*sin(PI*q.tuck);palm.quaternion.slerp(q.to[s<0?0:1].q,q.tuck);palm.scale.setScalar(1+(q.to[s<0?0:1].s-1)*ease(.7,1,q.tuck))}
    const folded=body.quaternion.clone().multiply(new T.Quaternion().setFromEuler(new T.Euler(.16,.08*s,-.25*s)));
    palm.quaternion.slerp(folded,sleep);
    arm.solve(a,down,sleep,release*(1-q.tuck*q.grip),ease(11.69,12.35,u)*(1-q.tuck*q.grip));
  }
}

let waterAt=-.157;      // how far the lake lies below the ground he sits on
const SAT={m:0,u:14.4,hover:0,gaze:0,look:0,turn:0,tuck:0,grip:0},held=new T.Quaternion();
// What he holds, on its way out from under his robe (or up from the ground): its size, its place, how far along
const lift={s:1,p:V(),k:1};
// Independent, seekable studies. +Z is forward. Tools and the hands that
// operate them share a frame, with the original arms solved to each wrist.
const skin=0xe3d6bd,oak=0x855531,gold=0xc79555,paper=0xe5cc9c,ink=0x453933;
function block(g,c,x,y,z,w,h,d){
  return mesh(g,new T.BoxGeometry(w,h,d),paint(c),x,y,z);
}
function localPoint(g,x,y,z){
  g.updateMatrix();
  return V(x,y,z).applyMatrix4(g.matrix);
}
function seated(a,t,duration,look,tilt){
  const wave=tau*t/duration;
  // Hold the settled pose while the head and shoulders follow the work.
  const base=19.4+.48*sin(wave*2);
  settle(a,{...SAT,turn:0});
  held.copy(a.head.quaternion);
  for(const arm of a.arms)arm.palm.visible=false;
  a.head.rotation.set(tilt,look,.025*sin(wave*2));
  a.head.quaternion.slerp(held,1-lift.k);
  a.body.rotation.x+=.014*sin(wave*2-.6)*lift.k;
  a.body.position.set(0,.206,-.055).sub(V(0,.91,0).applyQuaternion(a.body.quaternion));
  a.body.updateMatrix();
  a.cloth(base,0,1,0,a.body);
}
function reach(a,s,point){
  const arm=a.arms[s<0?0:1];
  arm.solve(a,1,0,1,1,point.clone().multiplyScalar(lift.s).add(lift.p));
}
function hold(a,s,frame,d,roll){
  const arm=a.arms[s<0?0:1], palm=arm.palm;
  palm.visible=true;
  palm.position.copy(localPoint(frame,0,d,0)).multiplyScalar(lift.s).add(lift.p);palm.scale.setScalar(lift.s);
  palm.quaternion.copy(frame.quaternion);
  palm.rotateY(roll);
  arm.solve(a,1,0,0,0);
}
function digit(g,points,size=1){
  tube(g,skin,points,[.014,.012,.010,.008].map(x=>x*size),7);
  for(let i=1;i<points.length;i++)oval(g,paint(skin),...points[i],(.014-i*.0016)*size,undefined,undefined,0);
}
function marginHand(parent,s){
  const g=group(parent);
  g.userData.hand=true;
  g.scale.x=s;
  oval(g,paint(skin),.034,-.017,0,.031,.041,.059);
  for(let i=0;i<4;i++){
    const z=(1.5-i)*.025;
    digit(g,[[.043,-.024,z],[.009,-.047,z],[-.025,-.048,z*1.06],[-[.055,.072,.068,.05][i],-.04,z*1.17]]);
  }
  digit(g,[[.045,.004,.025],[.021,.026,.039],[-.009,.026,.053],[-.042,.012,.063]],1.19);
  bake(g);return g;
}
function pencilHand(parent){
  const g=group(parent);
  g.userData.hand=true;
  // Tip is the origin, so the lead always follows the line being made.
  const wood=0xeec284;
  tube(g,0x332723,[[0,0,0],[-.003,.006,-.002]],[.001,.0025]);
  tube(g,wood,[[-.003,.006,-.002],[-.009,.018,-.006]],[.0025,.0065],6);
  tube(g,0xb65c27,[[-.009,.018,-.006],[-.1,.2,-.067]],.0065,6);
  tube(g,gold,[[-.091,.182,-.061],[-.096,.192,-.064]],.007,8);
  oval(g,paint(skin),-.101,.062,-.04,.057,.034,.043);
  digit(g,[[-.1,.073,-.01],[-.067,.103,.007],[-.04,.087,.002],[-.025,.053,.001]]);
  digit(g,[[-.105,.053,-.01],[-.069,.048,-.001],[-.045,.034,-.014],[-.029,.028,-.015]]);
  digit(g,[[-.112,.046,-.032],[-.072,.026,-.034],[-.048,.018,-.043],[-.055,.012,-.055]]);
  digit(g,[[-.114,.049,-.052],[-.088,.021,-.063],[-.069,.012,-.071]],.88);
  digit(g,[[-.092,.071,-.064],[-.058,.079,-.061],[-.029,.064,-.042],[-.014,.047,-.033]],1.17);
  bake(g);return g;
}
function pages(root,read){
  const g=group(root),w=.202,h=.142,cover=read?0x255358:0x83412a;
  for(const s of sides){
    block(g,cover,s*w/2,-.023,0,w+.012,.009,h*2+.017);
    block(g,paper,s*w/2,-.009,0,w-.003,.018,h*2);
    for(let j=1;j<5;j++)block(g,0xb8a179,s*w/2,-j*.003,-h-.0002,w-.003,.0007,.0006);
    block(g,gold,s*(w-.013),-.028,0,.003,.001,h*2-.012);
    for(const end of sides)block(g,gold,s*w/2,-.028,end*(h-.017),w-.026,.001,.003);
    if(read||s===1)for(let row=0;row<14;row++){
      const width=(row%5===4?.098:.151)+.009*sin(13*row);
      block(g,row===0?0xa1492d:ink,s*w/2,.0003,.109-.016*row,width,.0005,row===0?.006:.002);
    }
  }
  tube(g,cover,[[0,-.015,-h-.01],[0,-.015,h+.01]],.015,10);
  block(g,0x993525,.023,-.009,-h-.032,.016,.002,.075);
  bake(g);
  return g;
}
// Make the path itself the mark. Each small segment appears as the
// pencil reaches it, with a lift between strokes and at the end of a line.
function marks(g,drawing){
  const lines=[];
  if(drawing){
    lines.push([[.025,-.007],[.053,.019],[.068,.014],[.1,.06],[.111,.047],[.121,.05],[.15,.019],[.172,.028],[.185,.012]]);
    for(const [x,z,h] of [[.055,-.049,.064],[.079,-.066,.093],[.147,-.057,.052]]){
      lines.push([[x,z],[x,z+h]]);
      for(let i=0;i<4;i++){
        const y=z+h*(.9-.17*i),w=h*(.089+.05*i);
        lines.push([[x-w,y-.016],[x,y],[x+w,y-.016]]);
      }
    }
    lines.push(Array.from({length:27},(_,i)=>[.152+.018*cos(i*tau/26),.079+.018*sin(i*tau/26)]));
    for(let i=0;i<4;i++)lines.push([[.034+.008*i,-.073-i*.009],[.089,-.071-i*.009],[.17-.014*i,-.073-i*.009]]);
  }else{
    for(let i=0;i<6;i++)for(let j=0;j<3;j++){
      const x=.029+.051*j,z=.081-i*.031;
      lines.push(Array.from({length:20},(_,k)=>[x+.0021*k-.0013*sin(k*2),z+.004*sin(4*i+k*1.6)+.003*cos(7*j+k*.5)]));
    }
  }
  const knots=[],verts=[],indices=[];
  let length=0;
  for(const line of lines){
    for(let i=0;i<line.length;i++){
      const [x,z]=line[i],v=V(-x,.001,z);
      if(knots.length){
        const last=knots.at(-1).v;
        length+=last.distanceTo(v)*(i?1:.66);
        if(i){
          const n=V(v.z-last.z,0,last.x-v.x).normalize().multiplyScalar(.00135);
          for(const p of [last,v])for(const s of sides)verts.push(...p.clone().addScaledVector(n,s).toArray());
          const k=verts.length/3;
          indices.push(k-4,k-3,k-2,k-3,k-2,k-1);
        }
      }
      knots.push({v,l:length,draw:i!==0,count:indices.length});
    }
  }
  const geo=new T.BufferGeometry();
  geo.setAttribute('position',new T.Float32BufferAttribute(verts,3));geo.setIndex(indices);
  const strokes=mesh(g,geo,new T.MeshBasicMaterial({color:ink,side:T.DoubleSide}));
  strokes.castShadow=false;
  const pos=geo.attributes.position,original=pos.array.slice();
  let end=-1;
  return function(p){
    const at=p*length;
    let i=1;
    while(i<knots.length-1&&knots[i].l<at)i++;
    const a=knots[i-1],b=knots[i],u=(at-a.l)/(b.l-a.l);
    const point=a.v.clone().lerp(b.v,u);
    if(!b.draw)point.y+=.012*sin(PI*u)**2;
    // Restore the last partially drawn quad even on a backwards seek.
    if(end>=0)pos.array.set(original.subarray(end,end+6),end);
    end=b.draw&&p>0?b.count*2-6:-1;
    if(end>=0)for(let j=end;j<end+6;j++)pos.array[j]=mix(original[j-6],original[j],u);
    pos.needsUpdate=true;
    geo.setDrawRange(0,p>0?b.count:0);
    return point;
  };
}
function studyBook(a,root,mode){
  const reading=mode==='read',book=pages(root,reading),left=marginHand(book,1);
  const right=reading?marginHand(book,-1):pencilHand(book);
  const write=reading?null:marks(book,mode==='draw');
  const leaf=group(book,0,.002,0);
  if(reading){
    block(leaf,0xf5dfb9,-.096,0,0,.191,.001,.268);
    for(let j=0;j<13;j++)for(const s of sides)
      block(leaf,ink,-.097,s*.0008,.101-j*.016,.136+.012*sin(j*4),.0003,.002);
    bake(leaf);
  }
  return (t,duration)=>{
    const v=t/duration,u=tau*v;
    const turn=ease(.51,.71,v),lift=sin(PI*turn);
    const pen=reading?null:write(ease(.085,.914,v));
    if(pen)pen.lerp(V(-.105,.059,.01),1-ease(.005,.085,v)*ease(.995,.914,v));
    const look=reading?.11*sin(u*2)-.16*lift:pen.x*.88;
    seated(a,t,duration,look,(reading?.312:.494)+.035*sin(u*2));
    book.position.set(0,(reading?.633:.518)+.009*sin(u*2),reading?.592+.117*lift:.549);
    book.rotation.set((reading?-.845+.183*lift:-.305)+.022*sin(u*2-.5),.034*sin(u),.017*sin(u));
    book.updateMatrix();
    const catchPage=reading?ease(.634,.68,v)*ease(.78,.72,v):0;
    left.position.set(.206+.011*catchPage,.024*catchPage,-.028);
    reach(a,1,localPoint(book,.253+.011*catchPage,-.01+.024*catchPage,-.051));
    if(reading){
      // The right thumb lifts the leaf at the outside margin.
      leaf.visible=turn>0&&turn<1;
      leaf.rotation.z=-PI*turn;
      const slide=ease(.439,.509,v)*ease(.729,.656,v);
      const follow=ease(.475,.522,v)*ease(.68,.61,v);
      const angle=PI*min(turn,.412),offset=.212;
      right.position.set(-.206-.018*slide+offset*(1-cos(angle))*follow,
        offset*sin(angle)*follow+.009*slide,-.028+.021*slide);
      right.rotation.z=-angle*follow;
      const wrist=localPoint(right,.045,-.01,-.023).applyMatrix4(book.matrix);
      reach(a,-1,wrist);
    }else{
      right.position.copy(pen);
      right.rotation.y=.13*sin(4*u);
      right.updateMatrix();
      const wrist=V(-.137,.067,-.062).applyMatrix4(right.matrix).applyMatrix4(book.matrix);
      reach(a,-1,wrist);
    }
  };
}

// A lap-sized blank. The short knife pares toward the free end.
// The point, shaving and hand travel together during the cutting stroke.
function carving(a,root){
  const wood=group(root),knife=group(root);
  tube(wood,oak,[[0,-.112,0],[0,.09,0],[0,.145,0]],[.024,.024,.021],10);
  tube(wood,0xd39c5f,[[0,.143,0],[0,.252,0],[0,.341,0]],[.021,.02,.014],9);
  tube(wood,0xe7bc83,[[0,.341,0],[0,.343,0]],.014,9);
  for(let j=0;j<5;j++){
    const y=j*.014-.025;
    tube(wood,0x66402a,[[0,y,0],[0,y+.005,0]],.0245,10);
  }
  tube(knife,0x60372b,[[0,-.097,0],[0,-.067,0],[0,.075,0]],[.016,.024,.024],10);
  tube(knife,gold,[[0,.074,0],[0,.095,0]],.024,10);
  const firstFace=knife.children.length;
  blade(knife,[[.016,.094,-.033,0],[.016,.16,-.032,0],[.01,.205,-.019,0],[.002,.22,0,0]]);
  for(const face of knife.children.slice(firstFace))face.scale.z=.21;
  bake(knife);bake(wood);
  const chip=group(root),c=0xe9bb7a;
  tube(chip,c,[[0,0,0],[-.012,.014,0],[-.027,.01,0],[-.029,.002,0],[-.021,-.002,0]],[.002,.004,.004,.003,.001],5);
  bake(chip);
  return (t,duration)=>{
    const u=tau*t/duration,f=t*4/duration%1;
    const cut=ease(.19,.59,f),back=ease(.65,.99,f),rise=1-ease(.02,.19,f)*ease(.84,.6,f);
    const travel=.178+.136*(cut-back);
    seated(a,t,duration,-.09+.08*cos(u)-.085*(cut-back),.43+.039*sin(4*u-.3));
    wood.position.set(.156,.54+.014*sin(u*2),.63+.015*cos(u));
    wood.rotation.set(.05+.18*sin(u),.042*sin(u),1.49+.071*sin(u*2),'ZXY');
    const radius=.021-.001*ease(.145,.252,travel)-.006*clamp((travel-.252)/.089);
    const spot=localPoint(wood,radius-.0028,travel,0);
    knife.quaternion.copy(wood.quaternion);
    knife.rotateX(PI/2);
    knife.rotateZ(.1+.22*rise);
    const edge=V(-.016,.169,0).applyQuaternion(knife.quaternion);
    knife.position.copy(spot).sub(edge);
    knife.position.y+=.06*rise;
    knife.position.z-=.01*rise;
    hold(a,1,wood,0,1.41);hold(a,-1,knife,0,-.99);
    const drop=ease(.57,.89,f);
    chip.position.copy(localPoint(wood,radius,.182+.134*cut,0));
    chip.position.add(V(-.083*drop,.016*drop-.422*drop*drop,.094*drop));
    chip.rotation.z=-drop*6;
    chip.scale.setScalar(ease(.24,.55,f)*ease(.89,.74,f));
  };
}
function angling(a,root){
  const rod=group(root),line=group(root),float=group(root);
  tube(rod,0x71432a,[[0,-.23,0],[0,.204,0]],.0238,10);
  for(const y of [-.22,-.017,.015,.201])
    tube(rod,gold,[[0,y-.01,0],[0,y+.01,0]],.026,10);
  // A little brass spool below the cane.
  tube(rod,0x40312b,[[0,0,0],[0,0,.084]],.012);
  tube(rod,0x503629,[[-.028,0,.09],[.028,0,.09]],.044,14);
  for(const s of sides){
    tube(rod,gold,[[.028*s,0,.09],[.034*s,0,.09]],.052,16);
    tube(rod,0x473932,[[.034*s,0,.09],[.039*s,0,.09]],.036,16);
    tube(rod,gold,[[.039*s,0,.09],[.045*s,0,.09]],.014,12);
  }
  bake(rod);
  const joints=Array.from({length:10},()=>V());
  const cane=[],guides=[];
  for(let i=0;i<9;i++){
    cane.push(bar(rod,paint(i%2?0xab733c:0xc68a46),V(),up,.015-.0012*i,.014-.0012*i,8));
    if(i%2===0){
      const eye=ring(rod,paint(0x654534),0,.011,.0025,8);
      guides.push(eye);
    }
  }
  const thread=new T.BufferGeometry();
  const attr=new T.BufferAttribute(new Float32Array(34*3),3);
  thread.setAttribute('position',attr);
  const strand=add(line,new T.Line(thread,new T.LineBasicMaterial({color:0xe7dbc4,transparent:true,opacity:.81})));
  strand.frustumCulled=false;
  oval(float,paint(0xc64522),0,.022,0,.026,.043,.026);
  tube(float,paper,[[0,.032,0],[0,.067,0]],.009);
  tube(float,0xdd531e,[[0,.066,0],[0,.079,0]],.009);
  bake(float);
  const ripples=Array.from({length:3},()=>ring(root,surface(0x9dd0ce,.05,.53,{transparent:true,depthWrite:false}),0,1,.014,42));
  return (t,duration)=>{
    const v=t/duration,u=tau*v;
    const pluck=ease(.37,.42,v)*ease(.49,.425,v);
    const lift=ease(.44,.566,v)*ease(.83,.63,v);
    seated(a,t,duration,-.097+.044*sin(u)-.075*pluck,.108+.059*sin(u*2)-.173*lift);
    rod.position.set(-.015,.559+.018*sin(u*2)+.094*lift,.543+.021*sin(u)+.019*lift);
    rod.rotation.set(1.267-.332*lift+.031*sin(u*2),-.15+.044*sin(u),.04,'YXZ');
    hold(a,-1,rod,.12,-.49);hold(a,1,rod,-.117,.78);
    let index=0;
    for(let i=0;i<10;i++){
      const f=i/9;
      joints[i].set(0,.204+f*1.91,(.105+.15*lift+.062*pluck+.024*sin(u*4-3*f))*f**2.5);
      if(i){
        link(cane[i-1],joints[i-1],joints[i]);
        if(i%2===1){
          guides[index++].position.copy(joints[i]).z+=.017;
        }
      }
    }
    float.position.set(-.57+.045*sin(u),waterAt+.009*cos(u*5)-.046*pluck,3.36+.086*cos(u)-.37*lift);
    float.rotation.z=.18*sin(u*3)+.62*pluck;
    for(let i=0;i<3;i++){
      const k=(v*4+i/3)%1,r=.041+.291*k+.066*pluck;
      ripples[i].position.copy(float.position).y=waterAt;
      ripples[i].scale.set(r,r,r);
      ripples[i].material.opacity=(1-k)*.78;
    }
    const point=V();
    let k=0;
    localPoint(rod,0,.041,.09).toArray(attr.array,3*k++);
    for(const eye of guides)point.copy(eye.position).applyMatrix4(rod.matrix).toArray(attr.array,3*k++);
    const tip=point.clone();
    for(let i=1;i<=28;i++){
      const r=i/28;
      point.lerpVectors(tip,float.position,r);
      point.y-=.13*sin(PI*r)*(1-lift);
      point.x+=.05*sin(PI*r)*sin(u*2);
      point.toArray(attr.array,3*k++);
    }
    attr.needsUpdate=true;
  };
}
const acts={
  write:{duration:11,make:studyBook},
  draw:{duration:12,make:studyBook},
  read:{duration:10,make:studyBook},
  work:{duration:9,make:carving},
  fish:{duration:12,make:angling}
};

// One moment of him, whole: q as settle() takes it, and what he is doing with his hands (act), how far into it (w:
// 0 hands at rest, 1 fully at it) and for how long (at, seconds).
const LAP=V(0,.6,.58), INSIDE=V(0,.8,-.02), DOWN_BY=.33;
let actShown='';
function raise(act,e){
  lift.k=e;
  if(act==='fish'){lift.s=1;lift.p.set(0,-DOWN_BY*(1-e),0)}
  else{lift.s=mix(.28,1,e);lift.p.lerpVectors(INSIDE,LAP,e).addScaledVector(LAP,-lift.s)}
}
function actRoot(name){
  const clip=acts[name];
  if(!clip.root){
    clip.root=group(actor.root);clip.apply=clip.make(actor,clip.root,name);clip.root.visible=false;
    // where his hands meet what he takes up, exactly as they will hold it: the rod, lying before him; anything else, under his robe
    for(const a of actor.arms)a.palm.visible=true;
    raise(name,0);clip.apply(0,clip.duration);
    // (a book has hands of its own: then only his wrists carry over, and his own hands go in to where they end)
    clip.to=actor.arms.map(a=>a.palm.visible?{p:a.palm.position.clone(),q:a.palm.quaternion.clone(),s:a.palm.scale.x}
      :{p:a.wrist.clone().sub(V(a.s*.061,0,-.015)),q:new T.Quaternion(),s:lift.s});
  }
  return clip;
}
function posed(q,act,w,at,now){
  clock=now;
  for(const arm of actor.arms){arm.palm.visible=true;arm.palm.scale.setScalar(1)}
  const clip=act&&w>0?actRoot(act):null,out=clip&&w>.5;
  if(actShown&&actShown!==act)acts[actShown].root.visible=false;
  actShown=clip?act:'';
  if(clip)clip.root.visible=out||act==='fish';
  if(!out){
    if(clip){
      if(act==='fish'){clip.root.position.set(0,-DOWN_BY,0);clip.root.scale.setScalar(1)}
      settle(actor,{...q,tuck:ease(0,.5,w),grip:act==='fish'?1:0,to:clip.to});
    }else settle(actor,{...q,tuck:0,grip:0});
    return;
  }
  raise(act,ease(.5,1,w));
  clip.root.position.copy(lift.p);clip.root.scale.setScalar(lift.s);
  clip.apply(at%clip.duration,clip.duration);
}
return {actor,posed,actRoot,acts,ease,clamp,mix,tools:{V,group,mesh,oval,tube,panel,paint,bake,lit,surface,aura,random,glowTex,sides},set waterAt(y){waterAt=y}};

}
// =====================================================================================
// How he gets about. He keeps outside the walls. Every way is found on a half-metre map of what stands on the land
// (trees by the reach of their branches, rocks, the lake, the barrow, the buildings), then rounded into one smooth line.
// Where he is follows from his plan and the clock alone, so everybody watching sees him at the same place.
// =====================================================================================
const CELL = .5, MAP = { x0: -64, z0: -44, w: 232, h: 190 };        // (-64..52 by -44..51)
const BODY = .55, WIDE = 1.7;                                        // the room he needs; the room he likes
const PACE = .95, GATHER = .3, TURN = .85;                           // m/s, m/s², radians a second
const soft = (a, b, x) => { const k = Math.min(1, Math.max(0, (x - a) / (b - a))); return k * k * (3 - 2 * k); };
const angle = a => Math.atan2(Math.sin(a), Math.cos(a));

function landMap(api, camp) {
  const { x0, z0, w, h } = MAP, room = new Float32Array(w * h).fill(9), climb = new Float32Array(w * h), road = new Float32Array(w * h);
  const each = (ax, bx, az, bz, f) => {
    for (let j = Math.max(0, Math.floor((az - z0) / CELL)); j <= Math.min(h - 1, Math.ceil((bz - z0) / CELL)); j++)
      for (let i = Math.max(0, Math.floor((ax - x0) / CELL)); i <= Math.min(w - 1, Math.ceil((bx - x0) / CELL)); i++) {
        const k = j * w + i, d = f(x0 + i * CELL, z0 + j * CELL); if (d < room[k]) room[k] = d;
      }
  };
  const R = 3, disc = (x, z, r) => each(x - r - R, x + r + R, z - r - R, z + r + R, (u, v) => Math.hypot(u - x, v - z) - r);
  const box = (l, r, n, s) => each(l - R, r + R, n - R, s + R, (u, v) => { const dx = Math.max(l - u, u - r), dz = Math.max(n - v, v - s); return dx < 0 && dz < 0 ? Math.max(dx, dz) : Math.hypot(Math.max(0, dx), Math.max(0, dz)); });
  for (const [x, z, s] of api.trees) disc(x, z, 1.06 * s);
  for (const [x, z, r] of api.rocks) disc(x, z, r + .1);
  box(-18.1, 6.5, -5.3, 5.3); box(-27.2, -20.9, -5.2, .9);                       // the keep and its yard; the barrow and its stones
  for (const [l, r, n, s] of api.outerBounds) box(l, r, n, s);
  for (const [x, z] of [[-14, -15], [-9, -15], [-4, -15]]) box(x - 2.2, x + 2.2, z - 2, z + 2);   // (where he may build one day)
  disc(-3.5, 15.8, 4.7);                                                         // the Burrowfolk's hollow
  const [lx, lz] = api.lake; each(lx - 15, lx + 15, lz - 13, lz + 13, (u, v) => { const d = Math.hypot(u - lx, (v - lz) * 1.25); return (d - 11.85) * .85; });
  disc(api.lakeSeat[0], api.lakeSeat[1], .9);                                    // where Rooken fishes
  for (const [x, z, r] of camp) disc(x, z, r);
  // steep ground, on a coarser grid; and the old road, which he crosses rather than follows
  const cw = w / 4 | 0, ch = h / 4 | 0, high = new Float32Array((cw + 2) * (ch + 2));
  for (let j = 0; j < ch + 2; j++) for (let i = 0; i < cw + 2; i++) high[j * (cw + 2) + i] = api.ground(x0 + i * 2, z0 + j * 2);
  for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
    const c = (j >> 2) * (cw + 2) + (i >> 2);
    climb[j * w + i] = Math.hypot(high[c + 1] - high[c], high[c + cw + 2] - high[c]) / 2;
    road[j * w + i] = Math.abs(z0 + j * CELL) < 14 ? soft(3, 1.2, api.roadDist(x0 + i * CELL, z0 + j * CELL)) : 0;
  }
  const at = (x, z) => { const i = Math.round((x - x0) / CELL), j = Math.round((z - z0) / CELL); return i < 0 || j < 0 || i >= w || j >= h ? -1 : j * w + i; };
  return { room, climb, road, at };
}

// The way from a to b, as points about a quarter of a metre apart. extra: [x, z, r] of things in the way just now.
// from: the direction he is already moving in, if he is.
// The open ground nearest a spot that somebody is standing on.
function clearSpot(map, p, extra) {
  const { w, h, x0, z0 } = MAP, open = (x, z) => extra.every(([u, v, q]) => Math.hypot(x - u, z - v) - q >= BODY + .15); if (open(...p)) return p;
  let best = p, bd = 1e9; for (let k = 0; k < w * h; k++) { if (map.room[k] < BODY + .15) continue; const x = x0 + k % w * CELL, z = z0 + (k / w | 0) * CELL, d = Math.hypot(x - p[0], z - p[1]); if (d < bd && open(x, z)) { bd = d; best = [x, z]; } }
  return best;
}
function findWay(map, a, b, extra = [], from = null) {
  const { w, h, x0, z0 } = MAP, n = w * h, { room, climb, road, at } = map;
  const free = (x, z) => { const k = at(x, z); if (k < 0) return -1; let r = room[k]; for (const [u, v, q] of extra) r = Math.min(r, Math.hypot(x - u, z - v) - q); return r; };
  const nearest = p => {                                             // (standing somewhere tight: from the nearest open ground)
    if (free(p[0], p[1]) >= BODY) return at(p[0], p[1]);
    let best = -1, bd = 1e9;
    for (let k = 0; k < n; k++) if (room[k] >= BODY) { const x = x0 + k % w * CELL, z = z0 + (k / w | 0) * CELL, d = Math.hypot(x - p[0], z - p[1]); if (d < bd && free(x, z) >= BODY) { bd = d; best = k; } }
    return best;
  };
  const s = nearest(a), e = nearest(b); if (s < 0 || e < 0) return null;
  const g = new Float32Array(n).fill(1e9), prev = new Int32Array(n).fill(-1), shut = new Uint8Array(n), heap = [], key = [];
  const push = (k, f) => { let i = heap.length; heap.push(k); key.push(f); while (i) { const p = (i - 1) >> 1; if (key[p] <= f) break; heap[i] = heap[p]; key[i] = key[p]; i = p; } heap[i] = k; key[i] = f; };
  const pop = () => { const top = heap[0], k = heap.pop(), f = key.pop(), m = heap.length; if (m) { let i = 0; for (;;) { let c = 2 * i + 1; if (c >= m) break; if (c + 1 < m && key[c + 1] < key[c]) c++; if (key[c] >= f) break; heap[i] = heap[c]; key[i] = key[c]; i = c; } heap[i] = k; key[i] = f; } return top; };
  const ex = e % w, ez = e / w | 0, guess = k => Math.hypot(k % w - ex, (k / w | 0) - ez);
  g[s] = 0; push(s, guess(s));
  while (heap.length) {
    const k = pop(); if (k === e) break; if (shut[k]) continue; shut[k] = 1;
    const i = k % w, j = k / w | 0;
    for (let dj = -1; dj <= 1; dj++) for (let di = -1; di <= 1; di++) {
      if (!di && !dj) continue; const u = i + di, v = j + dj; if (u < 0 || v < 0 || u >= w || v >= h) continue;
      const q = v * w + u; if (shut[q]) continue;
      let r = room[q]; if (extra.length) r = free(x0 + u * CELL, z0 + v * CELL); if (r < BODY && q !== e) continue;
      const c = g[k] + Math.hypot(di, dj) * (1 + Math.max(0, WIDE - r) * 1.4 + climb[q] * 3 + road[q] * 2);
      if (c < g[q]) { g[q] = c; prev[q] = k; push(q, c + guess(q)); }
    }
  }
  if (e !== s && prev[e] < 0) return null;
  let line = [b]; for (let k = prev[e]; k >= 0 && k !== s; k = prev[k]) line.push([x0 + k % w * CELL, z0 + (k / w | 0) * CELL]);
  line.push(a); line.reverse();
  if (from != null) line.splice(1, line.length > 6 ? 3 : 0, [a[0] + Math.sin(from) * .5, a[1] + Math.cos(from) * .5], [a[0] + Math.sin(from), a[1] + Math.cos(from)]);
  const even = (pts, step) => {
    const out = [pts[0].slice()]; let left = step;
    for (let i = 1; i < pts.length; i++) { let [x, z] = pts[i - 1]; const [X, Z] = pts[i]; let d = Math.hypot(X - x, Z - z);
      while (d >= left && d > 0) { x += (X - x) * left / d; z += (Z - z) * left / d; out.push([x, z]); d -= left; left = step; } left -= d; }
    const last = pts.at(-1); if (Math.hypot(out.at(-1)[0] - last[0], out.at(-1)[1] - last[1]) > .02) out.push(last.slice()); else out[out.length - 1] = last.slice();
    return out;
  };
  let pts = even(line, .25); const hold = from == null ? 1 : 3;
  for (let pass = 0; pass < 110; pass++) for (let o = 0; o < 2; o++) for (let i = hold + o; i < pts.length - 1; i += 2) {
    const x = (pts[i - 1][0] + 2 * pts[i][0] + pts[i + 1][0]) / 4, z = (pts[i - 1][1] + 2 * pts[i][1] + pts[i + 1][1]) / 4;
    const now = free(pts[i][0], pts[i][1]), then = free(x, z);
    if (then >= Math.min(BODY + .12, now)) { pts[i][0] = x; pts[i][1] = z; }
  }
  return even(pts, .25);
}

// A way with its timing: he gathers speed, slows for bends, and comes to rest.
function journey(pts, v0 = 0, height = null, halting = false, facing0 = null) {
  // (corners a few centimetres rounder)
  pts = pts.map(p => [...p]); for (let pass = 0; pass < 6 && !halting; pass++) { let was = pts[0]; for (let i = 1; i < pts.length - 1; i++) { const p = pts[i], q = pts[i + 1]; pts[i] = [(was[0] + 2 * p[0] + q[0]) / 4, (was[1] + 2 * p[1] + q[1]) / 4]; was = p; } }
  const n = pts.length, d = new Float32Array(n), yaw = new Float32Array(n), v = new Float32Array(n), t = new Float32Array(n);
  for (let i = 1; i < n; i++) d[i] = d[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
  for (let i = 0; i < n; i++) { const a = pts[Math.max(0, i - 2)], b = pts[Math.min(n - 1, i + 2)]; yaw[i] = Math.atan2(b[0] - a[0], b[1] - a[1]); }
  if (facing0 != null) yaw[0] = facing0;                               // (from the way he already faces)
  for (let i = 1; i < n; i++) yaw[i] = yaw[i - 1] + angle(yaw[i] - yaw[i - 1]);
  for (let pass = 0; pass < 4; pass++) { let was = yaw[0]; for (let i = 1; i < n - 1; i++) { const q = (was + 2 * yaw[i] + yaw[i + 1]) / 4; was = yaw[i]; yaw[i] = q; } }   // (his turning begins and ends gently)
  for (let i = 0; i < n; i++) { const a = Math.max(0, i - 1), b = Math.min(n - 1, i + 1); v[i] = halting ? PACE : Math.min(PACE, TURN / (Math.abs(yaw[b] - yaw[a]) / Math.max(.05, d[b] - d[a]) + 1e-6)); }
  v[0] = Math.min(v[0], v0); v[n - 1] = 0;
  for (let i = 1; i < n; i++) v[i] = Math.min(v[i], Math.sqrt(v[i - 1] ** 2 + 2 * GATHER * (d[i] - d[i - 1])));
  for (let i = n - 2; i >= 0; i--) v[i] = Math.min(v[i], Math.sqrt(v[i + 1] ** 2 + 2 * GATHER * (d[i + 1] - d[i])));
  let hard = v0 > v[0] + .02;                                        // (a turn he can't take without stopping first)
  for (let i = 1; i < n && d[i] < 1.2; i++) if (Math.abs(yaw[i] - yaw[0]) > .5) hard = true;
  if (v0 > v[0]) v[0] = v0;
  for (let i = 1; i < n; i++) t[i] = t[i - 1] + (d[i] - d[i - 1]) * 2 / Math.max(.02, v[i] + v[i - 1]);
  // the height he floats at: over whatever lies under his hem, without dipping into every crease of the ground
  const y = Float32Array.from(pts, p => height ? height(p[0], p[1]) : 0), raw = y.slice();
  if (height) for (let pass = 0; pass < 24; pass++) { let was = y[0]; for (let i = 1; i < n - 1; i++) { const q = (was + 2 * y[i] + y[i + 1]) / 4; was = y[i]; y[i] = Math.max(q, raw[i] - .03); } }
  let last = 1;
  return { pts, hard, length: d[n - 1], dur: t[n - 1], yaw0: yaw[0], yaw1: yaw[n - 1], at(s) {
    s = Math.min(t[n - 1], Math.max(0, s)); if (t[last - 1] > s) last = 1; while (last < n - 1 && t[last] < s) last++;
    const i = last, T = t[i] - t[i - 1] || 1, u = s - t[i - 1], a = (v[i] - v[i - 1]) / T, f = Math.min(1, Math.max(0, (v[i - 1] * u + a * u * u / 2) / (d[i] - d[i - 1] || 1)));
    return { x: pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * f, z: pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * f, y: y[i - 1] + (y[i] - y[i - 1]) * f, yaw: yaw[i - 1] + (yaw[i] - yaw[i - 1]) * f, v: v[i - 1] + a * u, bend: (yaw[i] - yaw[i - 1]) / T };
  } };
}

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
