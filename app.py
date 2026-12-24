"""NovaDesk Parrot desktop UI. No privileged service and no network listener."""
from __future__ import annotations
import tkinter as tk, tkinter.ttk as ttk
import threading, queue, time, subprocess, sys, os, webbrowser
from pathlib import Path
from tkinter import messagebox
from core import Assistant, Result, Source, language, parse, PROVIDERS, account_map, provider_credentials, test_provider, quote, safe_url, write_settings, now, MODELS
from voice import Voice
BG="#0d141c";PANEL="#17222e";CARD="#1c2a38";INK="#edf4f5";MUTED="#9bb0bb";ACCENT="#4ed9be";BORDER="#2a4050"
COPY={
"en":{"subtitle":"VOICE RESEARCH DESK  /  PRIVATE EDITION","placeholder":"Ask about markets, weather, news or your desktop…","mic":"🎙 Speak","wake":"Hands-free","stop":"Stop microphone","voice":"Speak replies","send":"Send","settings":"Settings","watch":"Watchlist","welcome":"Hello. I’m NovaDesk.","hint":"Try speaking English or Spanish. Sources will be shown beside each answer.","status":"Ready · microphone off","sources":"Sources","timeline":"ACTIVITY","examples":["Weather in Madrid","News about financial markets","Device status","Open browser"],"busy":"Working…","listen":"Listening locally…","wake_status":"Listening locally for NovaDesk…","alert":"Check price alerts","setup":"Set up offline voice"},
"es":{"subtitle":"ASISTENTE DE INVESTIGACIÓN  /  EDICIÓN PRIVADA","placeholder":"Pregunta por mercados, clima, noticias o tu escritorio…","mic":"🎙 Hablar","wake":"Manos libres","stop":"Detener micrófono","voice":"Leer respuestas","send":"Enviar","settings":"Ajustes","watch":"Seguimiento","welcome":"Hola. Soy NovaDesk.","hint":"Habla en inglés o español. Las fuentes aparecen con la respuesta.","status":"Listo · micrófono apagado","sources":"Fuentes","timeline":"ACTIVIDAD","examples":["Clima en Madrid","Noticias sobre los mercados","Estado del sistema","Abre navegador"],"busy":"Procesando…","listen":"Escuchando localmente…","wake_status":"Escuchando localmente por NovaDesk…","alert":"Comprobar alertas","setup":"Configurar voz offline"}
}
class App:
    def __init__(self,root,preview=False):
        self.root=root;self.bot=Assistant();self.vo=Voice();self.events=queue.Queue()
        self.busy=False;self.listening=False;self.wake=False;self.closing=False;self.polling=False
        self.lang=self.bot.settings.get("language","en")
        if self.lang not in COPY:self.lang="en"
        self.preview=preview
        self.root.title("NovaDesk · Parrot Edition");self.root.geometry("1050x710");self.root.minsize(780,540);self.root.configure(bg=BG)
        self.root.protocol("WM_DELETE_WINDOW",self.close)
        self.langvar=tk.StringVar(value=self.lang);self.speech=tk.BooleanVar(value=True);self.alerts=tk.BooleanVar(value=False)
        self.status=tk.StringVar(value=COPY[self.lang]["status"])
        self.theme()
        self.top=tk.Frame(root,bg=BG,padx=24,pady=16);self.top.pack(fill="x")
        self.brand=tk.Label(self.top,text="✦   NovaDesk",font=("Sans",23,"bold"),fg=INK,bg=BG);self.brand.pack(side="left")
        self.setting_btn=self.button(self.top,"Settings",self.settings);self.setting_btn.pack(side="right",padx=(7,0))
        self.langselect=ttk.Combobox(self.top,textvariable=self.langvar,values=["en","es"],state="readonly",width=5);self.langselect.pack(side="right")
        self.langselect.bind("<<ComboboxSelected>>",lambda e:self.change_lang(self.langvar.get()))
        self.sub=tk.Label(root,font=("Sans",10,"bold"),fg=ACCENT,bg=BG,padx=25);self.sub.pack(anchor="w")
        self.content=tk.Frame(root,bg=BG,padx=24,pady=15);self.content.pack(fill="both",expand=True)
        self.left=tk.Frame(self.content,bg=PANEL,highlightbackground=BORDER,highlightthickness=1);self.left.pack(side="left",fill="both",expand=True,padx=(0,12))
        self.right=tk.Frame(self.content,bg=PANEL,highlightbackground=BORDER,highlightthickness=1,width=260);self.right.pack(side="right",fill="both");self.right.pack_propagate(False)
        self.transcript=tk.Text(self.left,wrap="word",height=6,bg=PANEL,fg=INK,font=("Sans",12),padx=18,pady=18,relief="flat",borderwidth=0,state="disabled")
        self.transcript.tag_config("user",foreground=ACCENT,font=("Sans",11,"bold"),spacing1=12)
        self.transcript.tag_config("assistant",foreground=INK,font=("Sans",12),spacing1=4,spacing3=8)
        self.transcript.tag_config("meta",foreground=MUTED,font=("Sans",10))
        self.transcript.pack(fill="both",expand=True)
        self.examples=tk.Frame(self.left,bg=PANEL);self.examples.pack(fill="x",padx=12,pady=(4,10))
        self.entry=tk.Entry(self.left,bg=CARD,fg=INK,insertbackground=ACCENT,font=("Sans",13),relief="flat",borderwidth=0)
        self.entry.pack(fill="x",padx=15,ipady=10)
        self.entry.bind("<Return>",lambda e:self.submit_entry())
        self.row=tk.Frame(self.left,bg=PANEL);self.row.pack(fill="x",padx=13,pady=13)
        self.micbtn=self.button(self.row,"",self.mic,accent=True);self.micbtn.pack(side="left")
        self.wakebtn=self.button(self.row,"",self.toggle_wake);self.wakebtn.pack(side="left",padx=5)
        self.stopbtn=self.button(self.row,"",self.stop_voice);self.stopbtn.pack(side="left")
        self.sendbtn=self.button(self.row,"",self.submit_entry,accent=True);self.sendbtn.pack(side="right")
        self.statuslabel=tk.Label(self.left,textvariable=self.status,bg=PANEL,fg=MUTED,font=("Sans",10),pady=8);self.statuslabel.pack(anchor="w",padx=13)
        self.source_label=tk.Label(self.right,fg=ACCENT,bg=PANEL,font=("Sans",12,"bold"),pady=13);self.source_label.pack(anchor="w",padx=14)
        self.source_panel=tk.Frame(self.right,bg=PANEL);self.source_panel.pack(fill="x",padx=12,pady=(0,9))
        self.source_scroll=tk.Canvas(self.source_panel,bg=PANEL,height=165,highlightthickness=0,borderwidth=0)
        sb=ttk.Scrollbar(self.source_panel,orient="vertical",command=self.source_scroll.yview)
        self.source_scroll.configure(yscrollcommand=sb.set)
        self.source_scroll.pack(side="left",fill="both",expand=True);sb.pack(side="right",fill="y")
        self.source_frame=tk.Frame(self.source_scroll,bg=PANEL)
        item=self.source_scroll.create_window((0,0),window=self.source_frame,anchor="nw")
        self.source_frame.bind("<Configure>",lambda e:self.source_scroll.configure(scrollregion=self.source_scroll.bbox("all")))
        self.source_scroll.bind("<Configure>",lambda e:self.source_scroll.itemconfigure(item,width=e.width))
        self.watchbtn=self.button(self.right,"",lambda:self.submit("watchlist"));self.watchbtn.pack(fill="x",padx=12,pady=4)
        self.alertbtn=self.button(self.right,"",self.manual_poll);self.alertbtn.pack(fill="x",padx=12,pady=3)
        self.soundcheck=tk.Checkbutton(self.right,text="",variable=self.speech,bg=PANEL,fg=INK,selectcolor=CARD,activebackground=PANEL,activeforeground=INK);self.soundcheck.pack(anchor="w",padx=10,pady=5)
        self.autocheck=tk.Checkbutton(self.right,text="Monitor alerts (10 min)",variable=self.alerts,bg=PANEL,fg=INK,selectcolor=CARD,activebackground=PANEL,activeforeground=INK);self.autocheck.pack(anchor="w",padx=10,pady=3)
        self.loglabel=tk.Label(self.right,bg=PANEL,fg=ACCENT,font=("Sans",10,"bold"),pady=10);self.loglabel.pack(anchor="w",padx=13)
        self.log=tk.Text(self.right,bg=BG,fg=MUTED,height=3,wrap="word",font=("Sans",9),relief="flat",state="disabled");self.log.pack(fill="both",expand=True,padx=12,pady=(0,12))
        self.change_lang(self.lang,save=False)
        self.append("NovaDesk",COPY[self.lang]["welcome"]+"\n"+COPY[self.lang]["hint"])
        self.logit("Local app · no broker access / sin acceso a bróker")
        self.root.after(75,self.drain);self.root.after(600_000,self.timer)
        self.entry.focus_set()
    def theme(self):
        style=ttk.Style();style.theme_use("clam")
        style.configure("TCombobox",fieldbackground=CARD,background=CARD,foreground=INK,arrowcolor=ACCENT,bordercolor=BORDER)
        style.map("TCombobox",fieldbackground=[("readonly",CARD)],foreground=[("readonly",INK)])
    def button(self,parent,text,command,accent=False):
        return tk.Button(parent,text=text,command=command,bg=ACCENT if accent else CARD,fg=BG if accent else INK,activebackground=ACCENT,activeforeground=BG,relief="flat",font=("Sans",10,"bold"),padx=10,pady=7,cursor="hand2")
    def change_lang(self,lang,save=True):
        self.lang=lang;self.langvar.set(lang);c=COPY[lang]
        self.sub.config(text=c["subtitle"]);self.setting_btn.config(text=c["settings"]);self.micbtn.config(text=c["mic"]);self.wakebtn.config(text=c["wake"]+(" ✓" if self.wake else ""));self.stopbtn.config(text=c["stop"]);self.sendbtn.config(text=c["send"]);self.source_label.config(text=c["sources"]);self.watchbtn.config(text=c["watch"]);self.alertbtn.config(text=c["alert"]);self.soundcheck.config(text=c["voice"]);self.loglabel.config(text=c["timeline"]);self.autocheck.config(text="Vigilar alertas (10 min)" if lang=="es" else "Monitor alerts (10 min)")
        for child in self.examples.winfo_children():child.destroy()
        for text in c["examples"]:self.button(self.examples,text,lambda t=text:self.submit(t)).pack(side="left",padx=3)
        if save and not self.preview:self.bot.settings["language"]=lang;write_settings(self.bot.settings)
    def append(self,who,text):
        self.transcript.config(state="normal")
        self.transcript.insert("end",who.upper()+"\n","user" if who!="NovaDesk" else "meta")
        self.transcript.insert("end",text+"\n\n","assistant");self.transcript.config(state="disabled");self.transcript.see("end")
    def logit(self,text):
        self.log.config(state="normal");self.log.insert("end",time.strftime("%H:%M")+"  "+text+"\n");self.log.config(state="disabled");self.log.see("end")
    def sources(self,items):
        for child in self.source_frame.winfo_children():child.destroy()
        self.source_scroll.yview_moveto(0)
        for i,s in enumerate(items):
            btn=tk.Button(self.source_frame,text=f"{i+1}. {s.title}\n{s.label}",wraplength=224,justify="left",anchor="w",font=("Sans",10),bg=CARD,fg=INK,relief="flat",activebackground=BORDER,command=lambda url=s.url:self.open_source(url))
            btn.pack(fill="x",pady=3)
    def open_source(self,url):
        if safe_url(url):
            if webbrowser.open(url,new=2):self.logit("Opened source / Fuente abierta")
            else:messagebox.showwarning("NovaDesk","Browser unavailable")
    def submit_entry(self):
        txt=self.entry.get().strip()
        if txt:
            if self.busy or self.polling:self.status.set("Please wait / Espera");return
            self.entry.delete(0,"end");self.submit(txt)
    def submit(self,text,lang=None,from_voice=False):
        if self.busy or self.polling:
            self.logit("Please wait for current task / Espera a la tarea actual");return
        lang=lang or language(text,self.lang)
        if lang not in COPY:lang=self.lang
        if lang!=self.lang:self.change_lang(lang)
        self.busy=True;self.append("Tú" if lang=="es" else "You",text);self.status.set(COPY[lang]["busy"])
        intent=parse(text);self.logit(("Habilidad: " if lang=="es" else "Skill: ")+intent.kind)
        # Stop an idle wake recording before handling commands. Resume only after response completes.
        if self.listening and not from_voice:self.vo.stop()
        elif not self.listening and not from_voice:self.vo.reset()
        speech=self.speech.get()
        def job():
            try:r=self.bot.run(text,lang);self.events.put(("answer",r))
            except (ValueError,RuntimeError) as e:
                r=Result(str(e));self.events.put(("answer",r));self.events.put(("done",None));return
            except Exception:
                self.events.put(("answer",Result("Servicio no disponible. Inténtalo de nuevo." if lang=="es" else "Service unavailable. Please try again.")));self.events.put(("done",None));return
            # The audio engine is optional; text is always returned. Stop stays effective.
            if speech and not self.vo.cancel.is_set():
                try:self.vo.speak(r.speak or r.text,lang)
                except Exception:self.events.put(("voice_error",None))
            self.events.put(("done",None))
        threading.Thread(target=job,daemon=True).start()
    def mic(self):
        if self.busy or self.listening or self.polling:return
        self.start_listening(False)
    def toggle_wake(self):
        if self.wake:self.stop_voice();return
        self.wake=True;self.change_lang(self.lang,save=False)
        if not self.busy and not self.listening:self.start_listening(True)
    def start_listening(self,wake):
        if self.closing or self.busy or self.listening or self.polling:return
        self.vo.reset();self.listening=True;self.status.set(COPY[self.lang]["wake_status" if wake else "listen"])
        def job():
            try:
                text,lang=self.vo.wait_for_wake() if wake else self.vo.listen_once()
                self.events.put(("heard",(text,lang,self.vo.cancel.is_set())))
            except Exception:self.events.put(("mic_error",None))
        threading.Thread(target=job,daemon=True).start()
    def stop_voice(self):
        self.wake=False;self.vo.stop();self.change_lang(self.lang,save=False);self.status.set(COPY[self.lang]["status"]);self.logit("Microphone stopped / Micrófono apagado")
    def drain(self):
        if self.closing:return
        while True:
            try:kind,payload=self.events.get_nowait()
            except queue.Empty:break
            if kind=="answer":
                self.append("NovaDesk",payload.text)
                if payload.sources:self.sources(payload.sources)
                self.logit("Result received / Resultado recibido")
            elif kind=="done":
                self.busy=False;self.status.set(COPY[self.lang]["status"])
                if self.wake and not self.listening:self.root.after(600,lambda:self.start_listening(True) if self.wake else None)
            elif kind=="heard":
                self.listening=False;text,lang,stopped=payload
                if not stopped and text and lang not in ("en","es"):
                    self.status.set("English or Spanish only / Solo inglés o español")
                    if self.wake:self.root.after(600,lambda:self.start_listening(True) if self.wake else None)
                elif not stopped and text and not self.busy and not self.polling:self.submit(text,lang,True)
                elif not self.busy:
                    self.status.set(COPY[self.lang]["status"])
                    if self.wake and not self.polling:self.root.after(400,lambda:self.start_listening(True) if self.wake else None)
            elif kind=="mic_error":
                self.listening=False;self.wake=False;self.change_lang(self.lang,save=False)
                self.status.set("Voice setup or microphone unavailable / Voz no disponible")
                self.append("NovaDesk","Open Settings → Set up offline voice. Check that a microphone is connected. / Abre Ajustes → Configurar voz.")
            elif kind=="voice_error":self.logit("Text reply available; neural voice not configured / Voz no configurada")
            elif kind=="alerts":
                self.polling=False
                for q,a in payload:
                    text=f"{q['symbol']} {q['price']:.8g} {q['currency']} · {a['direction']} {a['target']} · {q['time']}"
                    self.append("NovaDesk","PRICE ALERT / ALERTA: "+text)
                    if not self.preview and self.root.state()!="withdrawn":self.root.bell()
                if not payload:self.logit("No new alerts / Sin alertas nuevas")
                if self.wake and not self.listening and not self.busy:self.root.after(400,lambda:self.start_listening(True) if self.wake else None)
            elif kind=="setup_done":self.logit(payload);messagebox.showinfo("NovaDesk",payload)
        self.root.after(75,self.drain)
    def timer(self):
        if self.alerts.get():self.poll()
        self.root.after(600_000,self.timer)
    def manual_poll(self):self.poll()
    def poll(self):
        if self.polling:return
        if self.busy:self.logit("Try after current request / Intenta después");return
        if self.listening:self.vo.stop()
        self.polling=True
        def run():
            try:r=self.bot.poll_alerts()
            except Exception:r=[]
            self.events.put(("alerts",r))
        threading.Thread(target=run,daemon=True).start()
    def settings(self):
        es=self.lang=="es";w=tk.Toplevel(self.root);w.title("Ajustes" if es else "Settings");w.configure(bg=BG);w.geometry("600x630");w.minsize(540,590);w.transient(self.root)
        pane=tk.Frame(w,bg=BG,padx=24,pady=18);pane.pack(fill="both",expand=True)
        tk.Label(pane,text="Conecta tus proveedores" if es else "Connect your providers",font=("Sans",20,"bold"),bg=BG,fg=INK).pack(anchor="w",pady=(0,10))
        tk.Label(pane,text="Tus claves se guardan solo en este PC." if es else "Your keys are stored only on this PC.",bg=BG,fg=MUTED).pack(anchor="w",pady=(0,10))
        def label(t):tk.Label(pane,text=t,bg=BG,fg=ACCENT,font=("Sans",10,"bold")).pack(anchor="w",pady=(8,2))
        label("Proveedor IA / AI provider")
        initial=self.bot.settings.get("ai_provider","None")
        if initial not in PROVIDERS:initial="None"
        pv=tk.StringVar(value=initial)
        selector=ttk.Combobox(pane,textvariable=pv,values=["None",*PROVIDERS],state="readonly");selector.pack(fill="x")
        accounts=account_map(self.bot.settings);current=[initial]
        def field(title,default="",secret=False):
            label(title);var=tk.StringVar(value=default);entry=tk.Entry(pane,textvariable=var,show="•" if secret else "",bg=CARD,fg=INK,insertbackground=ACCENT,relief="flat");entry.pack(fill="x",ipady=7);return var
        credentials=provider_credentials(self.bot.settings)
        key=field("AI API key",credentials["key"],True)
        label("Modelo / Model (optional)")
        model=tk.StringVar(value=credentials["model"])
        modelbox=ttk.Combobox(pane,textvariable=model,values=[credentials["model"]] if credentials["model"] else []);modelbox.pack(fill="x")
        market=field("Twelve Data API key (market quotes)",self.bot.settings.get("twelve_key",""),True)
        city=field("Ciudad / Default city",self.bot.settings.get("city",""))
        result=tk.StringVar(value="Select a provider and paste your own key." if not es else "Elige un proveedor y pega tu clave.")
        tk.Label(pane,textvariable=result,bg=BG,fg=MUTED,wraplength=500,justify="left").pack(anchor="w",pady=12)
        def remember():
            if current[0] in PROVIDERS:accounts[current[0]]={"key":key.get().strip(),"model":model.get().strip()}
        def select_provider(event=None):
            remember();current[0]=pv.get()
            a=provider_credentials({"ai_provider":pv.get(),"ai_accounts":accounts})
            key.set(a["key"]);model.set(a["model"])
            modelbox.configure(values=[a["model"]] if a["model"] else [])
            result.set("Enter the key for this provider / Introduce la clave de este proveedor")
        selector.bind("<<ComboboxSelected>>",select_provider)
        def values():
            remember()
            return {"ai_provider":pv.get(),"ai_accounts":{k:dict(v) for k,v in accounts.items()},"twelve_key":market.get().strip(),"city":city.get().strip()}
        def test(which):
            vals=values();result.set("Testing… / Probando…");requested=pv.get();requested_key=key.get()
            def run():
                ids=[]
                try:
                    if which=="AI":
                        ids=test_provider(vals)
                        msg=f"Connected / Conectado · {len(ids)} models"
                    else:
                        q=quote("AAPL",vals["twelve_key"]);msg=f"Connected / Conectado · AAPL · {q['time']}"
                except Exception:msg="Connection failed / Error de conexión; check key, quota and network."
                def apply_result():
                    if not w.winfo_exists():return
                    if which=="AI" and (pv.get()!=requested or key.get()!=requested_key):return
                    result.set(msg)
                    if ids:modelbox.configure(values=ids)
                try:self.root.after(0,apply_result)
                except (tk.TclError,RuntimeError):pass
            threading.Thread(target=run,daemon=True).start()
        def save():
            try:
                self.bot.settings.update(values())
                self.bot.settings.pop("ai_key",None);self.bot.settings.pop("ai_model",None)
                write_settings(self.bot.settings);result.set("Saved locally / Guardado localmente")
            except (ValueError,OSError):result.set("Cannot save settings / No se pueden guardar los ajustes")
        row=tk.Frame(pane,bg=BG);row.pack(fill="x")
        for t,func in [("Test AI",lambda:test("AI")),("Test market",lambda:test("market")),("Save / Guardar",save)]:self.button(row,t,func,t.startswith("Save")).pack(side="left",padx=(0,4))
        self.button(pane,COPY[self.lang]["setup"],self.setup_voice).pack(fill="x",pady=10)
        links=tk.Frame(pane,bg=BG);links.pack(fill="x")
        self.button(links,"NVIDIA key",lambda:webbrowser.open("https://build.nvidia.com/",new=2)).pack(side="left",padx=2)
        self.button(links,"OpenAI key",lambda:webbrowser.open("https://platform.openai.com/api-keys",new=2)).pack(side="left",padx=2)
        self.button(links,"Market key",lambda:webbrowser.open("https://twelvedata.com/",new=2)).pack(side="left",padx=2)
    def setup_voice(self):
        if not messagebox.askyesno("Voice setup","Download the official multilingual recognition model and two Piper voices? Models remain on this PC. / ¿Descargar los modelos de voz locales?"):return
        self.logit("Downloading local voice models…")
        def run():
            try:
                import importlib.util
                missing=any(importlib.util.find_spec(m) is None for m in ("faster_whisper","sounddevice","numpy")) or not any(importlib.util.find_spec(m) is not None for m in ("piper_tts","piper"))
                if missing:
                    if sys.prefix==sys.base_prefix:raise RuntimeError("Use install.sh to create a venv.")
                    install=subprocess.run([sys.executable,"-m","pip","install","-r",str(Path(__file__).with_name("requirements-voice.txt"))],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=600)
                    if install.returncode:raise RuntimeError("Package install failed")
                p=subprocess.run([sys.executable,str(Path(__file__).with_name("setup_voice.py"))],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=600)
            except Exception:self.events.put(("setup_done","Setup failed. See README / Error de instalación."));return
            self.events.put(("setup_done","Voice ready / Voz lista" if p.returncode==0 else "Setup failed. See README / Error de instalación."))
        threading.Thread(target=run,daemon=True).start()
    def close(self):
        self.closing=True;self.vo.stop();self.root.destroy()

if __name__=="__main__":
    root=tk.Tk(); app=App(root,preview="--preview" in sys.argv)
    if "--preview" in sys.argv:
        root.after(1200,lambda:print("GUI ready",flush=True))
    root.mainloop()
