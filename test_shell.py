"""Run with python test_shell.py in a Qt environment."""
import tempfile
from pathlib import Path
import nova


def smoke():
    from desktop import Application, Desktop
    from PyQt5.QtCore import QTimer
    from unittest.mock import Mock
    app = Application(['NOVA-test'])
    host=Mock(host_active=True)
    host.api._pid=host.game.pid=42
    host.isActiveWindow.return_value=True
    Desktop.bridge_close(host,77)
    host.isActiveWindow.return_value=False
    Desktop.bridge_close(host,42)
    host.game.request_close.assert_not_called()
    host.isActiveWindow.return_value=True
    Desktop.bridge_close(host,42)
    host.game.request_close.assert_called_once_with(host.game.hwnd)
    with tempfile.TemporaryDirectory() as path:
        folder = Path(path)
        exe = folder/'Пример.exe'
        exe.touch()
        api = nova.Library(folder)
        api.driver_manager=Mock()
        api.driver_manager.request.return_value=dict(supported=True, waiting=False, phase='done',
            installed='1.16.115',older=True,version='1.16.116',cached=True,stored=True,
            direct=True,message='Тест',size=1,progress=0)
        api.state["prefs"].update(boot=False,sound=False)
        html = nova.shell_html()
        win = Desktop(api,html)
        nova.window = win
        win.pick = lambda kind: str(exe)
        opened=[]
        win.open_web=opened.append
        cmds = [
            ("document.querySelector('h1').textContent==='Добро пожаловать'&&document.querySelectorAll('#shortcuts .suggestion').length===6&&$('#shortcuts img').naturalWidth>0", "inputAction('up')"),
            ("document.activeElement===$('#all')", "inputAction('down');inputAction('down')"),
            ("!!document.querySelector('#shortcuts .pointed')&&$('h1').textContent==='Искра 3'&&$('#wall').offsetWidth===innerWidth&&$('#wall').classList.contains('illustrated')","inputAction('up');inputAction('ok');document.getElementById('exe').nextElementSibling.click()"),
            ("document.getElementById('name').value==='Пример'", "document.querySelector('#win-mode').cycle(-1);document.querySelector('#win-size').cycle(-1);dialog.querySelector('.primary').click()"),
            ("document.querySelector('h1').textContent==='Пример'&&items[0].mode==='inside'&&items[0].size==='custom'", "inputAction('favorite')"),
            ("!!document.querySelector('.tile i')", "settings();inputAction('next')"),
            ("document.querySelector('.chosen').textContent==='Система'&&dialog.querySelector('.primary').getBoundingClientRect().bottom<=innerHeight", "inputAction('next');inputAction('next')"),
            ("document.querySelector('.chosen').textContent==='Запуск'","dialog.querySelectorAll('.line button')[19].click();inputAction('next');dialog.querySelectorAll('.line button')[1].click();dialog.querySelector('.primary').click()"),
            ( "state.prefs.motion==='fast'&&!dialog.open", "quickSearch()"),
            ("!!document.querySelector('.result')","dialog.querySelector('.result').click();menu();inputAction('ok')"),
            ("!!keysPanel","keyAction('ok');keyAction('back');closeDialog();profiles();player(false);dialog.querySelector('input').value='Аня';dialog.querySelector('.primary').click()"),
            ("state.player.name==='Аня'&&!items[0].fav","update('profile',{id:'main'})"),
            ("state.player.id==='main'&&items[0].fav","browse('missing')"),
            ("!items.length","browse();stats();controls();inputAction('ok')"),
            ("dialog.classList.contains('drivers')&&document.activeElement.textContent==='Обновить ViGEmBus'","inputAction('ok')"),
            ("document.activeElement.textContent==='Отмена'","inputAction('ok')"),
            ("!!dialog.querySelector('.busActions button')","closeDialog();remap();closeDialog();emulators()"),
            ("dialog.open&&dialog.innerText.includes('NES')","closeDialog();Arcade.shop()"),
            ("!!document.querySelector('.product.picked')","inputAction('ok');inputAction('ok')"),
            ("state.credits===30&&!document.querySelector('.receipt')","inputAction('ok')"),
            ("!!document.querySelector('.floating .playfield canvas')","inputAction('ok');inputAction('back');inputAction('menu')"),
            ("!Arcade.active()&&items[index].builtin","edit();document.getElementById('webSource').click()"),
            ("document.activeElement.id==='webAddress'","document.getElementById('webAddress').value='example.org/play';dialog.querySelector('.primary').click()"),
            ("items[index]?.kind==='web'&&!dialog.open","activate()"),
            ("items[index]?.plays===1&&browsing","void 0"),
            ("!browsing&&!state.timer","quickSearch();dialog.querySelector('input').value='example.org';dialog.querySelector('input').dispatchEvent(new Event('input'))"),
            ("dialog.querySelectorAll('.result').length===1","closeDialog();$('#gs').click()"),
            ("dialog.querySelector('.steam')!==null","inputAction('ok')"),
            ("!!state.gs?.steam","dialog.querySelector('.torrent button').click()"),
            ("!!state.gs?.torrent","dialog.querySelector('.steam button:last-child').click()"),
            ("!state.gs.steam&&!!state.gs.torrent","dialog.querySelector('.virustotal button').click()"),
            ("browsing","void 0")
        ]
        def check():
            if not cmds:
                browser=win.browser
                if not browser or not browser.profile.isOffTheRecord() or browser.page.webChannel():
                    app.exit(2)
                    return
                assert browser.address.text()=='https://www.virustotal.com/gui/home/search'
                browser.leave()
                app.exit(0)
                return
            win.page().runJavaScript(cmds[0][0], finish)
        def finish(ok):
            if ok:
                condition,command=cmds.pop(0)
                if 'plays===1' in condition:
                    assert win.browser.address.text()=='https://example.org/play'
                    win.browser.leave()
                win.page().runJavaScript(command)
            QTimer.singleShot(120,check)
        QTimer.singleShot(1000,check)
        QTimer.singleShot(14000,lambda:app.exit(1))
        result=app.exec_()
        if result or cmds:
            raise RuntimeError('Incomplete Qt checks: '+str(cmds))
        assert all(c.args[0] in ("auto","poll") for c in api.driver_manager.request.call_args_list)
        assert not opened
        assert nova.Library(folder).state['games'][-1]['url']=='https://example.org/play'
        print('Qt bridge and UI OK')


if __name__ == '__main__':
    smoke()
