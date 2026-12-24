"""Offline microphone recognition and neural TTS, loaded only on user activation."""
from pathlib import Path
import os, re, tempfile, threading, time, wave, subprocess
from core import MODELS, strip_wake
VOICE_NAMES={"en":"en_US-lessac-medium","es":"es_ES-davefx-medium"}
class Voice:
    def __init__(self):
        self.cancel=threading.Event()
        self.model=None
        self.voices={}
        self.process=None
        self.lock=threading.Lock()
    def reset(self):self.cancel.clear()
    def stop(self):
        self.cancel.set()
        if self.process and self.process.poll() is None:self.process.terminate()
    def record(self,timeout=9):
        import numpy as np, sounddevice as sd
        blocks=[];pre=[];begun=False;quiet=0
        start=time.monotonic()
        with sd.InputStream(samplerate=16000,channels=1,dtype="float32",blocksize=1600) as stream:
            while not self.cancel.is_set() and time.monotonic()-start<timeout:
                data,_=stream.read(1600);data=data[:,0].copy()
                loud=float(np.sqrt(np.mean(data*data)))>0.009
                if not begun:
                    pre=(pre+[data])[-4:]
                    if loud:begun=True;blocks=pre[:];quiet=0
                else:
                    blocks.append(data)
                    quiet=quiet+1 if not loud else 0
                    if quiet>=10:break
        if not begun or self.cancel.is_set() or len(blocks)<4:return None
        return np.concatenate(blocks)
    def transcribe(self,audio):
        from faster_whisper import WhisperModel
        if self.model is None:
            path=MODELS/"whisper"
            if not (path/"model.bin").exists():raise RuntimeError("Download voice models using Setup Voice before listening.")
            self.model=WhisperModel(str(path),device="cpu",compute_type="int8",cpu_threads=min(os.cpu_count() or 4,6),local_files_only=True)
        segments,info=self.model.transcribe(audio,beam_size=1,vad_filter=True,condition_on_previous_text=False)
        text=" ".join(s.text.strip() for s in segments).strip()
        lang=info.language if info.language in ("en","es") else None
        return text,lang
    def listen_once(self):
        audio=self.record(12)
        return self.transcribe(audio) if audio is not None else ("",None)
    def wait_for_wake(self):
        # Continuous recognition only while explicitly enabled; discarded speech is never persisted.
        while not self.cancel.is_set():
            audio=self.record(7)
            if audio is None:continue
            text,lang=self.transcribe(audio)
            if self.cancel.is_set():break
            cmd=strip_wake(text)
            if cmd is not None:
                if cmd:return cmd,lang
                return self.listen_once()
        return "",None
    def speak(self,text,lang):
        if not text or self.cancel.is_set():return
        lang="es" if lang=="es" else "en"
        with self.lock:
            model=MODELS/(VOICE_NAMES[lang]+".onnx")
            if not model.exists():raise RuntimeError("Neural voice model is not installed. See Setup Voice.")
            if lang not in self.voices:
                try:from piper_tts import PiperVoice
                except ImportError:from piper import PiperVoice
                self.voices[lang]=PiperVoice.load(str(model))
            # Temporary speech generated on the user's computer by the configured local TTS engine.
            # No recordings, speaker imitation, or cloud upload.
            fd,path=tempfile.mkstemp(suffix=".wav");os.close(fd)
            try:
                with wave.open(path,"wb") as w:self.voices[lang].synthesize_wav(text[:650],w)
                if self.cancel.is_set():return
                self.process=subprocess.Popen(["aplay","-q",path],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                self.process.wait(timeout=80)
            finally:
                if self.process and self.process.poll() is None:self.process.terminate()
                self.process=None
                Path(path).unlink(missing_ok=True)
