"""KDE launcher: one-click user-local setup, no running installer as root."""
import os,sys,subprocess,threading,queue
from pathlib import Path
from core import DATA
APP=Path(__file__).resolve().parent
RUNTIME=DATA/"runtime"
PY=RUNTIME/"bin/python"
READY=RUNTIME/"nova-ready"
def launch():
    os.execv(str(PY),[str(PY),str(APP/("app.py" if "--classic" in sys.argv else "webui.py"))])
if PY.exists() and READY.exists():launch()
import tkinter as tk
from tkinter import messagebox
root=tk.Tk();root.title("NovaDesk Parrot – Setup");root.geometry("600x390");root.configure(bg="#080808")
pane=tk.Frame(root,bg="#080808",padx=28,pady=25);pane.pack(fill="both",expand=True)
tk.Label(pane,text="✦  NovaDesk Parrot",font=("Sans",24,"bold"),bg="#080808",fg="#f0f0f0").pack(anchor="w")
tk.Label(pane,text="First-time setup / Configuración inicial",font=("Sans",15,"bold"),bg="#080808",fg="#f2f2f2").pack(anchor="w",pady=10)
tk.Label(pane,text="Install the private local runtime. Optional voice models stay on this PC.\nInstala el entorno privado. Los modelos de voz quedan en este equipo.",justify="left",wraplength=535,bg="#080808",fg="#aaaaaa").pack(anchor="w",pady=8)
status=tk.StringVar(value="Choose your setup / Elige la instalación")
tk.Label(pane,textvariable=status,bg="#080808",fg="#f2f2f2",wraplength=540,justify="left").pack(anchor="w",pady=15)
busy=False;events=queue.Queue()
def start(voice):
    global busy
    if busy:return
    busy=True;voicebtn.config(state="disabled");textbtn.config(state="disabled")
    status.set("Downloading official Python libraries and models… / Descargando…")
    def worker():
        try:
            DATA.mkdir(parents=True,exist_ok=True)
            if not PY.exists():subprocess.run([sys.executable,"-m","venv",str(RUNTIME)],check=True,capture_output=True,timeout=90)
            req=APP/("requirements-voice.txt" if voice else "requirements.txt")
            subprocess.run([str(PY),"-m","pip","install","-r",str(req)],check=True,capture_output=True,timeout=700)
            if voice:subprocess.run([str(PY),str(APP/"setup_voice.py")],check=True,capture_output=True,timeout=900)
            READY.write_text("ready\n");events.put(None)
        except Exception:events.put("Setup failed. Check internet and supported Python version. / Error: comprueba Internet y Python. You may retry text-only mode.")
    threading.Thread(target=worker,daemon=True).start()
def check():
    global busy
    try:e=events.get_nowait()
    except queue.Empty:pass
    else:
        busy=False
        if e is None:root.destroy();launch()
        status.set(e);voicebtn.config(state="normal");textbtn.config(state="normal")
    root.after(150,check)
voicebtn=tk.Button(pane,text="Install with voice / Instalar con voz",command=lambda:start(True),bg="#f0f0f0",fg="#080808",font=("Sans",12,"bold"),relief="flat",pady=12);voicebtn.pack(fill="x",pady=4)
textbtn=tk.Button(pane,text="Text only / Solo texto",command=lambda:start(False),bg="#222222",fg="#f2f2f2",font=("Sans",12,"bold"),relief="flat",pady=10);textbtn.pack(fill="x",pady=4)
def close():
    if busy:
        messagebox.showinfo("NovaDesk","Setup is in progress. Please wait. / Espera que termine.")
    else:root.destroy()
root.protocol("WM_DELETE_WINDOW",close);root.after(150,check);root.mainloop()
