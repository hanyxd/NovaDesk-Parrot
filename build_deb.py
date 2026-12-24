from pathlib import Path
import os,tarfile,tempfile,subprocess,zipfile
a=Path(__file__).resolve().parent
files=["core.py","voice.py","app.py","setup_voice.py","requirements.txt","requirements-voice.txt","bootstrap.py","webui.py","web/index.html","web/app.css","web/app.js","web/icon.svg","icon.svg","README.md","VERSION","LICENSE","NOTICE"]
out=Path("/tmp/NovaDesk-Parrot_0.3.0_all.deb")
with tempfile.TemporaryDirectory() as tmp:
 d=Path(tmp); data=d/"data"; ctl=d/"control"; data.mkdir();ctl.mkdir()
 install=data/"usr/share/novadesk-parrot";install.mkdir(parents=True)
 for f in files:
  target=install/f;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((a/f).read_bytes())
 desktop=data/"usr/share/applications";desktop.mkdir(parents=True)
 (desktop/"novadesk-parrot.desktop").write_text("""[Desktop Entry]
Type=Application
Name=NovaDesk Parrot
Comment=Bilingual voice assistant
Exec=/usr/bin/python3 /usr/share/novadesk-parrot/bootstrap.py
Icon=/usr/share/novadesk-parrot/icon.svg
Terminal=false
Categories=Utility;Education;
""")
 (ctl/"control").write_text("""Package: novadesk-parrot
Version: 0.3.0
Section: utils
Priority: optional
Architecture: all
Maintainer: NovaDesk Project <hanyxd@users.noreply.github.com>
Depends: python3 (>= 3.10), python3-venv, python3-tk, libportaudio2, alsa-utils
Description: NovaDesk bilingual voice and research desk
 Independent preview for Parrot OS. User-local voice setup and optional
 AI/market APIs; opens apps and public sources, never executes trades.
""")
 (d/"debian-binary").write_text("2.0\n")
 def rootinfo(t):
  t.uid=t.gid=0;t.uname=t.gname="root";t.mode=0o755 if t.isdir() else 0o644;return t
 for folder,filename in [(ctl,"control.tar.xz"),(data,"data.tar.xz")]:
  with tarfile.open(d/filename,"w:xz") as t:t.add(folder,arcname=".",filter=rootinfo)
 if out.exists():out.unlink()
 subprocess.run(["ar","rc",str(out),"debian-binary","control.tar.xz","data.tar.xz"],cwd=d,check=True)
 with tarfile.open(d/"data.tar.xz") as t:assert any("bootstrap.py" in n for n in t.getnames())
 print(out,out.stat().st_size)
 # Also keep a source ZIP for manual install.
 zpath=Path("/tmp/NovaDesk-Parrot-0.3.0-preview.zip")
 with zipfile.ZipFile(zpath,"w",zipfile.ZIP_DEFLATED) as z:
  for f in files+["install.sh","run.sh","test_core.py","test_ui.py","test_webui.py","build_deb.py"]:z.write(a/f,"NovaDesk-Parrot/"+f)
 with zipfile.ZipFile(zpath) as z:assert z.testzip() is None
 print(zpath,zpath.stat().st_size)
