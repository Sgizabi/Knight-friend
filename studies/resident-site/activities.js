'use strict';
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
  pose(a,base);
  a.pole.visible=false;
  for(const arm of a.arms)arm.palm.visible=false;
  a.head.rotation.set(tilt,look,.025*sin(wave*2));
  a.body.rotation.x+=.014*sin(wave*2-.6);
  a.body.position.set(0,.206,-.055).sub(V(0,.91,0).applyQuaternion(a.body.quaternion));
  a.body.updateMatrix();
  a.cloth(base,0,1,0,a.body);
}
function reach(a,s,point){
  const arm=a.arms[s<0?0:1];
  arm.solve(a,1,0,1,1,point);
}
function hold(a,s,frame,d,roll){
  const arm=a.arms[s<0?0:1], palm=arm.palm;
  palm.visible=true;
  palm.position.copy(localPoint(frame,0,d,0));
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
    float.position.set(-.57+.045*sin(u),-.157+.009*cos(u*5)-.046*pluck,3.36+.086*cos(u)-.37*lift);
    float.rotation.z=.18*sin(u*3)+.62*pluck;
    for(let i=0;i<3;i++){
      const k=(v*4+i/3)%1,r=.041+.291*k+.066*pluck;
      ripples[i].position.copy(float.position).y=-.157;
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
function animateStudy(mode,t){
  for(const [name,clip] of Object.entries(acts))if(clip.root)clip.root.visible=name===mode;
  const clip=acts[mode];
  if(!clip)return pose(actor,t);
  if(!clip.root){
    clip.root=group(actor.root);
    clip.apply=clip.make(actor,clip.root,mode);
  }
  clip.apply(t,clip.duration);
  return 4.4;
}
