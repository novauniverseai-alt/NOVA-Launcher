"""Touch and profile checks for the locally packaged WebView page."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),headless=True)
    page=browser.new_page(viewport={'width':960,'height':460},has_touch=True,is_mobile=True)
    page.set_default_timeout(4500)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.add_init_script("""window.Device={input:(...v)=>window.last=v,steer:()=>{},connect:(ip,pin)=>window.pairing=[ip,pin],disconnect:()=>{}}""")
    html=(Path(__file__).resolve().parents[1]/'assets/index.html').read_text()
    page.route('https://nova-pad.invalid/',lambda route:route.fulfill(content_type='text/html; charset=utf-8',body=html))
    page.goto('https://nova-pad.invalid/')
    def snapshot(name):
        if os.getenv('PAD_SHOTS'):page.screenshot(path=os.path.join(os.environ['PAD_SHOTS'],name+'.png'))
    def check(expr):
        assert page.evaluate(expr), (expr,errors)
    def tap(css):page.locator(css).tap()
    snapshot('pad')
    check('buttons.length===20&&last[0]===0')
    cdp=page.context.new_cdp_session(page)
    def touch(what,xy):
        cdp.send('Input.dispatchTouchEvent',{'type':what,'touchPoints':[dict(x=x,y=y,id=i) for i,(x,y) in enumerate(xy)]})
        page.wait_for_timeout(50)
    touch('touchStart',[(160,221),(900,241),(854,101)])
    check('last[0]===(2|(1<<17)) && last[1]>15000')
    touch('touchEnd',[])
    check('last[0]===0 && last[1]===0')
    trace=[]
    def capture():
        trace.append(' '.join(map(str,page.evaluate('last'))))
    tap('#settings');page.select_option('#output',index=3);tap('#close')
    touch('touchStart',[(900,241)])
    check('last[0]===2 && last[5]===3')
    capture()
    touch('touchEnd',[])
    check('last[0]===0')
    capture()
    tap('#edit');tap('[aria-label="A"]')
    snapshot('remap')
    tap('#choices button:nth-child(4)');tap('#close')
    check('cfg.map[1]===3')
    touch('touchStart',[(900,241)])
    check('last[0]===0')
    touch('touchMove',[(856,229)])
    touch('touchEnd',[])
    check('cfg.pos[1][0]<920')
    tap('#done')
    page.reload()
    check('cfg.map[1]===3&&cfg.pos[1][0]<920')
    touch('touchStart',[(856,229)])
    check('last[0]===8 && last[5]===3')
    capture()
    touch('touchCancel',[])
    check('last[0]===0')
    capture()
    touch('touchStart',[(856,229)])
    capture()  # Replay ends with X still pressed to test disconnect.
    touch('touchEnd',[])
    # Both the remapped A and the original X send X. Release each one first.
    for released in [1,3]:
        touch('touchStart',[(856,229),(831,172)])
        check('points.size===2 && last[0]===8')
        page.evaluate('''i=>{
            const id=[...points].find(([id,t])=>t.i===i)[0];
            buttons[i].dispatchEvent(new PointerEvent('pointerup',{pointerId:id}));
        }''',released)
        check('points.size===1 && last[0]===8')
        touch('touchEnd',[])
        check('points.size===0 && last[0]===0')
    print('OK two controls mapped to X, both release orders')
    tap('#edit');tap('[aria-label="A"]')
    tap('#choices button:last-child');tap('#close');tap('#done')
    touch('touchStart',[(856,229)])
    check('cfg.map[1]===18 && last[0]===0')
    touch('touchEnd',[])
    tap('#settings')
    page.select_option('#slot',index=1)
    check('cfg.map[1]===1')
    page.select_option('#output',index=4);tap('#close')
    check('cfg.mode===4')
    page.evaluate('tilt(-5);emit()')
    check('last[1]<-1000&&last[5]===1')
    tap('#connect');page.fill('#ip','192.168.42.15')
    page.fill('#pin','ABCDE FGHJK LMNPQ RSTUV');tap('#pair')
    check("pairing[1]==='ABCDEFGHJKLMNPQRSTUV'")
    page.evaluate("connection('Подключено',8)")
    check("document.querySelector('#overlay').hidden")
    tap('#connect');page.fill('#pin','ABCDE FGHJK LMNPQ RSTUV');tap('#pair')
    tap('#close');tap('#settings')
    page.evaluate("connection('Подключено',7)")
    check("!document.querySelector('#overlay').hidden && !!document.querySelector('#slot')")
    check("!JSON.stringify(localStorage).includes('ABCDE')")
    tap('#close')
    for w,h in [(640,360),(800,360),(1280,720)]:
        page.set_viewport_size(dict(width=w,height=h))
        page.wait_for_timeout(80)
        check('buttons.every(b=>{let r=b.getBoundingClientRect();return r.left>=0&&r.top>0&&r.right<=innerWidth&&r.bottom<=innerHeight})')
    assert not errors,errors
    if os.getenv('PAD_TRACE'):
        Path(os.environ['PAD_TRACE']).write_text('\n'.join(trace)+'\n', encoding='ascii')
    print('OK multi-touch, analog axes, cancel, editor, persistent profiles, mode, tilt, pairing, sizes')
    browser.close()
