import unittest
from unittest.mock import patch
import tempfile
from pathlib import Path
import core
from core import parse, strip_wake, language, public_topic, safe_url, Assistant, Source, Result
class Tests(unittest.TestCase):
    def test_intents(self):
        rows={"weather in Madrid":"weather","clima en Madrid":"weather","look for the news about markets":"news","noticias sobre Apple":"news","price AAPL":"quote","precio BTC/USD":"quote","open brave":"desktop","abre navegador":"desktop","abre configuración":"desktop","show my device status":"status","estado del sistema":"status","open source 1":"source","abre fuente 2":"source","watch BTC/USD":"watch","alert AAPL above 200":"alert","alerta AAPL por debajo de 200":"alert","buy AAPL":"no_trade","vende BTC":"no_trade"}
        for a,b in rows.items():
            with self.subTest(a=a):self.assertEqual(parse(a).kind,b)
    def test_wake(self):
        self.assertEqual(strip_wake("Hey NovaDesk, weather in Madrid"),"weather in Madrid")
        self.assertEqual(strip_wake("Hola Nova Desk abre navegador"),"abre navegador")
        self.assertIsNone(strip_wake("I mentioned NovaDesk in passing"))
        self.assertIsNone(strip_wake("I am not asking you to open a browser"))
    def test_language(self):
        self.assertEqual(language("Noticias sobre el mercado"),"es")
        self.assertEqual(language("weather in Madrid"),"en")
    def test_public_only(self):
        self.assertRaises(ValueError,public_topic,"token: abc123")
        self.assertRaises(ValueError,public_topic,"hello@example.com")
        self.assertEqual(public_topic("news about markets"),"news about markets")
        self.assertFalse(safe_url("file:///etc/passwd"))
        self.assertFalse(safe_url("javascript:alert(1)"))
        self.assertTrue(safe_url("https://example.com/news"))
    def test_weather(self):
        geo={"results":[{"name":"Madrid","country":"Spain","latitude":40.4,"longitude":-3.7}]}
        data={"current":{"temperature_2m":10,"apparent_temperature":8,"weather_code":0,"wind_speed_10m":5,"time":"2026-12-24T18:00"},"daily":{"temperature_2m_min":[5],"temperature_2m_max":[12],"precipitation_probability_max":[20]}}
        with patch("core.get_json",side_effect=[geo,data]):
            r=core.weather("Madrid","es");self.assertIn("Despejado",r.text);self.assertIn("Madrid",r.text);self.assertTrue(r.sources)
    def test_quote(self):
        with patch("core.get_json",return_value={"close":"200.4","datetime":"2026-12-24","currency":"USD","exchange":"NASDAQ"}):
            r=core.quote("AAPL","dummy");self.assertEqual(r["price"],200.4);self.assertIn("May be delayed",core.quote_result(r,"en").text)
        with self.assertRaises(ValueError):core.quote("AAPL","")
    def test_no_trade(self):
        with patch("core.read_settings",return_value={}):
            a=Assistant()
            with patch("core.desktop_open") as f:
                self.assertIn("do not execute",a.run("buy AAPL","en").text)
                f.assert_not_called()
    def test_watchlist(self):
        with tempfile.TemporaryDirectory() as d,patch("core.BASE",Path(d)):
            a=Assistant();a.run("watch AAPL","en");a.run("alert AAPL above 200","en");self.assertIn("AAPL",a.run("watchlist","en").text)
            self.assertEqual((Path(d)/"settings.json").stat().st_mode & 0o777,0o600)
            a.settings["twelve_key"]="mock"
            with patch("core.quote",return_value={"price":220,"currency":"USD","time":"test","symbol":"AAPL"}):self.assertEqual(len(a.poll_alerts()),1);self.assertEqual(len(a.poll_alerts()),0)
    def test_source_only(self):
        with patch("core.read_settings",return_value={}),patch("core.webbrowser.open",return_value=True) as f:
            a=Assistant();a.sources=[Source("Source","https://example.com/")]
            a.run("open source 1","en");f.assert_called_once_with("https://example.com/",new=2)
    def test_desktop_allowlist(self):
        with patch("core.shutil.which",return_value="/usr/bin/dolphin"),patch("core.subprocess.Popen") as f:
            core.desktop_open("files");self.assertEqual(f.call_args.args[0],["/usr/bin/dolphin"])
        with patch("core.shutil.which",return_value=None):
            with self.assertRaises(RuntimeError):core.desktop_open("rm -rf /")
class ReviewTests(unittest.TestCase):
    def test_provider_separation(self):
        legacy={"ai_provider":"NVIDIA","ai_key":"mock-nvidia","ai_model":"test-model"}
        self.assertEqual(core.provider_credentials(legacy,"NVIDIA")["key"],"mock-nvidia")
        self.assertEqual(core.provider_credentials(legacy,"OpenAI")["key"],"")
        accounts=core.account_map(legacy)
        accounts["OpenAI"]={"key":"mock-openai","model":"openai-model"}
        settings={"ai_provider":"OpenAI","ai_accounts":accounts}
        self.assertEqual(core.provider_credentials(settings)["key"],"mock-openai")
        self.assertEqual(core.provider_credentials(settings,"NVIDIA")["key"],"mock-nvidia")
    def test_authenticated_redirect_denied(self):
        self.assertIsNone(core.NoRedirect().redirect_request(None,None,302,"",{},"https://example.org/"))
        with self.assertRaises(ValueError):core.provider_request({"ai_provider":"OpenAI","ai_accounts":{"NVIDIA":{"key":"mock","model":"x"}}},"/models")
    def test_private_links(self):
        for url in ["http://localhost/","http://127.0.0.1:8000/admin","http://192.168.1.2","https://host.local","http://[::1]/","https://user:pass@example.org/","http://10.0.0.1"]:
            self.assertFalse(core.safe_url(url),url)
        self.assertTrue(core.safe_url("https://news.google.com/rss/articles/example"))
    def test_settings_atomic_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)/"cfg";base.mkdir();victim=Path(d)/"victim";victim.write_text("untouched")
            (base/"settings.json").symlink_to(victim)
            with patch("core.BASE",base):
                self.assertEqual(core.read_settings(),{})
                core.write_settings({"test":"value"})
                self.assertEqual(victim.read_text(),"untouched")
                self.assertFalse((base/"settings.json").is_symlink())
                self.assertEqual((base/"settings.json").stat().st_mode&0o777,0o600)
    def test_specific_browser(self):
        self.assertEqual(parse("open brave").arg,"brave")
        with patch("core.shutil.which",side_effect=lambda x:"/usr/bin/brave-browser" if x=="brave-browser" else None),patch("core.subprocess.Popen") as f:
            core.desktop_open("brave");self.assertEqual(f.call_args.args[0],["/usr/bin/brave-browser"])
    def test_bad_quote(self):
        with patch("core.get_json",return_value={"close":"NaN"}):
            with self.assertRaises(RuntimeError):core.quote("AAPL","mock")
    def test_secret_not_sent(self):
        with patch("core.read_settings",return_value={}),patch("core.ask_model") as f:
            a=Assistant();self.assertIn("Settings",a.run("api key: fakekey","en").text);f.assert_not_called()
    def test_limit_poll(self):
        with tempfile.TemporaryDirectory() as d,patch("core.BASE",Path(d)):
            a=Assistant();a.settings["twelve_key"]="mock"
            for j in range(10):a.run(f"alert ST{j} above 100","en")
            with patch("core.quote",return_value={"price":99,"currency":"USD","time":"test","symbol":"test"}) as f:
                a.poll_alerts();self.assertEqual(f.call_count,4)
                a.poll_alerts();self.assertEqual(f.call_count,8)
    def test_resample_and_playback(self):
        try:import numpy as np
        except ImportError:self.skipTest("optional numpy not installed")
        from voice import to_whisper_rate,playback_command
        for hz in (16000,44100,48000):
            out=to_whisper_rate(np.ones(hz,dtype=np.float32),hz);self.assertEqual(len(out),16000);self.assertEqual(out.dtype,np.float32);self.assertTrue(np.isfinite(out).all())
        with patch("voice.shutil.which",side_effect=lambda x:"/usr/bin/paplay" if x=="paplay" else None):
            self.assertEqual(playback_command("/tmp/test.wav"),["/usr/bin/paplay","/tmp/test.wav"])
if __name__=="__main__":unittest.main()
