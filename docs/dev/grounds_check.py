"""Offline browser check. Supply a directory of Three r160 modules and optionally an older docs tree."""
from pathlib import Path
import sys
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

assets, docs, mode = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
dev = Path(__file__).parent


def serve(route):
    path = urlsplit(route.request.url).path
    name = Path(path).name
    if '/vendor/' in path and (docs/path[path.index('vendor/'):]).is_file():   # (the keep's own copy of three.js)
        return route.fulfill(path=docs/path[path.index('vendor/'):], content_type='text/javascript')
    if name in ('OrbitControls.js', 'BufferGeometryUtils.js', 'three.module.js'):
        return route.fulfill(path=assets/name, headers={'Access-Control-Allow-Origin':'*'})
    if name == 'keep.html':
        html = (docs/name).read_text('utf8').replace('beingsReady = true;', 'window.lab = {renderer,scene,params,applyState,route,SPOTS,creatureApi,passers,showPassers,showBeings,showAnimals,animalMarks,beings,clock,tick,watchSpeed,plotFrame,PLOTS,buildingZones,weatherTick}; beingsReady = true;')
        if mode == 'gifts':
            html = html.replace('window.lab = {', 'window.lab = {GATE_IN,GUEST_SEAT,DOOR_IN,clickables,')
        return route.fulfill(body=html, content_type='text/html')
    if name in ('creatures.js','games.js','clearance.js'):
        js = ((dev if name == 'clearance.js' else docs)/name).read_text('utf8')
        if name == 'creatures.js':
            js += '\nwindow.roster={BEASTS,AGED,ANIMALS,routeAround,crosses:typeof crosses==="function"?crosses:null,survey:typeof surveyPath==="function"?surveyPath:null};'
        if name == 'clearance.js':
            js += '\nwindow.scan=solidBoxes;'
        return route.fulfill(body=js, content_type='text/javascript')
    return route.abort()


def open_page(w=920,h=570,mobile=False,query=''):
    page = browser.new_page(viewport=dict(width=w,height=h),has_touch=mobile,is_mobile=mobile,timezone_id="America/New_York")
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route('**/*',serve)
    page.add_init_script("""let seed=17;window.reseed=()=>{seed=17}; Math.random=()=> (seed=Math.imul(1664525,seed)+1013904223>>>0)/4294967296;
      window.now=1797354000000; Date.now=()=>now; window.requestAnimationFrame=()=>0; window.setInterval=()=>0;""")
    page.goto('https://fixture.invalid/keep.html?demo&hour=12&stage=4&'+query)
    page.wait_for_function('!!window.__keep',polling=100,timeout=15000)
    page.evaluate("""async()=>{await import('./clearance.js'); window.k=__keep;
      window.visit=(kind,id=kind)=>({kind,render:kind,id,start:new Date(now-1000).toISOString(),end:new Date(now+180000).toISOString(),chain:5,last:true});
      await k.setCreatures([visit('well')]);await k.setCreatures([]); }""")
    return page

errors = []
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome",headless=True,args=['--enable-unsafe-swiftshader'])
    print(browser.version, file=sys.stderr)
    if mode=='perf':
        for w,h in [(390,700),(1280,720),(1920,1080)]:
            for layout in ['bare','full','grounds=all']:
                page=open_page(w,h,w==390,layout)
                print(w,layout,page.evaluate((dev/'grounds_perf.js').read_text('utf8'),layout),flush=True)
                page.context.close()
    else:
        page=open_page(query=sys.argv[4] if len(sys.argv)>4 else 'grounds=all')
        if mode=='test':
            print(page.evaluate((dev/'grounds_test.js').read_text('utf8')))
            for mobile in [False,True]:
                page.context.close()
                page=open_page(390 if mobile else 1280,700,mobile,'grounds=all')
                click = page.tap if mobile else page.click
                click('#places')
                click('#placesMenu button:has-text("north path")')
                assert page.evaluate("!!k.glide")
                page.evaluate("k.stepCamera(5)")
                old=page.evaluate("k.camera.position.toArray()")
                if mobile:
                    cd=page.context.new_cdp_session(page)
                    for event,points in [('touchStart',[dict(x=70,y=546)]),('touchMove',[dict(x=70,y=500)])]:
                        cd.send('Input.dispatchTouchEvent',dict(type=event,touchPoints=points))
                    page.evaluate('k.stepCamera(1)')
                    cd.send('Input.dispatchTouchEvent',dict(type='touchEnd',touchPoints=[]))
                else:
                    page.mouse.move(620,340)
                    page.mouse.wheel(0,-250)
                    page.wait_for_timeout(100)
                    page.evaluate('k.stepCamera(1)')
                assert old!=page.evaluate("k.camera.position.toArray()"),mobile
                print('controls passed',mobile)
        elif mode=='settlements':
            trial = (dev/'settlements_test.js').read_text('utf8')
            print(page.evaluate(trial), flush=True)
            page.context.close()
            page = open_page(390, 700, True, 'bare')
            print(page.evaluate(trial), flush=True)
        elif mode=='gifts':
            trial = (dev/'gifts_test.js').read_text('utf8')
            for width in (920, 390):
                if width == 390:
                    page.context.close()
                    page = open_page(390, 700, True, 'bare')
                print(page.evaluate(trial))
                for label, pos, target in [
                    ('shelf', [.54, 2.36, -3.16], [.425, 2.06, -3.745]),
                    ('bench', [2.75, 1.4, -3.03], [2.9, .985, -3.635]),
                    ('hall', [-1.9, 2.25, 2.65], [1.25, 1.22, -3]),
                    ('door', [-1.5, 1.65, .6], [-5.8, 1.05, 1]),
                ]:
                    for hour in (12, 22):
                        page.evaluate('([p,t,h])=>{k.setHour(h);k.play(.3);k.view(p,t);k.render()}',
                                      [pos,target,hour])
                        page.screenshot(path=assets/f'gift-{width}-{label}-{hour}.png')
        elif mode=='history':
            trial = """saved => {
              const s = saved || structuredClone(k.outside.state);
              const check = (ok, msg) => { if (!ok) throw Error(msg) };
              const count = name => lab.scene.getObjectsByProperty('name',name);
              const gl = lab.renderer.getContext(), pixel = new Uint8Array(4);
              const results = [];
              const measure = label => {
                k.view([-12,5,7],[-8,0,2]);
                const samples = [];
                for (let i=-16;i<60;i++) {
                  const start = performance.now();
                  k.advance(1/60,1/60); k.render();
                  gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);
                  if (i>=0) samples.push(performance.now()-start);
                }
                samples.sort((a,b)=>a-b);
                const r = lab.renderer.info;
                results.push([label,samples[30],samples[56],r.render.calls,r.memory.geometries,r.memory.textures]);
              };
              const plain = structuredClone(s);
              plain.keep.repairs.roof.done = 4;
              plain.keep.keepsake = {where:'table',origin:'study'};
              delete plain.keep.patina;
              lab.applyState(plain);
              measure('plain');
              if (!saved) {
                s.keep.keepsake = {where:'table',origin:'study'};
                s.keep.repairs.roof.done = 4;
                s.keep.patina = Array.from({length:365},(_,i)=>({id:'well',day:i+1}));
              }
              lab.params.set('day','366');
              lab.applyState(s);
              const birds = count('keepsake'), rings = count('well-inlay');
              check(birds.length===1 && birds[0].userData.origin==='study','repair and reload');
              check(rings.length===1 && rings[0].children.length===18,'lasting ring');
              measure('dry');
              return [s,results];
            }"""
            state, results = page.evaluate(trial, None)
            print(results)
            page.context.close()
            page = open_page(query='grounds=all')
            _, results = page.evaluate(trial, state)
            print(results)
        elif mode=='scan':
            page.on("console",lambda m: print(m.text,flush=True) if m.type=='log' else None)
            page.evaluate((dev/'grounds_scan.js').read_text('utf8'))
        elif mode=='view':
            for i,query in enumerate(['grounds=all','grounds&work=3','history&day=1','decorate=shelf','decorate=table','grounds=all&weather=rain','grounds=all','bare','stage=4']):
                page.context.close()
                mobile=i==6
                page=open_page(390,700,True,query) if mobile else open_page(query=query)
                page.evaluate('h=>{k.setHour(h);k.play(.3);k.render()}',[12,18,12,12,12,22,18,12,22][i])
                if i>=7: page.evaluate('k.view([-25,16,-16],[-9,0,-6]);k.render()')
                page.screenshot(path=assets/f'view{i}.jpg')

            for label, layout in [('sparse','bare'), ('court','full'), ('outer','grounds'), ('crowded','grounds=all')]:
                page.context.close()
                page=open_page(1120,690,query=layout)
                for hour in (12,18,22):
                    page.evaluate('h=>{k.setHour(h);k.view([-29,22,-18],[-9,0,-6]); k.play(.2);k.render()}', hour)
                    page.screenshot(path=assets/f'{label}-{hour}.jpg')
        else:
            raise ValueError('choose test, gifts, history, scan, view or perf')
    browser.close()
    assert not errors, errors
