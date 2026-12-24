"""Local NovaDesk Parrot web workspace. UI never exposes credentials or private history."""
from __future__ import annotations
import json, os, secrets, threading, time, sys, shutil, subprocess, webbrowser, urllib.parse
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from core import Assistant, Result, Source, parse, language, account_map, provider_credentials, PROVIDERS, test_provider, quote, write_settings, safe_url, MODELS
from voice import Voice
STATIC=Path(__file__).resolve().parent/"web"
class Workspace:
    def __init__(self):
        self.bot=Assistant();self.voice=Voice();self.lock=threading.RLock();self.sessions=[];self.active=0
        self.lang=self.bot.settings.get("language","en");self.speech=True;self.wake=False;self.listening=False;self.busy=False;self.polling=False;self.closed=False
        self.activity=[];self.setup_busy=False;self.last_seen=time.monotonic();self.new_session()
    def log(self,text):
        self.activity.append({"time":time.strftime("%H:%M"),"text":text});self.activity=self.activity[-40:]
    def session(self):return self.sessions[self.active]
    def save_context(self):
        if self.sessions:
            s=self.session();s["sources"]=list(self.bot.sources);s["search"]=self.bot.last_search
    def new_session(self):
        with self.lock:
            if self.busy or self.listening or self.polling:raise ValueError("Stop or finish the current request first.")
            self.save_context()
            self.sessions.append({"id":secrets.token_hex(6),"title":"New conversation","messages":[],"sources":[],"search":None})
            self.active=len(self.sessions)-1;self.bot.sources=[];self.bot.last_search=None
            self.session()["messages"].append({"role":"assistant","text":self.bot.help(self.lang).text})
    def select(self,ident):
        with self.lock:
            if self.busy or self.listening or self.polling:raise ValueError("Stop or finish the current request first.")
            i=next((i for i,s in enumerate(self.sessions) if s["id"]==ident),None)
            if i is None:raise ValueError("Conversation not found.")
            self.save_context();self.active=i;s=self.session();self.bot.sources=list(s["sources"]);self.bot.last_search=s["search"]
    def state(self):
        with self.lock:
            self.last_seen=time.monotonic()
            p=self.voice.process;speaking=p is not None and p.poll() is None
            mode="speaking" if speaking else "listening" if self.listening and not self.voice.cancel.is_set() else "working" if self.busy or self.polling else "idle"
            s=self.session()
            return {"sessions":[{"id":x["id"],"title":x["title"]} for x in self.sessions],"active":s["id"],"messages":list(s["messages"]),"sources":[{"title":x.title,"label":x.label,"url":x.url} for x in s["sources"]],"activity":list(self.activity),"mode":mode,"wake":self.wake,"speech":self.speech,"lang":self.lang,"level":float(self.voice.level) if mode=="listening" else 0.,"provider":self.bot.settings.get("ai_provider","None"),"watch":[{"symbol":k,"alerts":v} for k,v in self.bot.settings.get("watch",{}).items()],"models_ready":(MODELS/"whisper/model.bin").exists()}
    def settings_state(self):
        with self.lock:
            a=account_map(self.bot.settings)
            return {"provider":self.bot.settings.get("ai_provider","None"),"accounts":{k:{"configured":bool(v["key"]),"model":v["model"]} for k,v in a.items()},"market_configured":bool(self.bot.settings.get("twelve_key")),"city":self.bot.settings.get("city",""),"lang":self.lang}
    def change_settings(self,d):
        with self.lock:
            if self.busy or self.polling:raise ValueError("Finish the current request before changing settings.")
            provider=str(d.get("provider","None"))
            if provider not in ("None",*PROVIDERS):raise ValueError("Invalid provider.")
            accounts=account_map(self.bot.settings)
            if provider in PROVIDERS:
                a=accounts.setdefault(provider,{"key":"","model":""})
                if d.get("key"):a["key"]=str(d["key"]).strip()[:500]
                if d.get("clear_key"):a["key"]=""
                a["model"]=str(d.get("model","")).strip()[:200]
            self.bot.settings.update({"ai_provider":provider,"ai_accounts":accounts,"city":str(d.get("city","")).strip()[:120]})
            self.bot.settings.pop("ai_key",None);self.bot.settings.pop("ai_model",None)
            if d.get("market_key"):self.bot.settings["twelve_key"]=str(d["market_key"]).strip()[:500]
            if d.get("clear_market"):self.bot.settings["twelve_key"]=""
            write_settings(self.bot.settings)
        return self.settings_state()
    def check_provider(self,d):
        provider=d.get("provider")
        if d.get("type")=="market":
            q=quote("AAPL",d.get("key") or self.bot.settings.get("twelve_key",""));return {"message":"Market API connected · AAPL · "+q["time"]}
        if provider not in PROVIDERS:raise ValueError("Choose a provider.")
        a=account_map(self.bot.settings)
        if d.get("key"):a[provider]={"key":str(d["key"]).strip()[:500],"model":str(d.get("model",""))[:200]}
        ids=test_provider({"ai_provider":provider,"ai_accounts":a})
        return {"message":f"Connected · {len(ids)} models","models":ids}
    def set_lang(self,lang):
        if lang not in ("en","es"):raise ValueError("Choose English or Spanish.")
        with self.lock:self.lang=lang;self.bot.settings["language"]=lang;write_settings(self.bot.settings)
    def send(self,text,lang=None,from_voice=False):
        text=str(text).strip()[:3000]
        if not text:return
        with self.lock:
            if self.busy or self.polling:raise ValueError("Please wait for the current task.")
            if self.listening and not from_voice:self.voice.stop()
            elif not self.listening and not from_voice:self.voice.reset()
            self.busy=True;self.lang=lang if lang in ("en","es") else language(text,self.lang);lang=self.lang;s=self.session()
            if s["title"]=="New conversation":s["title"]=" ".join(text.split())[:38]
            s["messages"].append({"role":"user","text":text});self.log("Skill: "+parse(text).kind)
            should_speak=self.speech
        def run():
            try:r=self.bot.run(text,lang)
            except (ValueError,RuntimeError) as e:r=Result(str(e))
            except Exception:r=Result("Service temporarily unavailable. / Servicio no disponible.")
            with self.lock:
                s["messages"].append({"role":"assistant","text":r.text})
                if r.sources:s["sources"]=r.sources
                s["search"]=self.bot.last_search;self.log("Result received")
            if should_speak and not self.voice.cancel.is_set():
                try:self.voice.speak(r.speak or r.text,lang)
                except Exception:
                    with self.lock:self.log("Voice output unavailable — text is available")
            with self.lock:
                self.busy=False
                if self.wake and not self.listening and not self.closed:self.start_listening(True)
        threading.Thread(target=run,daemon=True).start()
    def start_listening(self,wake=False):
        with self.lock:
            if self.closed or self.busy or self.listening or self.polling:return
            self.voice.reset();self.listening=True
        def run():
            try:text,lang=self.voice.wait_for_wake() if wake else self.voice.listen_once()
            except Exception:
                with self.lock:self.listening=False;self.wake=False;self.log("Microphone or voice setup unavailable")
                return
            with self.lock:
                self.listening=False
                if self.closed:return
                if self.voice.cancel.is_set():
                    if self.wake and not self.busy and not self.polling:self.start_listening(True)
                    return
                if text and lang in ("en","es") and not self.busy and not self.polling:self.send(text,lang,True);return
                if self.wake and not self.busy:self.start_listening(True)
        threading.Thread(target=run,daemon=True).start()
    def stop_voice(self):
        with self.lock:self.wake=False;self.voice.stop();self.log("Microphone stopped")
    def toggle_wake(self):
        with self.lock:
            if self.wake:self.stop_voice();return
            self.wake=True;self.start_listening(True)
    def poll(self):
        with self.lock:
            if self.busy or self.polling:return
            if self.listening:self.voice.stop()
            self.polling=True
        def run():
            try:rows=self.bot.poll_alerts()
            except Exception:rows=[]
            with self.lock:
                for q,a in rows:self.session()["messages"].append({"role":"assistant","text":f"PRICE ALERT / ALERTA: {q['symbol']} {q['price']:.8g} {q['currency']} · {a['direction']} {a['target']} · {q['time']}"})
                self.polling=False;self.log("Price alert check complete")
                if self.wake and not self.listening and not self.closed:self.start_listening(True)
        threading.Thread(target=run,daemon=True).start()
    def open_source(self,i):
        s=self.session()["sources"]
        if not isinstance(i,int) or not 0<=i<len(s) or not safe_url(s[i].url):raise ValueError("Source unavailable.")
        if not webbrowser.open(s[i].url,new=2):raise RuntimeError("Browser unavailable.")
    def setup_voice(self):
        with self.lock:
            if self.setup_busy:return
            self.setup_busy=True
        def run():
            with self.lock:self.log("Setting up offline voice models")
            try:
                if sys.prefix==sys.base_prefix:raise RuntimeError("Run the first-time setup first.")
                subprocess.run([sys.executable,"-m","pip","install","-r",str(STATIC.parent/"requirements-voice.txt")],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=600)
                subprocess.run([sys.executable,str(STATIC.parent/"setup_voice.py")],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=600)
                with self.lock:self.log("Offline voice models ready")
            except Exception:
                with self.lock:self.log("Voice setup failed; see README")
            finally:
                with self.lock:self.setup_busy=False
        threading.Thread(target=run,daemon=True).start()
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass # avoid query, secret, or local data logging
    def good_host(self):return self.headers.get("Host")==f"127.0.0.1:{self.server.server_port}"
    def auth(self):
        origin=self.headers.get("Origin")
        return self.good_host() and secrets.compare_digest(self.headers.get("X-Nova-Session",""),self.server.token) and (not origin or origin==f"http://127.0.0.1:{self.server.server_port}") and self.headers.get("Sec-Fetch-Site")!="cross-site"
    def reply(self,status,data,typ="application/json"):
        if isinstance(data,dict):data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status);self.send_header("Content-Type",typ);self.send_header("Content-Length",str(len(data)));self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.send_header("Referrer-Policy","no-referrer");self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'");self.end_headers();self.wfile.write(data)
    def do_GET(self):
        if not self.good_host():return self.reply(403,{"error":"Access denied"})
        path=urllib.parse.urlsplit(self.path).path
        if path in ("/api/state","/api/settings"):
            if not self.auth():return self.reply(403,{"error":"Access denied"})
            return self.reply(200,self.server.app.state() if path=="/api/state" else self.server.app.settings_state())
        names={"/":("index.html","text/html; charset=utf-8"),"/app.css":("app.css","text/css"),"/app.js":("app.js","application/javascript"),"/icon.svg":("icon.svg","image/svg+xml")}
        if path not in names:return self.reply(404,{"error":"Not found"})
        f,typ=names[path];return self.reply(200,(STATIC/f).read_bytes(),typ)
    def do_POST(self):
        if not self.auth():return self.reply(403,{"error":"Access denied"})
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<=n<16_384 or self.headers.get("Content-Type","").split(";")[0]!="application/json":raise ValueError("Invalid payload.")
            d=json.loads(self.rfile.read(n));a=self.server.app;path=urllib.parse.urlsplit(self.path).path
            if not isinstance(d,dict):raise ValueError("Invalid payload.")
            if path=="/api/chat":a.send(d.get("text",""))
            elif path=="/api/new":a.new_session()
            elif path=="/api/select":a.select(d.get("id"))
            elif path=="/api/lang":a.set_lang(d.get("lang"))
            elif path=="/api/settings":return self.reply(200,a.change_settings(d))
            elif path=="/api/test-provider":return self.reply(200,a.check_provider(d))
            elif path=="/api/mic":a.start_listening()
            elif path=="/api/wake":a.toggle_wake()
            elif path=="/api/stop":a.stop_voice()
            elif path=="/api/speech":a.speech=bool(d.get("enabled"))
            elif path=="/api/source":a.open_source(d.get("index"))
            elif path=="/api/alerts":a.poll()
            elif path=="/api/setup-voice":a.setup_voice()
            elif path=="/api/quit":
                a.stop_voice();a.closed=True;threading.Thread(target=self.server.shutdown,daemon=True).start()
            else:return self.reply(404,{"error":"Not found"})
            return self.reply(200,{"ok":True})
        except (ValueError,RuntimeError) as e:return self.reply(400,{"error":str(e)})
        except Exception:return self.reply(500,{"error":"Request unavailable."})
def create_server(app=None):
    s=ThreadingHTTPServer(("127.0.0.1",0),Handler);s.app=app or Workspace();s.token=secrets.token_urlsafe(32);return s
def main():
    s=create_server()
    def watchdog():
        while not s.app.closed:
            time.sleep(5)
            if time.monotonic()-s.app.last_seen>35 and (s.app.wake or s.app.listening):
                s.app.stop_voice()
            if time.monotonic()-s.app.last_seen>120:
                s.app.closed=True;s.shutdown();break
    threading.Thread(target=watchdog,daemon=True).start()
    url=f"http://127.0.0.1:{s.server_port}/#{s.token}"
    try:
        for executable in ("brave-browser","brave","chromium","google-chrome","google-chrome-stable"):
            path=shutil.which(executable)
            if path:
                subprocess.Popen([path,"--app="+url],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
                break
        else:
            if not webbrowser.open(url,new=1):raise RuntimeError("No supported browser found. Use the classic local desktop interface.")
        s.serve_forever()
    finally:s.app.closed=True;s.app.stop_voice();s.server_close()
if __name__=="__main__":main()
