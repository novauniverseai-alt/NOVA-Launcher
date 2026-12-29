"""Run with python test_shell.py in a Qt environment."""
import tempfile
from pathlib import Path
import nova


def smoke():
    from desktop import Application, Desktop
    from PyQt5.QtCore import QTimer
    app = Application(['NOVA-test'])
    with tempfile.TemporaryDirectory() as path:
        folder = Path(path)
        exe = folder/'Пример.exe'
        exe.touch()
        api = nova.Library(folder)
        api.state["prefs"].update(boot=False,sound=False)
        html = (nova.ROOT/'index.html').read_text('utf8')
        for name in ['style.css','scene.js','app.js','arcade.js']:
            html = html.replace('/*'+name+'*/',(nova.ROOT/name).read_text('utf8'))
        win = Desktop(api,html)
        nova.window = win
        win.pick = lambda kind: str(exe)
        opened=[]
        win.open_web=opened.append
        cmds = [
            ("document.querySelector('h1').textContent==='Добро пожаловать'", "inputAction('down')"),
            ("!!document.querySelector('#shortcuts .pointed')","inputAction('up');inputAction('ok');document.getElementById('exe').nextElementSibling.click()"),
            ("document.getElementById('name').value==='Пример'", "document.querySelector('#win-mode').cycle(-1);document.querySelector('#win-size').cycle(-1);dialog.querySelector('.primary').click()"),
            ("document.querySelector('h1').textContent==='Пример'&&items[0].mode==='inside'&&items[0].size==='custom'", "inputAction('favorite')"),
            ("!!document.querySelector('.tile i')", "settings();inputAction('next')"),
            ("document.querySelector('.chosen').textContent==='Система'", "inputAction('next');inputAction('next')"),
            ("document.querySelector('.chosen').textContent==='Запуск'","dialog.querySelectorAll('.line button')[19].click();inputAction('next');dialog.querySelectorAll('.line button')[1].click();dialog.querySelector('.primary').click()"),
            ( "state.prefs.motion==='fast'&&!dialog.open", "quickSearch()"),
            ("!!document.querySelector('.result')","dialog.querySelector('.result').click();menu();inputAction('ok')"),
            ("!!keysPanel","keyAction('ok');keyAction('back');closeDialog();profiles();player(false);dialog.querySelector('input').value='Аня';dialog.querySelector('.primary').click()"),
            ("state.player.name==='Аня'&&!items[0].fav","update('profile',{id:'main'})"),
            ("state.player.id==='main'&&items[0].fav","browse('missing')"),
            ("!items.length","browse();stats();controls();remap();closeDialog();emulators()"),
            ("dialog.open&&dialog.innerText.includes('NES')","closeDialog();Arcade.shop()"),
            ("!!document.querySelector('.product.picked')","inputAction('ok');inputAction('ok')"),
            ("state.credits===30&&!document.querySelector('.receipt')","inputAction('ok')"),
            ("!!document.querySelector('.floating .playfield canvas')","inputAction('ok');inputAction('back');inputAction('menu')"),
            ("!Arcade.active()&&items[index].builtin","edit();document.getElementById('webSource').click()"),
            ("document.activeElement.id==='webAddress'","document.getElementById('webAddress').value='example.org/play';dialog.querySelector('.primary').click()"),
            ("items[index]?.kind==='web'&&!dialog.open","activate()"),
            ("items[index]?.plays===1","quickSearch();dialog.querySelector('input').value='example.org';dialog.querySelector('input').dispatchEvent(new Event('input'))"),
            ("dialog.querySelectorAll('.result').length===1","closeDialog();openBrowser()"),
            ("browsing","void 0")
        ]
        def check():
            if not cmds:
                browser=win.browser
                if not browser or not browser.profile.isOffTheRecord() or browser.page.webChannel():
                    app.exit(2)
                    return
                browser.leave()
                app.exit(0)
                return
            win.page().runJavaScript(cmds[0][0], finish)
        def finish(ok):
            if ok:
                win.page().runJavaScript(cmds.pop(0)[1])
            QTimer.singleShot(120,check)
        QTimer.singleShot(1000,check)
        QTimer.singleShot(8500,lambda:app.exit(1))
        result=app.exec_()
        if result or cmds:
            raise RuntimeError('Incomplete Qt checks: '+str(cmds))
        assert opened==['https://example.org/play']
        assert nova.Library(folder).state['games'][-1]['url']=='https://example.org/play'
        print('Qt bridge and UI OK')


if __name__ == '__main__':
    smoke()
