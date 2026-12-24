import os,json,unittest,threading,tempfile,urllib.request,urllib.error,time
from pathlib import Path
from unittest.mock import patch
from webui import Workspace,create_server
from core import Result,Source
class TestWeb(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.config=patch("core.BASE",Path(self.tmp.name));self.config.start()
        self.app=Workspace();self.app.speech=False;self.server=create_server(self.app)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.base=f"http://127.0.0.1:{self.server.server_port}";self.token=self.server.token
    def tearDown(self):
        self.app.stop_voice();self.server.shutdown();self.server.server_close();self.config.stop();self.tmp.cleanup()
    def request(self,path,body=None,headers=None,auth=True):
        h={"X-Nova-Session":self.token,"Content-Type":"application/json"} if auth else {"Content-Type":"application/json"}
        h.update(headers or {})
        return urllib.request.urlopen(urllib.request.Request(self.base+path,headers=h,data=None if body is None else json.dumps(body).encode()),timeout=4)
    def test_auth_and_origin(self):
        for kwargs in ({"auth":False},{"headers":{"Origin":"https://bad.example"}},{"headers":{"Host":"evil.example"}}):
            with self.assertRaises(urllib.error.HTTPError) as exc:self.request("/api/state",**kwargs)
            self.assertEqual(exc.exception.code,403)
        with self.request("/api/state") as r:state=json.load(r)
        self.assertEqual(state["mode"],"idle");self.assertFalse(state["wake"])
    def test_paths(self):
        with self.request("/",auth=False) as r:self.assertIn(b"NovaDesk",r.read())
        with self.assertRaises(urllib.error.HTTPError):self.request("/../core.py",auth=False)
    def test_session_isolation(self):
        first=self.app.session()["id"];self.app.bot.sources=[Source("Source","https://example.com")]
        self.app.session()["messages"].append({"role":"assistant","text":"First session"})
        self.app.new_session();self.assertEqual(self.app.state()["sources"],[])
        self.app.select(first);self.assertEqual(self.app.state()["sources"][0]["title"],"Source")
        self.assertIn("First session",self.app.state()["messages"][-1]["text"])
    def test_keys_never_echoed(self):
        with self.request("/api/settings",{"provider":"NVIDIA","key":"mock-nvidia","model":"model"}) as r:txt=r.read().decode()
        self.assertNotIn("mock-nvidia",txt)
        with self.request("/api/settings",{"provider":"OpenAI","key":"","model":""}) as r:result=json.load(r)
        self.assertFalse(result["accounts"]["OpenAI"]["configured"])
        self.assertTrue(result["accounts"]["NVIDIA"]["configured"])
    def test_send_read_only(self):
        with self.request("/api/chat",{"text":"Buy AAPL"}) as r:self.assertEqual(r.status,200)
        for _ in range(100):
            if not self.app.busy:break
            time.sleep(.01)
        self.assertIn("do not execute",self.app.state()["messages"][-1]["text"])
if __name__=="__main__":unittest.main()
