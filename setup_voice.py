"""Explicit one-time download of multilingual recognition and two natural voices."""
from pathlib import Path
import subprocess,sys
from core import MODELS
from voice import VOICE_NAMES
def main():
    MODELS.mkdir(parents=True,exist_ok=True)
    from faster_whisper.utils import download_model
    download_model("base",output_dir=str(MODELS/"whisper"))
    # Piper's official CLI may use either package name depending on release.
    for module in ("piper_tts.download_voices","piper.download_voices"):
        result=subprocess.run([sys.executable,"-m",module,"--data-dir",str(MODELS),*VOICE_NAMES.values()])
        if result.returncode==0:break
    else:raise SystemExit("Voice download failed; see README.")
    if not all((MODELS/(v+".onnx")).exists() and (MODELS/(v+".onnx.json")).exists() for v in VOICE_NAMES.values()):raise SystemExit("Voice files missing")
    print("Offline recognition and English/Spanish voice models are ready.")
if __name__=="__main__":main()
