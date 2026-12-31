'use strict';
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
