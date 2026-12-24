"""Headless Tk UI regression checks. Run with xvfb-run on a Linux developer PC."""
import os,unittest
from unittest.mock import patch
import tempfile
from pathlib import Path
try:
    import tkinter as tk
    from app import App
except ImportError:
    tk=None
from core import Source,Result

@unittest.skipIf(tk is None or not os.environ.get("DISPLAY"), "Tk/X display required")
class TestWorkspace(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.patch=patch("core.BASE",Path(self.temp.name));self.patch.start()
        self.root=tk.Tk()
        self.app=App(self.root,preview=True);self.app.speech.set(False)
        self.root.geometry("1280x720");self.root.update()
    def tearDown(self):
        self.app.closing=True;self.root.destroy();self.patch.stop();self.temp.cleanup()
    def test_chat_and_voice_modes(self):
        a=self.app
        self.assertFalse(a.listening);self.assertFalse(a.wake)
        a.show_mode("voice");self.root.update()
        self.assertTrue(a.voiceview.winfo_ismapped());self.assertFalse(a.left.winfo_ismapped())
        self.assertGreater(len(a.orb.find_all()),50)
        self.assertTrue(a.vmic.winfo_ismapped())
        a.show_mode("chat");self.root.update()
        self.assertTrue(a.left.winfo_ismapped());self.assertFalse(a.voiceview.winfo_ismapped())
    def test_session_context(self):
        a=self.app
        a.append("You","First question")
        a.append("NovaDesk","First answer")
        a.bot.sources=[Source("One","https://example.com/")]
        a.new_chat()
        a.append("You","Second question");a.append("NovaDesk","Second answer")
        a.session_list.selection_clear(0,"end");a.session_list.selection_set(0);a.select_session()
        self.assertIn("First answer",a.transcript.get("1.0","end"))
        self.assertNotIn("Second answer",a.transcript.get("1.0","end"))
        self.assertEqual(a.voice_latest.get(),"First answer")
        self.assertEqual(a.bot.sources[0].title,"One")
    def test_compact_layout(self):
        a=self.app;a.show_mode("voice");self.root.geometry("900x580");self.root.update()
        self.assertFalse(a.right.winfo_ismapped());self.assertTrue(a.vstop.winfo_ismapped())
        a.toggle_tools();self.root.update();self.assertTrue(a.right.winfo_ismapped())
        a.toggle_tools();self.root.update();self.assertFalse(a.right.winfo_ismapped())
        a.change_lang("es",save=False);self.assertIn("Hablar",a.vmic.cget("text"))
        self.assertIn("Detener",a.vstop.cget("text"))

if __name__=="__main__":unittest.main()
