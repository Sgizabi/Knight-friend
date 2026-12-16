async layout => {
  const {renderer:r,params,clock,tick}=lab, gl=r.getContext(), rows=[];
  const pixel=new Uint8Array(4), dt=1/60;
  clock.getDelta=()=>{clock.elapsedTime+=dt;return dt};
  const start=performance.now(), base=now;
  let frame=0;
  if(layout!=='bare'){
    await k.setCreatures(['jester','dragon2','well'].map(a=>visit(a)));
    await k.setAnimals(['herd','ducks','flock','geese','fireflies']);
  }
  for(const q of ['auto','low','medium','high']){
    const select=document.getElementById('quality');
    select.value=q;select.dispatchEvent(new Event('change'));
    for(const [hour,wx] of [[12,'clear'],[18,'rain'],[22,'clear']]){
      params.set('weather',wx); k.setHour(hour);
      const samples=[],calls=[],tri=[];
      for(let i=-16;i<60;i++){
        const a=(i+60)%60*.025;
        k.view([-9-19*Math.cos(a),15,-6-19*Math.sin(a)],[-9,0,-6]);
        now=base+frame*1000*dt;
        const t=performance.now();
        tick(start+frame++*1000*dt);
        gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);
        if(i>=0){samples.push(performance.now()-t);calls.push(r.info.render.calls);tri.push(r.info.render.triangles)}
      }
      const med=a=>a.sort((x,y)=>x-y)[30];
      rows.push([q,k.quality,hour,+med(samples).toFixed(2),+samples[56].toFixed(2),med(calls),med(tri),r.info.memory.geometries,r.info.memory.textures]);
    }
  }
  return [gl.getParameter(gl.getExtension('WEBGL_debug_renderer_info').UNMASKED_RENDERER_WEBGL),rows]
}
