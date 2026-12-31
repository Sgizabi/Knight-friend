'use strict';
const K=buildScaleKnight();
scene.add(K.root);K.book.visible=false;K.hit.visible=false;
K.scabbard.add(K.sword);K.sword.position.set(0,-.05,0);
const knightLegs=['L','R'].map((s,i)=>({thigh:K.J['th'+s],knee:K.J['kn'+s],foot:K.J['an'+s],s:1-2*i}));
// Use whole cycles so breathing, cloth and the tool match at the seam.
function phaseAt(t,rate){return tau*Math.round(rate*period/tau)*t/period}
const stride=4.4/12,period=43,beat=.545;
// Time pauses at standing height for a look around, and again during sleep.
function movement(t){
  const u=min(t,period+7-t);
  return min(18,u-clamp(u-8.1,0,5));
}
function pace(t){
  const u=clamp((t-1.85)/beat,0,13);
  const d=u<1?u*u/2:u>12?12-(13-u)**2/2:u-.5;
  return {u,travel:d*stride,m:ease(0,1.13,u)*ease(13,11.87,u),phase:PI*u};
}
// Plant alternately on the same paving, with a short double-support interval.
// The first and last swings cover just half a stride.
function step(leg,u,travel,lift,hip,ankle){
  const k=leg.s>0?0:1;
  const start=2*Math.floor((u-k)/2)+k,f=clamp((u-start-.035)/.93);
  const prev=clamp(start-1,0,12),next=clamp(start+1,0,12);
  const z=mix(prev,next,ease(0,1,f))*stride-travel;
  const y=lift*sin(f*PI)**2;
  const a=-leg.knee.position.y,b=-leg.foot.position.y,d=hip-ankle-y;
  const len=Math.hypot(d,z);
  const bend=Math.acos(clamp((len*len-a*a-b*b)/(2*a*b),-1,1));
  leg.thigh.rotation.x=-Math.atan2(z,d)-Math.atan2(b*sin(bend),a+b*cos(bend));
  leg.knee.rotation.x=bend;leg.foot.rotation.x=-bend-leg.thigh.rotation.x;
  leg.planted=y<.000001;
  leg.reach=max(0,len-a-b);
}
function scalePose(t){
  const {m,u,travel,phase}=pace(min(t,10));
  const swing=-cos(phase)*m,bounce=m*(.012-.012*cos(phase*2));
  const breathe=sin(phaseAt(t,2.1));
  const J=K.J;J.hips.position.y=.905+bounce;
  for(const l of knightLegs)step(l,u,travel,.072,J.hips.position.y-.06,.075);
  J.shL.rotation.set(.01+swing*.29,0,.148);J.shR.rotation.set(.01-swing*.29,0,-.148);
  J.elL.rotation.x=J.elR.rotation.x=-.219-.033*breathe;
  J.torso.rotation.set(.024+m*.054+.008*breathe,-.046*swing,0);
  J.head.rotation.set(-.035,.11+.096*sin(phaseAt(t,1.3)),0);
  const attr=K.cape.geometry.attributes.position,base=K.cape.userData.rest;
  for(let i=0;i<attr.count;i++){
    const x=base[3*i],v=-base[3*i+1];
    attr.setZ(i,-v*(.18+v*(.126+.115*m+.044*sin(phaseAt(t,4)-3*v+7*x))));
    attr.setX(i,x+.053*v*v*sin(phaseAt(t,2.3)-v*4));
  }
  attr.needsUpdate=true;K.cape.geometry.computeVertexNormals();
  return travel;
}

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
  const p=o.geometry.attributes.position,rest=p.array.slice(),v=V(),inv=new T.Matrix4();
  let changed=false;
  actor.soft.push(sleep=>{
    if(!sleep&&!changed)return;
    changed=sleep>0;
    o.updateWorldMatrix(true,false);inv.copy(o.matrixWorld).invert();
    for(let i=0;i<p.count;i++){
      v.fromArray(rest,i*3).applyMatrix4(o.matrixWorld);
      v.y=max(v.y,.003);v.applyMatrix4(inv);p.setXYZ(i,v.x,v.y,v.z);
    }
    p.needsUpdate=true;o.geometry.computeVertexNormals();
  });
});

function pose(a,t){
  a.pole.visible=true;
  for(const arm of a.arms)arm.palm.visible=true;
  const travel=scalePose(t),m=pace(min(t,10)).m;
  const u=movement(t),down=ease(8.4,10.8,u),place=ease(9.1,11.61,u);
  const bow=ease(9.48,11.08,u)*ease(13.4,11.8,u),lap=ease(11.6,13.37,u);
  const release=ease(11.26,11.71,u),sleep=ease(15.2,17.83,u);
  const rate=2.72,wave=sin(phaseAt(t,rate))+.22*sin(phaseAt(t,rate*1.93));
  const gaze=ease(8.5,10,t)*ease(13.2,12,t);
  const hover=(1-ease(8.1,9.34,t))*(.112+.015*wave)+ease(period-1.32,period-.1,t)*(.112+.015*wave);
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
  head.rotation.y+=gaze*(.42-.83*ease(10.25,12.1,t));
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
    const folded=body.quaternion.clone().multiply(new T.Quaternion().setFromEuler(new T.Euler(.16,.08*s,-.25*s)));
    palm.quaternion.slerp(folded,sleep);
    arm.solve(a,down,sleep,release,ease(11.69,12.35,u));
  }
  return travel;
}
