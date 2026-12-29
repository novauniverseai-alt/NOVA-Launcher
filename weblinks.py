"""Web game addresses and a short-lived local form. Never serve the Qt bridge."""
import ipaddress
import json
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, quote


def address(value):
    if not isinstance(value,str) or len(value)>4096:
        raise ValueError('Проверьте длину ссылки (до 4096 символов)')
    raw=value.strip()
    if not raw or any(ord(ch)<32 or ch in '\\<>"\x7f' for ch in raw):
        raise ValueError('Вставьте ссылку на сайт игры')
    if not re.match(r'^https?://',raw,re.I):
        if re.match(r'^[A-Za-z][\w+.-]*:',raw) and not re.match(r'^[\w.-]+:\d+([/?#]|$)',raw):
            raise ValueError('Поддерживаются только ссылки https:// и http://')
        raw='https://'+raw
    try:
        url=urlsplit(raw)
        if not url.hostname or url.username is not None or url.password is not None:
            raise ValueError
        host=url.hostname.encode('idna').decode('ascii').lower()
        if ':' in host:
            host='['+str(ipaddress.IPv6Address(host))+']'
        else:
            labels=host.rstrip('.').split('.')
            if len(labels)<2 and host!='localhost':
                raise ValueError
            if len(host)>253 or not all(re.fullmatch('[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',part) for part in labels):
                raise ValueError
        if url.netloc.endswith(':') or url.port==0:
            raise ValueError
        if url.port and url.port!={'https':443,'http':80}[url.scheme]:
            host+=':'+str(url.port)
    except (ValueError,UnicodeError,KeyError):
        raise ValueError('Проверьте адрес сайта. Пример — https://example.org/game')
    encoded=[quote(s,safe="/%:@!$&'()*+,;=-._~"+('?' if i else ''))
             for i,s in enumerate((url.path or '/',url.query,url.fragment))]
    result=urlunsplit((url.scheme,host,*encoded))
    if len(result)>4096:
        raise ValueError('Сократите ссылку до 4096 символов после кодирования')
    return result


def card(g):
    url=address(g.get('url'))
    domain=urlsplit(url).hostname
    name=str(g.get('name','')).strip() or domain
    return dict(kind='web',name=name[:80],url=url,domain=domain,platform='Сайт',
                category=str(g.get('category',''))[:100],description=str(g.get('description',''))[:512])


class LinkForm:
    """Accept one URL draft only. The user still reviews and saves it in NOVA."""
    def __init__(self,lifetime=300):
        token=secrets.token_urlsafe(32)
        self.result=None
        self.stopped=threading.Event()
        template=Path(__file__).with_name('website.html').read_text('utf8')
        bridge=self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass

            def setup(self):
                super().setup()
                self.connection.settimeout(2)

            def reply(self,status,text):
                body=text.encode('utf8')
                self.send_response(status)
                self.send_header('Content-Type','text/html; charset=utf-8' if self.command=='GET' else 'text/plain; charset=utf-8')
                self.send_header('Content-Length',str(len(body)))
                self.send_header('Cache-Control','no-store')
                self.send_header('Referrer-Policy','no-referrer')
                self.send_header('X-Frame-Options','DENY')
                self.send_header('Content-Security-Policy',"default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'; form-action 'none'")
                self.end_headers()
                self.wfile.write(body)

            def valid(self):
                return self.headers.get('Host')==bridge.host and self.path=='/'+token and not bridge.stopped.is_set()

            def do_GET(self):
                if not self.valid():
                    return self.reply(404,'')
                self.reply(200,template)

            def do_POST(self):
                if not self.valid() or self.headers.get('Origin')!='http://'+bridge.host or self.headers.get('Content-Type')!='application/json':
                    return self.reply(403,'Недоступно')
                try:
                    n=int(self.headers.get('Content-Length','0'))
                    if not 0<n<=20000:
                        raise ValueError('Ссылка слишком длинная')
                    data=json.loads(self.rfile.read(n).decode('utf8'))
                    if not isinstance(data,dict):
                        raise ValueError('Проверьте поля')
                    result=card(dict(name=data.get('name',''),url=data.get('url')))
                except (ValueError,UnicodeError) as exc:
                    return self.reply(400,str(exc))
                bridge.result=result
                bridge.stopped.set()
                self.reply(200,'Вернитесь в NOVA, проверьте ссылку и нажмите «Сохранить».')

        self.http=HTTPServer(('127.0.0.1',0),Handler)
        self.http.timeout=.25
        self.host='127.0.0.1:'+str(self.http.server_port)
        self.url='http://'+self.host+'/'+token
        self.deadline=time.monotonic()+lifetime
        threading.Thread(target=self._serve,daemon=True).start()

    def _serve(self):
        try:
            while not self.stopped.is_set() and time.monotonic()<self.deadline:
                self.http.handle_request()
        finally:
            self.http.server_close()
            self.stopped.set()

    def close(self):
        self.stopped.set()
