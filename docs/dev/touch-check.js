// Looking around in the free camera by touch and by mouse (12-31, after the view kept dropping to the ground on a phone: the
// look followed the finger on the stick as well). From the browser console on the local site, at phone size, so that the
// stick is there (the page must be loaded after the size is set):
//
//   const T = await import('/dev/touch-check.js'); await T.run()   // { pass, failed, table }
//
// Made-up fingers: a real phone is still worth a try. Nothing here touches live data: the demo page only.
const DEG = 180 / Math.PI, R = x => Math.round(x * 10) / 10;

export async function run(page = '/keep.html?demo') {
  const f = document.createElement('iframe'); f.style.cssText = 'position:fixed;left:0;top:0;width:375px;height:812px;z-index:9;border:0'; f.src = page; document.body.appendChild(f);
  for (let i = 0; !f.contentWindow?.__keep?.stepCamera || !f.contentWindow.__keep.K; i++) { if (i > 100) throw new Error('did not start'); await new Promise(r => setTimeout(r, 300)); }
  const w = f.contentWindow, k = w.__keep, view = k.controls.domElement, $ = id => w.document.getElementById(id), table = [];
  await new Promise(r => setTimeout(r, 800)); w.requestAnimationFrame = () => 0;   // (only the check moves time on)
  if (!w.document.body.classList.contains('touch')) { f.remove(); throw new Error('no stick here: load this at phone size'); }
  const mid = el => { const r = el.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; };
  const ev = (el, type, id, x, y, kind = 'touch') => el.dispatchEvent(new w.PointerEvent(type, { pointerId: id, pointerType: kind, bubbles: true, cancelable: true, clientX: x, clientY: y }));
  const look = () => { k.stepCamera(1 / 60, 1 / 60); return [k.camera.rotation.x * DEG, k.camera.rotation.y * DEG]; };
  const level = () => { const p = look()[0] / DEG / .0045; ev(view, 'pointerdown', 9, 200, 300); ev(view, 'pointermove', 9, 200, 300 + p); ev(view, 'pointerup', 9, 260, 300); look(); };   // (lifted elsewhere: two quick taps in one place mean 'go there')
  const said = (what, ok, saw) => table.push({ what, ok, saw });
  const right = (a, b, px) => Math.abs(b[0] - a[0]) < .2 && Math.abs(b[1] - a[1] + px * .0045 * DEG) < .2;
  const drag = (id, x, n, between = () => {}, kind) => { let low = 0; for (let i = 1; i <= n; i++) { ev(view, 'pointermove', id, x + i, 300, kind); between(i); low = Math.min(low, look()[0]); } return low; };

  ev($('stick'), 'pointerdown', 1, ...mid($('stick'))); ev($('stick'), 'pointerup', 1, ...mid($('stick'))); look();   // (the free camera)
  for (const [name, kind] of [['one finger', 'touch'], ['a mouse', 'mouse']]) {
    level(); const a = look(); ev(view, 'pointerdown', 2, 200, 300, kind); drag(2, 200, 40, undefined, kind); const b = look(); said(`${name} looks`, right(a, b, 40), [R(b[0]), R(b[1] - a[1])]);
    ev(view, 'pointerup', 2, 240, 300, kind); drag(2, 240, 20, undefined, kind); said(`${name} let go: it stays`, right(b, look(), 0), R(look()[1] - b[1]));
  }
  for (const id of ['stick', 'up', 'dn']) {
    const el = $(id), [x, y] = mid(el), other = i => ev(el, 'pointermove', 1, x + i % 3, y - 20 + i % 2);
    level(); let a = look(); ev(el, 'pointerdown', 1, x, y); ev(view, 'pointerdown', 2, 200, 300);
    const low = drag(2, 200, 40, other); let b = look(); said(`${id} held while looking`, right(a, b, 40) && low > -1, [R(low), R(b[1] - a[1])]);
    const at = k.camera.position.clone(); for (let i = 0; i < 20; i++) look(); said(`${id} goes on moving him who looks`, k.camera.position.distanceTo(at) > .05, R(k.camera.position.distanceTo(at)));
    ev(el, 'pointerup', 1, x, y); a = look(); drag(2, 240, 30); said(`${id} let go: the look goes on`, right(a, look(), 30), R(look()[1] - a[1]));
    ev(view, 'pointerup', 2, 270, 300); ev(el, 'pointerdown', 1, x, y); a = look(); for (let i = 0; i < 20; i++) { other(i); look(); } said(`${id} alone turns nothing`, right(a, look(), 0), R(look()[1] - a[1])); ev(el, 'pointerup', 1, x, y);
  }
  level(); ev(view, 'pointerdown', 2, 200, 300); ev(view, 'pointerdown', 3, 100, 700); let a = look(); ev(view, 'pointermove', 2, 230, 330); said('two on the picture: only the last one looks', right(a, look(), 0), 0);
  ev(view, 'pointermove', 3, 120, 700); said('and it does', right(a, look(), 20), R(look()[1] - a[1])); ev(view, 'pointercancel', 3, 120, 700); a = look(); ev(view, 'pointermove', 3, 300, 300); said('taken away by the phone: it stops', right(a, look(), 0), 0);
  f.remove(); const failed = table.filter(t => !t.ok).map(t => t.what); return { pass: !failed.length, failed, table };
}
