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
