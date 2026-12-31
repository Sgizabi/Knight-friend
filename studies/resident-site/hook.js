'use strict';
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
