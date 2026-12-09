"""Opt-in local OBS browser source. No remote services or arbitrary file access."""
import json
import threading
import socket
import colorsys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


class LocalServer(ThreadingHTTPServer):
    # Allow an immediate rebind after OBS closes a connection (TIME_WAIT).
    # Bound exclusively to loopback; the URL carries a random capability token.
    allow_reuse_address = True
    daemon_threads = True


COLORS = ('#b787ff', '#59c4ff', '#ff688e', '#58e4c1', '#ffb65e', '#ffffff')
HTML = r"""<!doctype html><html><meta charset="utf-8"><style>
*{box-sizing:border-box}body{margin:0;background:transparent;font:24px "Segoe UI",sans-serif;color:white}
#card{display:flex;align-items:center;gap:22px;width:640px;height:160px;padding:22px;border-radius:24px;background:#171524;border:1px solid #ffffff2e;overflow:hidden;transition:opacity .25s,background .4s}
img{height:116px;width:116px;object-fit:cover;border-radius:17px}.text{min-width:0;flex:1}
#title{font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#artist{margin-top:10px;opacity:.74;font-size:.72em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#note{width:116px;text-align:center;font-size:52px;opacity:.6}
</style><div id="card" style="opacity:0"><img id="cover" alt=""><div id="note">♪</div><div class="text"><div id="title"></div><div id="artist"></div></div></div>
<script>
const base=location.pathname.replace(/overlay$/,''),card=document.getElementById('card'),
cover=document.getElementById('cover'),note=document.getElementById('note');
let revision='',lastCover='',failures=0,request=null;
let coverRetryAt=0;
cover.onerror=()=>{cover.style.display='none';note.style.display='block';lastCover='';coverRetryAt=Date.now()+5000};
cover.onload=()=>{cover.style.display='block';note.style.display='none';coverRetryAt=0};
async function update(){
const controller=new AbortController();request=controller;
const timer=setTimeout(()=>controller.abort(),2500);
try{const r=await fetch(base+'state',{cache:'no-store',signal:controller.signal});if(!r.ok)throw Error('state');const d=await r.json();
failures=0;
const key=JSON.stringify(d);if(key!==revision){revision=key;
document.getElementById('title').textContent=d.title||'Музыка не играет';
document.getElementById('artist').textContent=d.artist;
card.style.opacity=d.visible?'1':'0';card.style.fontSize=d.font+'px';
card.style.background=d.theme==='transparent'?'transparent':'linear-gradient(135deg,'+d.bg_top+','+d.bg_bottom+')';
card.style.color=d.theme==='light'?'#1c1c24':'#ffffff';card.style.borderColor=d.theme==='light'?'#0000002a':'#ffffff2e';
cover.style.display=d.cover&&d.cover_version?'block':'none';note.style.display=d.cover&&!d.cover_version?'block':'none';
if(d.cover&&d.cover_version){const u=base+'cover.png?v='+d.cover_version;if(u!==lastCover&&Date.now()>=coverRetryAt){cover.src=u;lastCover=u}}
}
if(d.cover&&d.cover_version&&!lastCover&&Date.now()>=coverRetryAt){lastCover=base+'cover.png?v='+d.cover_version;cover.src=lastCover}
}catch(e){
  failures++;
  // Keep the last known frame through transient local server/browser pauses.
  // Only hide after a prolonged loss; OBS must never freeze indefinitely on fetch.
  if(failures>=8){card.style.opacity='0';revision='';lastCover=''}
}finally{
  clearTimeout(timer);request=null;
  setTimeout(update,failures?Math.min(3000,500*failures):1000);
}}
window.addEventListener('pageshow',()=>{if(request)request.abort();});
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&request)request.abort();});
update();
</script></html>"""


HTML_BYTES=HTML.encode('utf-8')


def overlay_payload(state, cfg):
    playing = bool(state.get('playing'))
    accent=COLORS[int(cfg.get('obs_accent',0)) % len(COLORS)]
    hue=colorsys.rgb_to_hsv(*(int(accent[i:i+2],16)/255 for i in (1,3,5)))[0]
    light=cfg.get('obs_theme')=='light'
    def color(h,s,v):
        return '#%02x%02x%02x'%tuple(round(c*255) for c in colorsys.hsv_to_rgb(h%1,s,v))
    top=color(hue,.65*(.30 if light else .9),.97 if light else .52)
    bottom=color(hue+.07,.65*(.22 if light else .8),.90 if light else .14)
    return dict(title=str(state.get('title') or '')[:512], artist=str(state.get('artist') or '')[:512],
                visible=bool(state.get('app') and str(state.get('title') or '').strip())
                        and (playing or not cfg.get('obs_hide_paused', False)),
                theme=cfg.get('obs_theme','dark'), accent=accent,bg_top=top,bg_bottom=bottom,
                font=max(16, min(40, int(cfg.get('obs_font',24)))), cover=bool(cfg.get('obs_cover',True)))


class OverlayServer:
    def __init__(self):
        self.server = self.thread = None
        self.url = ''
        self.error = ''
        self.lock = threading.Lock()
        self.snapshot = b'{}'
        self.cover = b''
        self.cover_version = 0

    def publish(self, data, cover=None):
        with self.lock:
            if cover is not None and cover != self.cover:
                self.cover = cover
                self.cover_version += 1
            data = dict(data, cover_version=self.cover_version if self.cover else 0)
            self.snapshot = json.dumps(data, ensure_ascii=False).encode('utf-8')

    def start(self, token, port=17843):
        if self.server and self.thread and self.thread.is_alive():
            return True
        if self.server:
            self.stop()
        if not token or not str(token).isalnum():
            self.error = 'Некорректная ссылка OBS'
            return False
        owner = self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args): pass
            def do_GET(self):
                path = urlsplit(self.path).path
                with owner.lock:
                    mapping = {f'/{token}/overlay':('text/html; charset=utf-8',HTML_BYTES),
                               f'/{token}/state':('application/json; charset=utf-8',owner.snapshot),
                               f'/{token}/cover.png':('image/png',owner.cover)}
                    result = mapping.get(path)
                if result is None:
                    self.send_error(404)
                    return
                kind, body = result
                self.send_response(200)
                self.send_header('Content-Type',kind)
                self.send_header('Content-Length',str(len(body)))
                self.send_header('Cache-Control','no-store')
                self.send_header('X-Content-Type-Options','nosniff')
                self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self'; connect-src 'self'")
                self.end_headers()
                try: self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError): pass
            def setup(self):
                super().setup()
                self.connection.settimeout(3)
        try:
            # Stable port: never silently change the URL already entered in OBS.
            self.server = LocalServer(('127.0.0.1',int(port)),Handler)
            self.server.daemon_threads = True
            self.url = f'http://127.0.0.1:{self.server.server_port}/{token}/overlay'
            self.thread = threading.Thread(target=self.server.serve_forever,kwargs={'poll_interval':.1},name='h1r0-obs',daemon=True)
            self.thread.start()
            self.error = ''
            return True
        except OSError:
            self.server = None
            self.error = 'Порт OBS занят — закройте другую копию'
            return False

    def pause(self):
        """Hide and clear OBS content without re-binding the socket on the next toggle."""
        with self.lock:
            self.cover = b''
            self.cover_version += 1
            self.snapshot = b'{"title":"","artist":"","visible":false,"cover":false,"cover_version":0,"font":24}'

    def stop(self):
        if self.server:
            if self.thread and self.thread.is_alive():
                self.server.shutdown()
            self.server.server_close()
            if self.thread and self.thread.is_alive():
                self.thread.join(timeout=1)
        self.server = self.thread = None
        self.url = ''
        self.cover = b''
        self.snapshot = b'{}'
