"""NovaDesk Parrot desktop UI. No privileged service and no network listener."""
from __future__ import annotations
import tkinter as tk, tkinter.ttk as ttk
import threading, queue, time, subprocess, sys, os, webbrowser, math
from pathlib import Path
from tkinter import messagebox
from core import Assistant, Result, Source, language, parse, PROVIDERS, account_map, provider_credentials, test_provider, quote, safe_url, write_settings, now, MODELS
from voice import Voice
BG="#0c111b";NAV="#131c2a";PANEL="#101826";CARD="#1c293c";INK="#edf3fb";MUTED="#92a5be";ACCENT="#78baff";BORDER="#24334a";MINT="#69e6cf"
COPY={
"en":{"subtitle":"LOCAL WORKSPACE  /  PARROT EDITION","placeholder":"Ask about markets, weather, news or your desktop…","mic":"🎙 Speak","wake":"Hands-free","stop":"Stop microphone","voice":"Speak replies","send":"Send","settings":"Settings","watch":"Watchlist","welcome":"Hello. I’m NovaDesk.","hint":"Try speaking English or Spanish. Sources will be shown beside each answer.","status":"Ready · microphone off","sources":"Sources","timeline":"ACTIVITY","examples":["Weather in Madrid","News about financial markets","Device status","Open browser"],"busy":"Working…","listen":"Listening locally…","wake_status":"Listening locally for NovaDesk…","alert":"Check price alerts","setup":"Set up offline voice"},
"es":{"subtitle":"ESPACIO LOCAL  /  EDICIÓN PARROT","placeholder":"Pregunta por mercados, clima, noticias o tu escritorio…","mic":"🎙 Hablar","wake":"Manos libres","stop":"Detener micrófono","voice":"Leer respuestas","send":"Enviar","settings":"Ajustes","watch":"Seguimiento","welcome":"Hola. Soy NovaDesk.","hint":"Habla en inglés o español. Las fuentes aparecen con la respuesta.","status":"Listo · micrófono apagado","sources":"Fuentes","timeline":"ACTIVIDAD","examples":["Clima en Madrid","Noticias sobre los mercados","Estado del sistema","Abre navegador"],"busy":"Procesando…","listen":"Escuchando localmente…","wake_status":"Escuchando localmente por NovaDesk…","alert":"Comprobar alertas","setup":"Configurar voz offline"}
}
class App:
    def __init__(self,root,preview=False):
        self.root=root;self.bot=Assistant();self.vo=Voice();self.events=queue.Queue()
        self.busy=False;self.listening=False;self.wake=False;self.closing=False;self.polling=False
        self.lang=self.bot.settings.get("language","en")
        if self.lang not in COPY:self.lang="en"
        self.preview=preview
        self.root.title("NovaDesk · Parrot Edition");self.root.geometry("1210x750");self.root.minsize(780,550);self.root.configure(bg=BG)
        self.root.protocol("WM_DELETE_WINDOW",self.close)
        self.langvar=tk.StringVar(value=self.lang);self.speech=tk.BooleanVar(value=True);self.alerts=tk.BooleanVar(value=False)
        self.status=tk.StringVar(value=COPY[self.lang]["status"])
        self.theme()
        self.mode="chat";self.tools_visible=None;self._layout_width=0
        self.sessions=[];self.session_index=-1
        self.draft=tk.StringVar()
        self.motion=tk.BooleanVar(value=True)
        self.voice_status=tk.StringVar(value="Ready")
        self.voice_detail=tk.StringVar(value="Microphone off")
        self.voice_latest=tk.StringVar(value="Say “Hey NovaDesk” after enabling hands-free.")
        self.session_header=tk.StringVar(value="New conversation")
        # Flat top rail inspired by Hermes' conversation-first shell.
        self.top=tk.Frame(root,bg=BG,padx=17,pady=11);self.top.pack(fill="x")
        mark=tk.Canvas(self.top,width=33,height=33,bg=BG,highlightthickness=0);mark.pack(side="left",padx=(0,7))
        mark.create_oval(3,3,30,30,fill="#192b43",outline="#365783")
        mark.create_polygon(16.5,5,19.5,13,28,16.5,19.5,20,16.5,28,13,20,5,16.5,13,13,fill=ACCENT,outline="")
        self.brand=tk.Label(self.top,text="NovaDesk",font=("Sans",18,"bold"),fg=INK,bg=BG);self.brand.pack(side="left")
        self.sub=tk.Label(self.top,text="",font=("Sans",9,"bold"),fg=MUTED,bg=BG,padx=12);self.sub.pack(side="left")
        self.setting_btn=self.button(self.top,"Settings",self.settings,quiet=True);self.setting_btn.pack(side="right",padx=(6,0))
        self.tools_btn=self.button(self.top,"Tools",self.toggle_tools,quiet=True);self.tools_btn.pack(side="right",padx=5)
        self.langselect=ttk.Combobox(self.top,textvariable=self.langvar,values=["en","es"],state="readonly",width=4);self.langselect.pack(side="right",padx=4)
        self.langselect.bind("<<ComboboxSelected>>",lambda e:self.change_lang(self.langvar.get()))
        tk.Frame(root,bg=BORDER,height=1).pack(fill="x")
        self.content=tk.Frame(root,bg=BG);self.content.pack(fill="both",expand=True)
        self.content.grid_rowconfigure(0,weight=1);self.content.grid_columnconfigure(1,weight=1)
        # Workspace sessions are deliberately kept in memory, independent of the original app.
        self.nav=tk.Frame(self.content,bg=NAV,width=205);self.nav.grid(row=0,column=0,sticky="nsew");self.nav.pack_propagate(False)
        self.navtitle=tk.Label(self.nav,text="WORKSPACE",font=("Sans",9,"bold"),fg=MUTED,bg=NAV,padx=14,pady=16);self.navtitle.pack(anchor="w")
        self.newbtn=self.button(self.nav,"＋ New chat",self.new_chat,accent=True);self.newbtn.pack(fill="x",padx=12,pady=(0,8))
        self.nav_chat=self.button(self.nav,"◉  Chat",lambda:self.show_mode("chat"),quiet=True);self.nav_chat.config(anchor="w",padx=12);self.nav_chat.pack(fill="x",padx=12,pady=3)
        self.nav_voice=self.button(self.nav,"◌  Voice mode",lambda:self.show_mode("voice"),quiet=True);self.nav_voice.config(anchor="w",padx=12);self.nav_voice.pack(fill="x",padx=12,pady=3)
        self.nav_watch=self.button(self.nav,"◇  Watchlist",lambda:self.submit("watchlist"),quiet=True);self.nav_watch.config(anchor="w",padx=12);self.nav_watch.pack(fill="x",padx=12,pady=3)
        self.nav_settings=self.button(self.nav,"⚙  Settings",self.settings,quiet=True);self.nav_settings.config(anchor="w",padx=12);self.nav_settings.pack(fill="x",padx=12,pady=3)
        tk.Frame(self.nav,bg=BORDER,height=1).pack(fill="x",padx=12,pady=10)
        self.recent=tk.Label(self.nav,text="RECENT CHATS",bg=NAV,fg=MUTED,font=("Sans",9,"bold"),padx=14,pady=5);self.recent.pack(anchor="w")
        self.session_list=tk.Listbox(self.nav,bg=NAV,fg=INK,selectbackground="#263e59",selectforeground=INK,activestyle="none",borderwidth=0,highlightthickness=0,font=("Sans",10),height=5,exportselection=False)
        self.session_list.pack(fill="both",expand=True,padx=12,pady=(0,8))
        self.session_list.bind("<<ListboxSelect>>",self.select_session)
        self.localbadge=tk.Label(self.nav,text="●  LOCAL WORKSPACE\n     Mic off at startup",font=("Sans",9),fg=MINT,bg=NAV,justify="left",padx=12,pady=13);self.localbadge.pack(side="bottom",anchor="w")
        self.main=tk.Frame(self.content,bg=BG);self.main.grid(row=0,column=1,sticky="nsew")
        self.main.grid_rowconfigure(1,weight=1);self.main.grid_columnconfigure(0,weight=1)
        self.header=tk.Frame(self.main,bg=BG,padx=17,pady=10);self.header.grid(row=0,column=0,sticky="ew")
        self.title_label=tk.Label(self.header,textvariable=self.session_header,bg=BG,fg=INK,font=("Sans",13,"bold"));self.title_label.pack(side="left")
        self.voice_tab=self.button(self.header,"◌ Voice",lambda:self.show_mode("voice"),quiet=True);self.voice_tab.pack(side="right",padx=3)
        self.chat_tab=self.button(self.header,"Chat",lambda:self.show_mode("chat"),quiet=True);self.chat_tab.pack(side="right",padx=3)
        # Chat surface. Composer pins to bottom when transcript grows.
        self.left=tk.Frame(self.main,bg=BG);self.left.grid(row=1,column=0,sticky="nsew")
        compose=tk.Frame(self.left,bg=PANEL,highlightbackground=BORDER,highlightthickness=1);compose.pack(side="bottom",fill="x",padx=15,pady=(5,12))
        self.examples=tk.Frame(compose,bg=PANEL);self.examples.pack(fill="x",padx=9,pady=(7,3))
        self.entry=tk.Entry(compose,textvariable=self.draft,bg=CARD,fg=INK,insertbackground=ACCENT,font=("Sans",13),relief="flat",borderwidth=0,highlightthickness=0)
        self.entry.pack(fill="x",padx=10,ipady=9,pady=(5,2));self.entry.bind("<Return>",lambda e:self.submit_entry())
        self.row=tk.Frame(compose,bg=PANEL);self.row.pack(fill="x",padx=9,pady=6)
        self.micbtn=self.button(self.row,"",self.mic,quiet=True);self.micbtn.pack(side="left")
        self.wakebtn=self.button(self.row,"",self.toggle_wake,quiet=True);self.wakebtn.pack(side="left",padx=3)
        self.stopbtn=self.button(self.row,"",self.stop_voice,quiet=True);self.stopbtn.pack(side="left",padx=1)
        self.sendbtn=self.button(self.row,"",self.submit_entry,accent=True);self.sendbtn.pack(side="right")
        self.statuslabel=tk.Label(compose,textvariable=self.status,bg=PANEL,fg=MUTED,font=("Sans",9),pady=3);self.statuslabel.pack(anchor="w",padx=10,pady=(0,4))
        self.transcript=tk.Text(self.left,wrap="word",height=4,bg=BG,fg=INK,font=("Sans",12),padx=22,pady=12,relief="flat",borderwidth=0,highlightthickness=0,state="disabled")
        self.transcript.tag_config("user",foreground=ACCENT,font=("Sans",10,"bold"),spacing1=16)
        self.transcript.tag_config("assistant",foreground=INK,font=("Sans",12),spacing1=5,spacing3=8,lmargin1=10,lmargin2=10)
        self.transcript.tag_config("meta",foreground=MUTED,font=("Sans",10,"bold"),spacing1=10)
        self.transcript.pack(fill="both",expand=True,padx=12)
        # Dedicated voice surface: an animated state orb, shared controller and last answer.
        self.voiceview=tk.Frame(self.main,bg=BG)
        voice_bottom=tk.Frame(self.voiceview,bg=PANEL,highlightbackground=BORDER,highlightthickness=1);voice_bottom.pack(side="bottom",fill="x",padx=22,pady=(0,12))
        self.vlatest=tk.Label(voice_bottom,textvariable=self.voice_latest,bg=PANEL,fg=INK,font=("Sans",11),justify="left",wraplength=500,padx=14,pady=8);self.vlatest.pack(fill="x")
        self.voice_entry=tk.Entry(voice_bottom,textvariable=self.draft,bg=CARD,fg=INK,insertbackground=ACCENT,font=("Sans",12),relief="flat",borderwidth=0)
        self.voice_entry.pack(fill="x",padx=10,ipady=7);self.voice_entry.bind("<Return>",lambda e:self.submit_entry())
        controls=tk.Frame(voice_bottom,bg=PANEL);controls.pack(fill="x",padx=8,pady=7)
        self.vmic=self.button(controls,"",self.mic,accent=True);self.vmic.pack(side="left")
        self.vwake=self.button(controls,"",self.toggle_wake);self.vwake.pack(side="left",padx=3)
        self.vstop=self.button(controls,"",self.stop_voice);self.vstop.pack(side="left",padx=2)
        self.vsend=self.button(controls,"",self.submit_entry);self.vsend.pack(side="right")
        self.orb=tk.Canvas(self.voiceview,bg=BG,highlightthickness=0,width=264,height=180);self.orb.pack(fill="both",expand=True,padx=15,pady=(0,2))
        self.orb.bind("<Configure>",lambda e:self.draw_orb() if self.mode=="voice" else None)
        self.voice_title=tk.Label(self.voiceview,textvariable=self.voice_status,font=("Sans",16,"bold"),bg=BG,fg=INK);self.voice_title.pack(pady=(0,2))
        self.voice_caption=tk.Label(self.voiceview,textvariable=self.voice_detail,font=("Sans",10),bg=BG,fg=MUTED);self.voice_caption.pack(pady=(0,8))
        # Tool context panel, independently collapsible.
        self.right=tk.Frame(self.content,bg=NAV,width=250);self.right.grid(row=0,column=2,sticky="nsew");self.right.pack_propagate(False)
        self.source_label=tk.Label(self.right,fg=INK,bg=NAV,font=("Sans",12,"bold"),pady=12);self.source_label.pack(anchor="w",padx=14)
        self.source_panel=tk.Frame(self.right,bg=NAV);self.source_panel.pack(fill="x",padx=12,pady=(0,8))
        self.source_scroll=tk.Canvas(self.source_panel,bg=NAV,height=135,highlightthickness=0,borderwidth=0)
        sb=ttk.Scrollbar(self.source_panel,orient="vertical",command=self.source_scroll.yview)
        self.source_scroll.configure(yscrollcommand=sb.set);self.source_scroll.pack(side="left",fill="both",expand=True);sb.pack(side="right",fill="y")
        self.source_frame=tk.Frame(self.source_scroll,bg=NAV);item=self.source_scroll.create_window((0,0),window=self.source_frame,anchor="nw")
        self.source_frame.bind("<Configure>",lambda e:self.source_scroll.configure(scrollregion=self.source_scroll.bbox("all")))
        self.source_scroll.bind("<Configure>",lambda e:self.source_scroll.itemconfigure(item,width=e.width))
        self.watchbtn=self.button(self.right,"",lambda:self.submit("watchlist"),quiet=True);self.watchbtn.pack(fill="x",padx=12,pady=3)
        self.alertbtn=self.button(self.right,"",self.manual_poll,quiet=True);self.alertbtn.pack(fill="x",padx=12,pady=3)
        self.soundcheck=tk.Checkbutton(self.right,text="",variable=self.speech,bg=NAV,fg=INK,selectcolor=CARD,activebackground=NAV,activeforeground=INK,highlightthickness=0);self.soundcheck.pack(anchor="w",padx=10,pady=3)
        self.autocheck=tk.Checkbutton(self.right,text="",variable=self.alerts,bg=NAV,fg=INK,selectcolor=CARD,activebackground=NAV,activeforeground=INK,highlightthickness=0);self.autocheck.pack(anchor="w",padx=10,pady=2)
        self.motioncheck=tk.Checkbutton(self.right,text="Animate voice",variable=self.motion,bg=NAV,fg=INK,selectcolor=CARD,activebackground=NAV,activeforeground=INK,highlightthickness=0);self.motioncheck.pack(anchor="w",padx=10,pady=2)
        self.loglabel=tk.Label(self.right,bg=NAV,fg=MUTED,font=("Sans",9,"bold"),pady=8);self.loglabel.pack(anchor="w",padx=13)
        self.log=tk.Text(self.right,bg=BG,fg=MUTED,height=3,wrap="word",font=("Sans",9),relief="flat",highlightthickness=0,state="disabled");self.log.pack(fill="both",expand=True,padx=12,pady=(0,12))
        self.root.bind("<Configure>",self.layout)
        self.new_chat(initial=True)
        self._orb_phase=0
        self.root.after(80,self.animate)
        self.change_lang(self.lang,save=False)
        self.logit("Local app · no broker access / sin acceso a bróker")
        self.root.after(75,self.drain);self.root.after(600_000,self.timer)
        self.show_mode("chat")
    def theme(self):
        style=ttk.Style();style.theme_use("clam")
        style.configure("TCombobox",fieldbackground=CARD,background=CARD,foreground=INK,arrowcolor=ACCENT,bordercolor=BORDER)
        style.map("TCombobox",fieldbackground=[("readonly",CARD)],foreground=[("readonly",INK)])
    def button(self,parent,text,command,accent=False,quiet=False):
        base=parent.cget("bg") if quiet else CARD
        b=tk.Button(parent,text=text,command=command,bg=ACCENT if accent else base,fg=BG if accent else INK,activebackground="#99ccff" if accent else "#2a3c55",activeforeground=BG if accent else INK,relief="flat",borderwidth=0,highlightthickness=0,font=("Sans",10,"bold"),padx=9,pady=6,cursor="hand2")
        if not accent:
            b.bind("<Enter>",lambda e:b.config(bg="#283b55"))
            b.bind("<Leave>",lambda e:b.config(bg=base))
        return b
    def layout(self,e=None):
        if e is not None and e.widget is not self.root:return
        w=self.root.winfo_width()
        if w<=1:return
        if w<850:self.nav.grid_remove()
        else:self.nav.grid()
        if self.tools_visible is False or (self.tools_visible is None and w<1030):self.right.grid_remove()
        else:self.right.grid()
        if w<1060:self.sub.pack_forget()
        elif not self.sub.winfo_manager():self.sub.pack(side="left")
        self.vlatest.configure(wraplength=max(320,self.main.winfo_width()-80))
    def toggle_tools(self):
        self.tools_visible=not self.right.winfo_ismapped();self.layout()
    def show_mode(self,mode):
        self.mode=mode
        if mode=="voice":
            self.left.grid_remove();self.voiceview.grid(row=1,column=0,sticky="nsew")
            self.voice_entry.focus_set();self.draw_orb()
        else:
            self.voiceview.grid_remove();self.left.grid(row=1,column=0,sticky="nsew");self.entry.focus_set()
        self.chat_tab.config(fg=ACCENT if mode=="chat" else MUTED)
        self.voice_tab.config(fg=ACCENT if mode=="voice" else MUTED)
        self.nav_chat.config(fg=ACCENT if mode=="chat" else INK);self.nav_voice.config(fg=ACCENT if mode=="voice" else INK)
    def new_chat(self,initial=False):
        if not initial and (self.busy or self.listening or self.polling):
            self.status.set("Stop or finish current request first / Termina la tarea actual");return
        if self.session_index>=0:self._store_session()
        self.sessions.append({"title":"Nueva conversación" if self.lang=="es" else "New conversation","untitled":True,"messages":[],"sources":[],"search":None})
        self.session_index=len(self.sessions)-1
        self.bot.sources=[];self.bot.last_search=None;self.draft.set("")
        self.transcript.config(state="normal");self.transcript.delete("1.0","end");self.transcript.config(state="disabled")
        self.sources([]);self._session_rows()
        self.append("NovaDesk",COPY[self.lang]["welcome"]+"\n"+COPY[self.lang]["hint"])
        if not initial:self.show_mode("chat")
    def _store_session(self):
        if self.session_index>=0:
            a=self.sessions[self.session_index];a["sources"]=list(self.bot.sources);a["search"]=self.bot.last_search
    def _session_rows(self):
        self.session_list.delete(0,"end")
        for a in self.sessions:self.session_list.insert("end",a["title"])
        if self.session_index>=0:
            self.session_list.selection_set(self.session_index);self.session_list.see(self.session_index);self.session_header.set(self.sessions[self.session_index]["title"])
    def select_session(self,event=None):
        sel=self.session_list.curselection()
        if not sel or sel[0]==self.session_index:return
        if self.busy or self.listening or self.polling:self._session_rows();return
        self._store_session();self.session_index=sel[0];a=self.sessions[self.session_index]
        self.bot.sources=list(a["sources"]);self.bot.last_search=a["search"]
        self.transcript.config(state="normal");self.transcript.delete("1.0","end");self.transcript.config(state="disabled")
        for who,text in a["messages"]:self._append_visible(who,text)
        latest=next((text for who,text in reversed(a["messages"]) if who=="NovaDesk"),COPY[self.lang]["welcome"])
        self.voice_latest.set(" ".join(latest.split())[:280]+("…" if len(latest)>280 else ""));self.draft.set("")
        self.sources(a["sources"]);self._session_rows();self.show_mode("chat")
    def animate(self):
        if self.closing:return
        if self.mode=="voice":
            self._orb_phase=(self._orb_phase+3)%360
            self.draw_orb()
        self.root.after(80 if self.motion.get() else 500,self.animate)
    def draw_orb(self):
        if self.closing or not hasattr(self,"orb"):return
        c=self.orb;c.delete("all")
        w=max(1,c.winfo_width());h=max(1,c.winfo_height());cx=w/2;cy=h/2
        r=max(25,min(w/2-20,h/2-9,153));t=math.radians(getattr(self,"_orb_phase",0)) if self.motion.get() else 0
        playback=self.vo.process
        speaking=playback is not None and playback.poll() is None
        listening=self.listening and not self.vo.cancel.is_set()
        active=bool(self.busy or self.polling)
        es=self.lang=="es"
        if speaking:state="Hablando" if es else "Speaking";detail="Voz local · micrófono apagado" if es else "Local voice · microphone off";color=MINT
        elif listening:state="Escuchando" if es else "Listening";detail=("Activación por NovaDesk" if es else "Waiting for NovaDesk wake phrase") if self.wake else ("Micrófono activo · local" if es else "Microphone active · local");color=MINT
        elif active:state="Procesando" if es else "Working";detail="Procesando tu solicitud" if es else "Processing your request";color="#f4ba77"
        else:state="Hola, soy NovaDesk" if es else "Hello, I’m NovaDesk";detail="Micrófono apagado • pulsa Hablar o Manos libres" if es else "Microphone off • press Speak or Hands-free";color=ACCENT
        self.voice_status.set(state);self.voice_detail.set(detail)
        signal=min(1.,max(0.,getattr(self.vo,"level",0.)*16)) if listening else 0.
        pulse=(0.7+0.3*math.sin(t*2)) if self.motion.get() else 1.
        for i in range(10,0,-1):
            rr=r*(0.68+i*0.025);shade=14+i*2
            c.create_oval(cx-rr,cy-rr,cx+rr,cy+rr,fill="#%02x%02x%02x"%(shade,shade+10,shade+28),outline="")
        for rr in (r*.9,r*.77,r*.62,r*.46):
            c.create_oval(cx-rr,cy-rr,cx+rr,cy+rr,outline="#294361",width=1)
        for i in range(48):
            angle=t*.33+i*math.tau/48
            rr=r*(.91+.025*(i%4==0));r2=rr+4+(4 if i%4==0 else 0)
            c.create_line(cx+rr*math.cos(angle),cy+rr*math.sin(angle),cx+r2*math.cos(angle),cy+r2*math.sin(angle),fill="#3b587a",width=1)
        for rr,extent,sgn in ((r*.88,78,1),(r*.72,112,-1),(r*.56,48,1)):
            c.create_arc(cx-rr,cy-rr,cx+rr,cy+rr,start=math.degrees(t)*sgn+15,extent=extent,style="arc",outline=color,width=3)
        rr=r*(.27+signal*.12+(.025*pulse if active or listening or speaking else 0))
        c.create_oval(cx-rr,cy-rr,cx+rr,cy+rr,fill="#162f49",outline=color,width=2)
        for i in range(11):
            height=(3+abs(math.sin(i*.8+t*2))*((8+signal*28) if listening or speaking else 6 if active else 2))*r/90
            x=cx+(i-5)*r*.063;c.create_line(x,cy-height,x,cy+height,fill=color,width=2)

    def change_lang(self,lang,save=True):
        self.lang=lang;self.langvar.set(lang);c=COPY[lang]
        self.sub.config(text=c["subtitle"]);self.setting_btn.config(text=c["settings"]);self.micbtn.config(text=c["mic"]);self.wakebtn.config(text=c["wake"]+(" ✓" if self.wake else ""));self.stopbtn.config(text=c["stop"]);self.sendbtn.config(text=c["send"]);self.source_label.config(text=c["sources"]);self.watchbtn.config(text=c["watch"]);self.alertbtn.config(text=c["alert"]);self.soundcheck.config(text=c["voice"]);self.loglabel.config(text=c["timeline"]);self.autocheck.config(text="Vigilar alertas (10 min)" if lang=="es" else "Monitor alerts (10 min)")
        for child in self.examples.winfo_children():child.destroy()
        for i,text in enumerate(c["examples"]):
            self.button(self.examples,text,lambda t=text:self.submit(t),quiet=True).grid(row=i//2,column=i%2,sticky="w",padx=2,pady=1)
        self.newbtn.config(text="＋ Nuevo chat" if lang=="es" else "＋ New chat")
        self.navtitle.config(text="ESPACIO DE TRABAJO" if lang=="es" else "WORKSPACE")
        self.recent.config(text="CHATS RECIENTES" if lang=="es" else "RECENT CHATS")
        self.nav_voice.config(text="◌  Modo de voz" if lang=="es" else "◌  Voice mode")
        self.nav_watch.config(text="◇  "+c["watch"]);self.nav_settings.config(text="⚙  "+c["settings"])
        self.tools_btn.config(text="Herramientas" if lang=="es" else "Tools")
        self.voice_tab.config(text="◌ Voz" if lang=="es" else "◌ Voice")
        self.vmic.config(text=c["mic"]);self.vwake.config(text=c["wake"]+(" ✓" if self.wake else ""));self.vstop.config(text=c["stop"]);self.vsend.config(text=c["send"])
        self.motioncheck.config(text="Animar voz" if lang=="es" else "Animate voice")
        self.localbadge.config(text="●  ESPACIO LOCAL\n     Micrófono apagado al iniciar" if lang=="es" else "●  LOCAL WORKSPACE\n     Mic off at startup")
        if not self.busy and not self.listening and not self.polling:self.status.set(c["status"])
        if save and not self.preview:self.bot.settings["language"]=lang;write_settings(self.bot.settings)
    def append(self,who,text):
        if self.session_index>=0:
            a=self.sessions[self.session_index];a["messages"].append((who,text))
            if who!="NovaDesk" and a.get("untitled"):
                a["title"]=" ".join(text.split())[:34];a["untitled"]=False;self._session_rows()
        if who=="NovaDesk":self.voice_latest.set(" ".join(text.split())[:280]+("…" if len(text)>280 else ""))
        self._append_visible(who,text)
    def _append_visible(self,who,text):
        self.transcript.config(state="normal")
        self.transcript.insert("end",who.upper()+"\n","user" if who!="NovaDesk" else "meta")
        self.transcript.insert("end",text+"\n\n","assistant");self.transcript.config(state="disabled");self.transcript.see("end")
    def logit(self,text):
        self.log.config(state="normal");self.log.insert("end",time.strftime("%H:%M")+"  "+text+"\n");self.log.config(state="disabled");self.log.see("end")
    def sources(self,items):
        for child in self.source_frame.winfo_children():child.destroy()
        self.source_scroll.yview_moveto(0)
        if not items:tk.Label(self.source_frame,text="Sources appear here" if self.lang=="en" else "Las fuentes aparecen aquí",bg=NAV,fg=MUTED,font=("Sans",10),justify="left",wraplength=180).pack(anchor="w",pady=8);return
        for i,s in enumerate(items):
            btn=tk.Button(self.source_frame,text=f"{i+1}. {s.title}\n{s.label}",wraplength=224,justify="left",anchor="w",font=("Sans",10),bg=CARD,fg=INK,relief="flat",borderwidth=0,highlightthickness=0,activebackground=BORDER,command=lambda url=s.url:self.open_source(url))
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
