"""Temporary opt-in controller for the local network. No access to the desktop."""
import ipaddress
import json
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def private_address():
    networks = [ipaddress.ip_network(n) for n in ('192.168.0.0/16','10.0.0.0/8','172.16.0.0/12')]
    for host in socket.gethostbyname_ex(socket.gethostname())[2]:
        if any(ipaddress.ip_address(host) in n for n in networks):
            return host
    raise ValueError('Не найден адрес локальной сети')


class Remote:
    def __init__(self, callback, host=None):
        page = Path(__file__).with_name('remote.html').read_bytes()
        self.stop = threading.Event()
        self.pin = str(secrets.randbelow(90000000)+10000000)
        self.expires = time.monotonic()+900
        self.errors = 0
        remote = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass

            def setup(self):
                self.request.settimeout(1)
                super().setup()

            def do_GET(self):
                if self.path!='/' or self.headers.get('Host')!=remote.address:
                    return self.send_error(404)
                self.send_response(200)
                self.send_header('Content-Type','text/html; charset=utf-8')
                self.send_header('Cache-Control','no-store')
                self.send_header('X-Frame-Options','DENY')
                self.end_headers()
                self.wfile.write(page)

            def do_POST(self):
                if (self.path!='/' or self.headers.get('Host')!=remote.address or
                    self.headers.get('Origin')!='http://'+remote.address or
                    not self.headers.get('Content-Length','').isdigit() or
                    len(self.headers['Content-Length'])>2 or int(self.headers['Content-Length'])>8):
                    return self.send_error(403)
                if self.headers.get('X-Nova')!=remote.pin:
                    remote.errors+=1
                    if remote.errors>=10:
                        remote.stop.set()
                    return self.send_error(403)
                key=self.rfile.read(int(self.headers['Content-Length'])).decode('ascii','ignore')
                if not remote.active() or key not in ('left','right','up','down','ok','edit','back','reset'):
                    return self.send_error(400)
                callback('remoteAction('+json.dumps(key)+')')
                self.send_response(204)
                self.end_headers()

        self.server=HTTPServer((host or private_address(),0),Handler)
        self.address='%s:%d'%self.server.server_address
        self.server.timeout=.35
        threading.Thread(target=self.run,daemon=True).start()

    def active(self):
        return not self.stop.is_set() and time.monotonic()<self.expires

    def run(self):
        with self.server:
            while self.active():
                self.server.handle_request()
