"""NovaDesk Parrot: separate, read-only skills for a bilingual voice assistant."""
from __future__ import annotations
import json, os, re, shutil, subprocess, time, unicodedata, urllib.request, urllib.parse, webbrowser, tempfile, ipaddress, math
from pathlib import Path
from dataclasses import dataclass, field


BASE = Path(os.environ.get("XDG_CONFIG_HOME", Path.home()/".config"))/"novadesk-parrot"
DATA = Path(os.environ.get("XDG_DATA_HOME", Path.home()/".local/share"))/"novadesk-parrot"
MODELS = DATA/"models"
DATE_FMT = "%Y-%m-%d %H:%M:%S UTC"
def now(): return time.strftime(DATE_FMT, time.gmtime())
def clean(value, limit=180): return " ".join(str(value or "").split())[:limit]
def fold(text): return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c))
def public_topic(q):
    q = clean(q, 300)
    if not 2 <= len(q) <= 240 or re.search(r"https?://|[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}|(?:token|password|api[_ -]?key)\s*[:=]|\b(?:nvapi-|sk-|Bearer\s+)|/home/|~\/|\b\d{3}-\d{2}-\d{4}\b",q,re.I):
        raise ValueError("Enter a short public topic without credentials, private links or identifiers.")
    return q
def safe_url(url):
    if not isinstance(url,str) or len(url)>1200 or any(ord(c)<32 for c in url):return ""
    try:
        u=urllib.parse.urlsplit(url)
        host=(u.hostname or "").lower().rstrip(".")
        if u.scheme not in ("https","http") or u.username or u.password or "." not in host:return ""
        if host.endswith((".local",".localhost",".internal",".lan",".home",".test")):return ""
        try:ipaddress.ip_address(host);return ""
        except ValueError:pass
        if re.fullmatch(r"[0-9.]+",host):return ""
        return url
    except (ValueError,TypeError):return ""

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        # A credential-bearing request must never forward headers or query strings to a different host.
        return None
def get_json(base, params):
    url=base+"?"+urllib.parse.urlencode(params)
    req=urllib.request.Request(url,headers={"User-Agent":"NovaDesk-Parrot/0.1","Accept":"application/json"})
    opener=urllib.request.build_opener(NoRedirect())
    try:
        with opener.open(req,timeout=15) as res:
            return json.loads(res.read(512_000))
    except Exception:raise RuntimeError("Data provider unavailable. Check network and settings.") from None

def read_settings():
    try:
        path=BASE/"settings.json"
        if path.is_symlink():return {}
        result=json.loads(path.read_text())
        if isinstance(result,dict):return result
    except (OSError, ValueError):pass
    return {}
def write_settings(data):
    BASE.mkdir(mode=0o700,parents=True,exist_ok=True)
    if BASE.is_symlink():raise ValueError("Settings folder must not be a symbolic link.")
    fd,temp=tempfile.mkstemp(prefix=".settings-",suffix=".tmp",dir=BASE)
    try:
        with os.fdopen(fd,"w") as f:
            json.dump(data,f,ensure_ascii=False,indent=2)
            f.flush();os.fsync(f.fileno())
        os.chmod(temp,0o600)
        os.replace(temp,BASE/"settings.json")
    finally:
        Path(temp).unlink(missing_ok=True)
@dataclass
class Source:
    title:str
    url:str
    label:str=""
@dataclass
class Result:
    text:str
    sources:list[Source]=field(default_factory=list)
    speak:str=""
@dataclass
class Intent:
    kind:str
    arg:str=""
    action:str=""
    number:float|None=None

def language(text, fallback="en"):
    word=set(re.findall(r"[a-z]+",fold(text)))
    es={"hola","noticias","clima","tiempo","precio","abre","busca","mercado","dime","que","alerta","espanol","vigila","fuente","fuentes","accion","acciones","temperatura","estado","navegador","carpeta","seguimiento","muestra","resumen","gracias","ayuda","pronostico","espana"}
    en={"hello","weather","news","price","open","search","tell","market","watch","alert","source","english","status","browser","files","help","forecast","show","summary","thanks"}
    a,b=len(es&word),len(en&word)
    return "es" if a>b else "en" if b>a else fallback

def strip_wake(text):
    m=re.match(r"^\s*(?:(?:hey|hola|ok(?:ay)?|oye)\s+)?nova\s*desk\b[\s,:.!?-]*(.*)$",text,re.I)
    return m.group(1).strip() if m else None

def parse(text):
    text=text.strip(); stripped=strip_wake(text)
    if stripped is not None:text=stripped
    low=fold(text).strip(" .!?¿¡")
    low=re.sub(r"^(?:please|can you|could you|could you please|por favor|puedes|podrias|dime|dame)\s+","",low)
    low=re.sub(r"^(?:show me|tell me|muestrame|dime)\s+(?:the |el |la |las )?","",low)
    if not low:return Intent("help")
    if re.search(r"\b(buy|sell|place an order|execute (?:a )?trade|comprar|compra|vender|vende|ejecuta(?:r)? (?:una )?orden|brokerage|trade for me)\b",low):return Intent("no_trade")
    m=re.fullmatch(r"(?:open|show|abre|abrir|muestra|mostrar)\s+(?:the |la |el )?(?:source|fuente|link|enlace)\s*([1-9])?",low)
    if m:return Intent("source",number=float(m.group(1) or 1))
    if low in ("sources","fuentes","show sources","muestra fuentes","summarize","summary","resumen","resume","summarize that","resume eso"):return Intent("summary")
    m=re.match(r"^(?:weather|forecast|temperature|clima|tiempo|pronostico|temperatura)(?:\s+(?:in|for|en|de))?\s*(.*)$",low)
    if not m:m=re.match(r"^(?:what(?:'s| is) the weather|como esta el clima|que tiempo hace)(?:\s+(?:in|for|en|de))?\s*(.*)$",low)
    if m:return Intent("weather",m.group(1).strip())
    m=re.match(r"^(?:news(?: about| on)?|latest news(?: about| on)?|market news(?: about)?|noticias(?: sobre| de)?|ultimas noticias(?: de| sobre)?|noticias del mercado(?: de| sobre)?|look for the news about)\s*(.*)$",low)
    if m:return Intent("news",m.group(1).strip() or "financial markets")
    m=re.match(r"^(?:search(?: the web)?(?: for)?|look up|busca(?:r)?(?: en internet)?)\s+(.+)$",low)
    if m:return Intent("web",m.group(1).strip())
    m=re.fullmatch(r"(?:price(?: of)?|quote(?: for)?|precio(?: de)?|cotizacion(?: de)?)\s+([a-z0-9./:-]{1,20})",low)
    if m:return Intent("quote",m.group(1).upper())
    m=re.fullmatch(r"(?:watch|track|follow|vigila|sigue)\s+([a-z0-9./:-]{1,20})",low)
    if m:return Intent("watch",m.group(1).upper())
    m=re.fullmatch(r"(?:alert|alerta)\s+([a-z0-9./:-]{1,20})\s+(above|below|sobre|debajo(?: de)?|por encima de|por debajo de)\s+(\d+(?:\.\d+)?)",low)
    if m:return Intent("alert",m.group(1).upper(),"above" if m.group(2) in ("above","sobre","por encima de") else "below",float(m.group(3)))
    m=re.fullmatch(r"(?:unwatch|stop watching|deja de seguir|quita)\s+([a-z0-9./:-]{1,20})",low)
    if m:return Intent("unwatch",m.group(1).upper())
    if low in ("watchlist","watch list","lista","lista de seguimiento"):return Intent("watchlist")
    for k, vals in {"browser":["browser","navegador"],"brave":["brave"],"firefox":["firefox"],"chrome":["chrome"],"files":["files","file manager","archivos","dolphin","carpeta"],"settings":["settings","system settings","configuracion","ajustes"],"calculator":["calculator","calculadora"]}.items():
        if re.fullmatch(r"(?:open|launch|abre|abrir|inicia)\s+(?:the |el |la )?(?:"+"|".join(vals)+")",low):return Intent("desktop",k)
    if low in ("device status","system status","show my device status","status","estado","estado del sistema","estado del equipo"):return Intent("status")
    return Intent("help" if low in ("hi","hello","hola","help","ayuda","what can you do","que puedes hacer") else "chat",text)

def news_rss(q,lang):
    import xml.etree.ElementTree as ET
    locale={"hl":"es-ES","gl":"ES","ceid":"ES:es"} if lang=="es" else {"hl":"en-US","gl":"US","ceid":"US:en"}
    url="https://news.google.com/rss/search?"+urllib.parse.urlencode({"q":q+" when:7d",**locale})
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"NovaDesk-Parrot/0.1"}),timeout=12) as r:
        root=ET.fromstring(r.read(512_000))
    sources=[];lines=[]
    for item in root.findall(".//item")[:8]:
        title=clean(item.findtext("title"),160);u=safe_url(item.findtext("link"));source=clean(item.findtext("source"),70);date=clean(item.findtext("pubDate"),35)
        if not title or not u:continue
        sources.append(Source(title,u,source+" · "+date));lines.append(f"{len(sources)}. {title}\n    {source} · {date}")
        if len(sources)>=5:break
    if not sources:raise RuntimeError("No recent headlines.")
    lab="Titulares recientes (Google News; no verificados individualmente)" if lang=="es" else "Recent headlines (Google News; not individually verified)"
    return Result(lab+"\n\n"+"\n\n".join(lines),sources,("Encontré "+str(len(sources))+" noticias. Primera: " if lang=="es" else f"I found {len(sources)} headlines. First: ")+sources[0].title)
def search(q,kind,lang):
    q=public_topic(q)
    if kind=="news":
        try:return news_rss(q,lang)
        except Exception:pass
    from ddgs import DDGS
    providers=[("bing","Bing News"),("duckduckgo","DuckDuckGo News")] if kind=="news" else [("bing","Bing"),("google","Google")]
    for backend,label in providers:
        try:
            d=DDGS(timeout=8)
            raw=d.news(q,max_results=5,backend=backend,timelimit="m",region="es-es" if lang=="es" else "us-en") if kind=="news" else d.text(q,max_results=5,backend=backend,region="es-es" if lang=="es" else "us-en")
            sources=[];lines=[];seen=set()
            for row in raw:
                u=safe_url(row.get("url") or row.get("href")); title=clean(row.get("title"),145)
                if not u or not title or u in seen:continue
                seen.add(u); source=clean(row.get("source") or urllib.parse.urlsplit(u).hostname,70);date=clean(row.get("date"),30)
                sources.append(Source(title,u,source+" "+date));lines.append(f"{len(sources)}. {title} — {source} {date}\n{clean(row.get('body'),240)}")
            if sources:
                pre="Resultados de búsqueda (no verificados individualmente)" if lang=="es" else "Search results (not individually verified)"
                return Result(f"{pre} · {label}\n\n"+"\n\n".join(lines),sources,("Encontré "+str(len(sources))+" fuentes. Primero: " if lang=="es" else f"I found {len(sources)} sources. First: ")+sources[0].title)
        except Exception:continue
    raise RuntimeError("Public search temporarily unavailable.")
WMO={0:("Clear","Despejado"),1:("Mostly clear","Mayormente despejado"),2:("Partly cloudy","Parcialmente nublado"),3:("Overcast","Nublado"),45:("Fog","Niebla"),48:("Fog","Niebla"),51:("Drizzle","Llovizna"),61:("Rain","Lluvia"),63:("Rain","Lluvia"),65:("Heavy rain","Lluvia intensa"),71:("Snow","Nieve"),73:("Snow","Nieve"),75:("Heavy snow","Nieve intensa"),80:("Showers","Chubascos"),95:("Thunderstorm","Tormenta")}
def weather(place,lang):
    if not place:raise ValueError("Specify a city, e.g. weather in Madrid / clima en Madrid.")
    place=public_topic(place)
    geo=get_json("https://geocoding-api.open-meteo.com/v1/search",{"name":place,"count":1,"language":lang,"format":"json"})
    rows=geo.get("results") or []
    if not rows:raise ValueError("City not found. Try a city name.")
    g=rows[0]
    d=get_json("https://api.open-meteo.com/v1/forecast",{"latitude":g["latitude"],"longitude":g["longitude"],"current":"temperature_2m,apparent_temperature,weather_code,wind_speed_10m","daily":"temperature_2m_max,temperature_2m_min,precipitation_probability_max","timezone":"auto","forecast_days":2})
    cur=d["current"];daily=d["daily"];loc=", ".join(str(g[k]) for k in ("name","admin1","country") if g.get(k))
    code=cur["weather_code"];desc=WMO.get(code,("Weather code "+str(code),"Código meteorológico "+str(code)))[lang=="es"]
    text=(f"{loc}: {cur['temperature_2m']} °C, {desc}.\nSensación {cur['apparent_temperature']} °C · Viento {cur['wind_speed_10m']} km/h.\nHoy: {daily['temperature_2m_min'][0]}–{daily['temperature_2m_max'][0]} °C, lluvia {daily['precipitation_probability_max'][0]}%.\nHora local: {cur['time']}." if lang=="es" else f"{loc}: {cur['temperature_2m']} °C, {desc}.\nFeels like {cur['apparent_temperature']} °C · Wind {cur['wind_speed_10m']} km/h.\nToday: {daily['temperature_2m_min'][0]}–{daily['temperature_2m_max'][0]} °C, rain {daily['precipitation_probability_max'][0]}%.\nLocal time: {cur['time']}.")
    return Result(text,[Source("Open-Meteo weather model","https://open-meteo.com/en/docs","Open-Meteo")],text)

def normalize_symbol(s):
    s=s.strip().upper()
    if not re.fullmatch(r"[A-Z0-9./:-]{1,20}",s):raise ValueError("Invalid market symbol.")
    return s
def quote(symbol,key):
    symbol=normalize_symbol(symbol)
    if not key:raise ValueError("Set your own Twelve Data API key in Settings. No brokerage login or trading permission needed.")
    # Official, read-only quote API. The provider's plan determines latency.
    try:d=get_json("https://api.twelvedata.com/quote",{"symbol":symbol,"apikey":key})
    except Exception:raise RuntimeError("Quote connection failed. Check the key and network.") from None
    if d.get("status")=="error":raise RuntimeError("Quote unavailable or provider quota reached. Check your API key and plan.")
    price=float(d["close"])
    if not math.isfinite(price) or price<0:raise RuntimeError("Provider returned an invalid quote.")
    stamp=d.get("datetime") or "provider timestamp unavailable"
    if d.get("timestamp"):
        try:stamp=time.strftime(DATE_FMT,time.gmtime(float(d["timestamp"])))
        except (ValueError,TypeError,OverflowError):pass
    return {"symbol":symbol,"price":price,"currency":clean(d.get("currency"),15),"time":str(stamp),"exchange":clean(d.get("exchange"),40),"market_open":d.get("is_market_open"),"source":"Twelve Data"}
def quote_result(q,lang):
    label="Último precio del proveedor" if lang=="es" else "Latest provider quote"
    warning="Puede tener retraso; verifica antes de decidir." if lang=="es" else "May be delayed; verify before making a decision."
    text=f"{q['symbol']} · {label}: {q['price']:.8g} {q['currency']}\n{q['exchange']} · {q['time']}\n{warning}"
    return Result(text,[Source("Twelve Data market data","https://twelvedata.com/","Twelve Data")],text)
def desktop_open(kind):
    apps={"brave":["brave-browser","brave"],"firefox":["firefox","firefox-esr"],"chrome":["google-chrome","google-chrome-stable","chromium"],"files":["dolphin","thunar","nautilus"],"settings":["systemsettings","systemsettings6","xfce4-settings-manager"],"calculator":["kcalc","galculator","gnome-calculator"]}
    if kind=="browser" and webbrowser.open("about:blank",new=2):return
    for exe in apps.get(kind,[]):
        p=shutil.which(exe)
        if p:subprocess.Popen([p],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True);return
    if kind=="files" and shutil.which("xdg-open"):subprocess.Popen(["xdg-open",str(Path.home())],start_new_session=True);return
    raise RuntimeError("No supported desktop application was found.")
def device_status(lang):
    mem={}
    try:
        for l in Path("/proc/meminfo").read_text().splitlines():
            a,b=l.split(":",1);mem[a]=int(b.split()[0])
    except OSError:pass
    free=shutil.disk_usage(Path.home()).free/(1024**3)
    return Result((f"{os.cpu_count()} hilos de CPU · RAM disponible {mem.get('MemAvailable',0)/1048576:.1f} GiB · Almacenamiento libre {free:.1f} GiB" if lang=="es" else f"{os.cpu_count()} CPU threads · Available RAM {mem.get('MemAvailable',0)/1048576:.1f} GiB · Free storage {free:.1f} GiB"))
def threshold_hit(price,direction,target):return price>=target if direction=="above" else price<=target


PROVIDERS={
    "NVIDIA":("https://integrate.api.nvidia.com/v1","nvidia/nemotron-3.5-lightning-30b-a3b"),
    "OpenAI":("https://api.openai.com/v1","gpt-4.1-mini"),
}
def account_map(settings):
    result={}
    accounts=settings.get("ai_accounts",{})
    if isinstance(accounts,dict):
        for provider in PROVIDERS:
            account=accounts.get(provider)
            if isinstance(account,dict):
                result[provider]={"key":str(account.get("key") or ""),"model":str(account.get("model") or "")}
    legacy=settings.get("ai_provider")
    if legacy in PROVIDERS and legacy not in result and settings.get("ai_key"):
        result[legacy]={"key":str(settings["ai_key"]),"model":str(settings.get("ai_model") or "")}
    return result
def provider_credentials(settings,provider=None):
    selected=provider or settings.get("ai_provider","None")
    if selected not in PROVIDERS:return {"key":"","model":""}
    a=account_map(settings).get(selected,{})
    return {"key":a.get("key",""),"model":a.get("model") or PROVIDERS[selected][1]}
def provider_request(settings,path,body=None):
    provider=settings.get("ai_provider","None")
    credentials=provider_credentials(settings)
    if provider not in PROVIDERS or not credentials["key"]:raise ValueError("Enter your own AI API key in Settings.")
    if path not in ("/models","/chat/completions"):raise ValueError("Unsupported provider operation.")
    base,_=PROVIDERS[provider]
    req=urllib.request.Request(base+path,headers={"Authorization":"Bearer "+credentials["key"],"Content-Type":"application/json","User-Agent":"NovaDesk-Parrot/0.1"},data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=35) as res:return json.loads(res.read(512_000))
    except Exception:raise RuntimeError("AI provider connection failed. Check the key, model availability and quota.") from None
def test_provider(settings):
    data=provider_request(settings,"/models")
    models=[clean(x.get("id"),160) for x in data.get("data",[]) if isinstance(x,dict) and x.get("id")]
    return models
def ask_model(settings,text,lang):
    provider=settings.get("ai_provider","None")
    if provider not in PROVIDERS or not provider_credentials(settings)["key"]:return None
    model=provider_credentials(settings)["model"]
    data=provider_request(settings,"/chat/completions",{"model":model,"messages":[{"role":"system","content":"You are NovaDesk, a bilingual English/Spanish desktop research assistant. Answer in "+("Spanish" if lang=="es" else "English")+". Be brief. You have no live tool access in this conversation. Do not claim you checked current prices, weather or news. Guide users to ask the dedicated skills. Do not execute transactions or provide instructions that claim to trade."},{"role":"user","content":text[:3000]}],"max_tokens":500,"temperature":0.4})
    answer=clean((data.get("choices") or [{}])[0].get("message",{}).get("content"),3000)
    if not answer:raise RuntimeError("Model returned no text.")
    return Result(answer)

class Assistant:
    def __init__(self):
        self.settings=read_settings();self.sources=[];self.last_search=None;self.alert_cursor=0
        self.settings.setdefault("watch",{});self.settings.setdefault("language","en")
    def help(self,lang):
        return Result("Hola. Pídeme: clima en Madrid · noticias sobre los mercados · precio AAPL · sigue BTC/USD · alerta AAPL sobre 200 · abre navegador · abre fuente 1 · estado del sistema. Solo información; no opero." if lang=="es" else "Hello. Ask me: weather in Madrid · news about markets · price AAPL · watch BTC/USD · alert AAPL above 200 · open browser · open source 1 · device status. Research only, no trading.")
    def run(self,text,lang):
        i=parse(text)
        if i.kind=="no_trade":return Result("No ejecuto operaciones ni órdenes financieras." if lang=="es" else "I can research markets, but I do not execute trades or financial orders.")
        if i.kind=="weather":r=weather(i.arg or self.settings.get("city",""),lang)
        elif i.kind in ("news","web"):r=search(i.arg,i.kind,lang);self.last_search=r
        elif i.kind=="quote":r=quote_result(quote(i.arg,self.settings.get("twelve_key","")),lang)
        elif i.kind=="desktop":desktop_open(i.arg);r=Result("Aplicación abierta." if lang=="es" else "Application launched.")
        elif i.kind=="status":r=device_status(lang)
        elif i.kind=="source":
            index=int(i.number or 1)-1
            if not 0<=index<len(self.sources):return Result("No hay esa fuente." if lang=="es" else "That source is not available.")
            source=self.sources[index]
            if not safe_url(source.url):raise ValueError("Unsupported source link.")
            if not webbrowser.open(source.url,new=2):raise RuntimeError("Browser launch failed.")
            return Result(("Abriendo " if lang=="es" else "Opening ")+source.title,[source])
        elif i.kind=="summary":
            if not self.last_search:return Result("Primero busca un tema." if lang=="es" else "Search for a topic first.")
            last=self.last_search
            provider=self.settings.get("ai_provider","None")
            if provider in PROVIDERS and provider_credentials(self.settings)["key"]:
                # The material is limited to public headlines/snippets and only sent on explicit summary request.
                instruction=("Resume estos titulares en tres puntos, menciona números de fuente, no inventes hechos. " if lang=="es" else "Summarize these public headlines in three short points, cite source numbers, do not invent facts. ")
                try:r=ask_model(self.settings,instruction+last.text,lang);r.sources=last.sources
                except Exception:r=last
            else:
                r=Result(("Resumen de titulares (no es análisis verificado): " if lang=="es" else "Headline digest (not verified analysis): ")+"\n"+"\n".join(f"• {s.title}" for s in last.sources[:3]),last.sources)
        elif i.kind in ("watch","alert","unwatch","watchlist"):
            w=self.settings["watch"]
            if i.kind=="watchlist":return Result("\n".join(f"{k}: "+", ".join(f"{a['direction']} {a['target']}" for a in v) for k,v in w.items()) or ("Lista vacía." if lang=="es" else "Watchlist is empty."))
            symbol=normalize_symbol(i.arg)
            if i.kind=="unwatch":w.pop(symbol,None)
            else:
                if len(w)>=30 and symbol not in w:raise ValueError("Watchlist limit is 30 symbols.")
                w.setdefault(symbol,[])
                if i.kind=="alert":
                    if len(w[symbol])>=10:raise ValueError("Limit of ten alerts per symbol.")
                    w[symbol].append({"direction":i.action,"target":i.number,"triggered":False})
            write_settings(self.settings)
            r=Result(("Lista actualizada: " if lang=="es" else "Watchlist updated: ")+symbol)
        elif i.kind=="chat":
            # Optional model is intentionally not necessary for the deterministic skills.
            # No secret or private conversation is transmitted to the model.
            if re.search(r"\b(?:nvapi-|sk-|gh[pousr]_)[A-Za-z0-9_-]{12,}|\bBearer\s+\S+|(?:password|api[_ -]?key|token)\s*[:=]\s*\S+",i.arg,re.I):
                return Result("Enter your API key in Settings, not chat." if lang=="en" else "Introduce tu clave API en Ajustes, no en el chat.")
            r=ask_model(self.settings,i.arg,lang) or self.help(lang)
        else:r=self.help(lang)
        if r.sources:self.sources=r.sources
        return r
    def poll_alerts(self):
        key=self.settings.get("twelve_key","")
        if not key:return []
        hits=[]
        symbols=[(s,v) for s,v in self.settings["watch"].items() if any(not a["triggered"] for a in v)]
        if not symbols:return []
        offset=self.alert_cursor%len(symbols)
        batch=(symbols[offset:]+symbols[:offset])[:4]
        self.alert_cursor=(offset+len(batch))%len(symbols)
        for symbol,conditions in batch:
            active=[a for a in conditions if not a["triggered"]]
            if not active:continue
            try:q=quote(symbol,key)
            except Exception:continue
            for a in active:
                if threshold_hit(q["price"],a["direction"],a["target"]):
                    a["triggered"]=True;hits.append((q,a))
        if hits:write_settings(self.settings)
        return hits
