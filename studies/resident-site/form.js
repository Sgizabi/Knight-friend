// Small faceted shapes shared by the watch and the wall. Units are metres, +Z faces the viewer.
'use strict';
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
