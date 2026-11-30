"""Test senza credenziali reali o modelli scaricati. Fake Ollama via HTTP loopback."""
import concurrent.futures
import http.cookiejar
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

os.environ["JARVIS_PROFILE"] = "local"
os.environ["GROQ_API_KEY"] = "fake-not-a-secret"
os.environ["GEMINI_API_KEY"] = "fake-not-a-secret"
import server
import cervello
from local_ai import Core, OllamaProvider, Session, MODELS, ProviderError
from local_memory import MarkdownMemory
from startup_probe import probe
from browser_sessions import BrowserSessions
import local_auth

TOKEN = "test-" + "x" * 40


class FakeOllama(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, data):
        data = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/api/version":
            self.send({"version": "test"})
        elif self.path == "/api/tags":
            self.send({"models": [{"name": n, "digest": h + "0" * (64-len(h))} for n, h in MODELS.items()]})
        else:
            self.send_error(404)

    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path != "/api/chat":
            self.send_error(404)
            return
        self.send({"message": {"content": " | ".join(x["content"] for x in d["messages"] if x["role"] == "user")}})


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fake = ThreadingHTTPServer(("127.0.0.1", 0), FakeOllama)
        threading.Thread(target=cls.fake.serve_forever, daemon=True).start()
        cls.port = cls.fake.server_address[1]
        cls.tmp = tempfile.TemporaryDirectory()
        cls.patch = patch.object(cervello, "CERVELLO", Path(cls.tmp.name))
        cls.patch.start()
        cls.original_core = server.core
        server.core = Core(OllamaProvider({"JARVIS_OLLAMA_PORT": str(cls.port)}), MarkdownMemory())
        cls.http = server.make_server(0, TOKEN)
        threading.Thread(target=cls.http.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:" + str(cls.http.server_address[1])
        cls.blocked = []
        original = socket.socket.connect
        def guard(sock, address):
            if isinstance(address, tuple) and address[0] != "127.0.0.1":
                cls.blocked.append(address[0])
                raise AssertionError("External socket connection attempted")
            return original(sock, address)
        cls.network = patch.object(socket.socket, "connect", guard)
        cls.network.start()

    @classmethod
    def tearDownClass(cls):
        cls.network.stop()
        cls.http.shutdown()
        cls.http.server_close()
        cls.fake.shutdown()
        cls.fake.server_close()
        server.core = cls.original_core
        cls.patch.stop()
        cls.tmp.cleanup()

    def browser(self):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.assertEqual(self.request("/access", {"token":TOKEN}, opener)[0], 200)
        return opener

    def request(self, path, data=None, opener=None, headers=None):
        headers = dict(headers or {})
        if opener is None:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base+path, data=None if data is None else json.dumps(data).encode(), headers=headers)
        try:
            response = opener.open(req, timeout=6)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            return response.status, json.load(response)

    def test_01_start_without_env(self):
        probe(3)

    def test_02_twenty_chat_requests_contract(self):
        browser = self.browser()
        for i in range(20):
            code, data = self.request("/chat", {"message": f"domanda {i}"}, browser)
            self.assertEqual(code, 200)
            self.assertTrue({"reply","neuroni","pezzi"} <= data.keys())
            self.assertIn(f"domanda {i}", data["reply"])

    def test_03_sessions_concurrent(self):
        a,b = self.browser(),self.browser()
        def turn(client, marker):
            self.request("/chat", {"message": marker}, client)
            return self.request("/chat", {"message": "continua"}, client)[1]["reply"]
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            fa,fb = pool.submit(turn,a,"ALFA_SEGRETO"),pool.submit(turn,b,"BETA_SEGRETO")
            x,y = fa.result(),fb.result()
        self.assertIn("ALFA_SEGRETO",x)
        self.assertNotIn("BETA_SEGRETO",x)
        self.assertIn("BETA_SEGRETO",y)
        self.assertNotIn("ALFA_SEGRETO",y)

    def test_04_notes_concurrent(self):
        m = MarkdownMemory()
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            list(pool.map(m.save, [f"progetto unicorno {i}" for i in range(20)]))
        lines=(cervello.CERVELLO/"note.md").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len([line for line in lines if "progetto unicorno" in line]),20)
        for i in range(20):
            self.assertEqual(sum(line.endswith(f"progetto unicorno {i}") for line in lines),1)
        text, nodes = m.search("unicorno")
        self.assertIn("unicorno",text)
        self.assertTrue(nodes)

    def test_04b_utf8_restart(self):
        phrase = "La città è più tranquilla lunedì perché il caffè costa 2,50 €"
        MarkdownMemory().save(phrase)
        self.assertIn(phrase, MarkdownMemory().search("caffè")[0])
        code = ("import sys; from pathlib import Path; import cervello; from local_memory import MarkdownMemory; "
                "cervello.CERVELLO=Path(sys.argv[1]); "
                "assert sys.argv[2] in MarkdownMemory().search('caffè')[0]")
        # ASCII transport of source and arguments avoids Windows console encoding issues.
        code = code.replace("caffè", r"caff\u00e8").replace("sys.argv[2]", ascii(phrase))
        p = subprocess.run([sys.executable,"-X","utf8=0","-c",code,str(cervello.CERVELLO)],
                           capture_output=True, timeout=10)
        self.assertEqual(p.returncode,0,p.stderr.decode("utf-8","replace"))
        self.assertIn(phrase,(cervello.CERVELLO/"note.md").read_text(encoding="utf-8"))

    def test_05_network_and_indirect_paths(self):
        browser = self.browser()
        for q in ["meteo","invia su Telegram","leggi posta","cerca sul web","cosa ricordi di unicorno"]:
            code,data = self.request("/chat",{"message":q},browser)
            self.assertEqual(code,200)
        for path in ["/stato","/config","/cervello","/rientro","/finestre"]:
            self.assertEqual(self.request(path,opener=browser)[0],200)
        with patch.object(server,"sintesi",side_effect=RuntimeError("missing")):
            for path in ["/tts","/tts_stream"]:
                self.assertEqual(self.request(path,{"text":"ciao"},browser)[0],503)
        self.assertIsNone(cervello._embedding(["test"],"fake","RETRIEVAL_QUERY"))
        self.assertEqual(self.blocked,[])
        for script in ["telegram_bot.py","controlla_posta.py"]:
            p = subprocess.run([sys.executable,script],capture_output=True,timeout=5)
            self.assertIn(b"disabilitato",p.stderr)

    def test_06_runtime_unavailable(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            p=OllamaProvider({"JARVIS_OLLAMA_PORT":str(sock.getsockname()[1])})
            start=time.monotonic()
            self.assertFalse(p.status()["runtime_available"])
            self.assertLess(time.monotonic()-start,5)

    def test_07_auth_and_origin(self):
        self.assertEqual(self.request("/cervello")[0],401)
        self.assertEqual(self.request("/chat",{"message":"test"})[0],401)
        self.assertEqual(self.request("/chat",{"message":"test"},headers={"Origin":"https://evil.invalid","X-Jarvis-Token":TOKEN})[0],403)
        self.assertEqual(self.request("/stato",headers={"Host":"evil.invalid","X-Jarvis-Token":TOKEN})[0],403)
        self.assertEqual(self.request("/comando",{"azione":"voce"},self.browser())[0],403)
        self.assertEqual(self.request("/stato",headers={"X-Jarvis-Token":TOKEN})[0],200)

    def test_08_model_configurations(self):
        for model in MODELS:
            p=OllamaProvider({"JARVIS_OLLAMA_PORT":str(self.port),"JARVIS_MODEL":model})
            self.assertTrue(p.status()["model_available"])
            self.assertEqual(p.generate([{"role":"user","content":"ciao"}],True),"ciao")
        with self.assertRaises(ValueError):
            OllamaProvider({"JARVIS_MODEL":"gpt-oss:20b-cloud"})

    def test_09_register_command(self):
        c=Core(server.core.provider,MarkdownMemory())
        c.register("testa",lambda arg,s: "ok "+arg)
        self.assertEqual(c.chat("testa due",Session()),("ok due",[]))
        with self.assertRaises(ValueError):
            c.register("testa",lambda arg,s: "")

    def test_10_duplicate_external_actions_blocked(self):
        browser=self.browser()
        for _ in range(2):
            self.assertIn("disabilitata",self.request("/chat",{"message":"invia su Telegram"},browser)[1]["reply"])
        self.assertEqual(self.blocked,[])

    def test_11_deep_mode_isolated(self):
        a,b=self.browser(),self.browser()
        self.request("/chat",{"message":"Jarvis ragiona"},a)
        self.assertEqual(self.request("/stato",opener=a)[1]["ragionamento"],"profondo")
        self.assertEqual(self.request("/stato",opener=b)[1]["ragionamento"],"rapido")

    def test_11b_token_rotation_and_permissions(self):
        with tempfile.TemporaryDirectory() as td, patch.object(local_auth,"TOKEN_FILE",Path(td)/"private"/"token"):
            with self.assertRaises(FileNotFoundError):
                local_auth.token()
            old=local_auth.token(create=True)
            if os.name=="posix":
                self.assertEqual(local_auth.TOKEN_FILE.stat().st_mode & 0o777,0o600)
                self.assertEqual(local_auth.TOKEN_FILE.parent.stat().st_mode & 0o777,0o700)
            local_auth.rotate()
            new=local_auth.token()
            self.assertFalse(local_auth.valid(old,new))
            self.assertTrue(local_auth.valid(new,new))
        self.assertEqual(self.request("/access",{"token":"wrong"})[0],401)
        self.assertEqual(self.request("/access",{})[0],401)
        self.assertEqual(self.request("/access?token=redacted")[0],400)
        self.assertEqual(self.request("/access",{"token":TOKEN},headers={"Origin":"https://evil.invalid"})[0],403)
        values=[TOKEN]
        original_source=self.http.token_source
        try:
            self.http.token_source=lambda:values[0]
            a=self.browser()
            values[0]="rotated-"+"z"*40
            self.assertEqual(self.request("/stato",headers={"X-Jarvis-Token":TOKEN})[0],401)
            self.assertEqual(self.request("/stato",opener=a)[0],401)
            self.assertEqual(self.request("/access",{"token":TOKEN})[0],401)
            self.assertEqual(self.request("/stato",headers={"X-Jarvis-Token":values[0]})[0],200)
        finally:
            self.http.token_source=original_source
            self.http.current_token()

    def test_11c_expiry_boundaries(self):
        now=[0.0]
        store=BrowserSessions(Session,clock=lambda:now[0],idle=30,maximum=80,capacity=1)
        a=store.create()
        self.assertIsNone(store.create())
        now[0]=29.9
        self.assertIsNotNone(store.get(a)) # polling
        now[0]=30
        self.assertIsNone(store.get(a))
        b=store.create()
        now[0]=59
        self.assertIsNotNone(store.get(b,activity=True))
        now[0]=88
        self.assertIsNotNone(store.get(b,activity=True))
        now[0]=109.9
        self.assertIsNotNone(store.get(b))
        now[0]=110
        self.assertIsNone(store.get(b))
        self.assertIsNotNone(store.create())
        real=self.http.browser_sessions
        now[0]=0
        self.http.browser_sessions=BrowserSessions(Session,clock=lambda:now[0],idle=30,maximum=80,capacity=1)
        try:
            client=self.browser()
            now[0]=29
            self.assertEqual(self.request("/stato",opener=client)[0],200)
            now[0]=30
            self.assertEqual(self.request("/stato",opener=client)[0],401)
            new=self.browser()
            self.assertEqual(self.request("/stato",opener=new)[0],200)
        finally:
            self.http.browser_sessions=real

    def test_11d_native_note_flow(self):
        headers={"X-Jarvis-Token":TOKEN}
        old=self.request("/nota",headers=headers)[1]
        self.request("/chat",{"message":"domanda normale"},headers=headers)
        self.assertEqual(self.request("/nota",headers=headers)[1],old)
        self.request("/chat",{"message":"scrivi da copiare testo fittizio"},headers=headers)
        new=self.request("/nota",headers=headers)[1]
        self.assertNotEqual(new["id"],old["id"])
        self.assertEqual(new["testo"],"testo fittizio")
        self.assertEqual(self.request("/nota",headers=headers)[1],new)
        self.assertEqual(self.request("/nota",opener=self.browser())[1]["testo"],"")
        self.request("/chat",{"message":"appunta nota fittizia"},headers=headers)
        self.assertEqual(self.request("/nota",headers=headers)[1],new)
        self.assertIn("nota fittizia",MarkdownMemory().search("fittizia")[0])

    def test_12_browser_policy(self):
        html=Path("web/index.html").read_text()
        self.assertNotIn("fonts.googleapis.com",html)
        self.assertIn("const SR=null",html)
        opener=self.browser()
        with opener.open(self.base) as resp:
            self.assertIn("connect-src 'self'",resp.headers["Content-Security-Policy"])


if __name__ == "__main__":
    unittest.main()
