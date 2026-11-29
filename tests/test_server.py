import base64
import http.client
import json
import threading
import unittest
from unittest.mock import patch

import server


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.app = server.ServerJarvis(("127.0.0.1", 0), server.H)
        self.port = self.app.server_port
        worker = threading.Thread(target=self.app.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(self.app.server_close)
        self.addCleanup(self.app.shutdown)

    def request(self, url, data=None, headers=None, method=None):
        headers = dict(headers or {})
        if isinstance(data, (dict, list)):
            headers.setdefault("Content-Type", "application/json")
            data = json.dumps(data)
        client = http.client.HTTPConnection("127.0.0.1", self.port, timeout=4)
        try:
            client.request(method or ("GET" if data is None else "POST"), url, data, headers)
            response = client.getresponse()
            body = response.read()
            return response.status, response.headers, body
        finally:
            client.close()

    def test_servizio_e_comandi_locali_senza_un_provider(self):
        with patch.object(server, "env", {}), patch.object(server, "PASSWORD", ""), patch.object(server, "ORIGINE", ""):
            status, headers, pagina = self.request("/")
            self.assertEqual(status, 200)
            self.assertIn(b"Attiva", pagina)
            self.assertEqual(headers["Cache-Control"], "no-store")
            _, _, salute = self.request("/salute")
            self.assertEqual(json.loads(salute), {"ok": True, "ia_configurata": False})
            status, _, chat = self.request("/chat", {"message": "Che ore sono?"}, {
                "Origin": f"http://127.0.0.1:{self.port}", "Sec-Fetch-Site": "same-origin",
            })
            self.assertEqual(status, 200)
            self.assertRegex(json.loads(chat)["reply"], r"Sono le \d\d:\d\d")

    def test_protegge_pagina_e_route_private(self):
        password = "test locale non riutilizzare"
        token = base64.b64encode(f"jarvis:{password}".encode()).decode()
        with patch.object(server, "PASSWORD", password), patch.object(server, "ORIGINE", "https://jarvis.example"):
            for percorso in ("/", "/nota", "/finestre", "/cervello", "/config"):
                result = self.request(percorso)
                self.assertEqual(result[0], 401)
                self.assertIn("Basic", result[1]["WWW-Authenticate"])
            self.assertEqual(self.request("/nota", headers={"Authorization": f"Basic {token}"})[0], 200)
            self.assertEqual(self.request("/nota", headers={"Host": "invalid.example"})[0], 421)
            self.assertEqual(self.request("/salute", headers={
                "Host": "jarvis.example", "Authorization": f"Basic {token}",
            })[0], 200)

    def test_rifiuta_origine_estranea_e_input_invalidi(self):
        with patch.object(server, "PASSWORD", ""), patch.object(server, "chiedi") as chiedi:
            self.assertEqual(self.request("/chat", {"message": "orario"}, {"Origin": "https://altro.example"})[0], 403)
            self.assertEqual(self.request("/chat", "testo", {"Content-Type": "text/plain"})[0], 415)
            self.assertEqual(self.request("/chat", ["un elenco"])[0], 400)
            self.assertEqual(self.request("/chat", {"message": ["un elenco"]})[0], 400)
            self.assertEqual(self.request("/chat", {"message": "a" * 40_000})[0], 413)
            self.assertEqual(self.request("/interazione", {"stato": "parla", "durata": "non numerica"})[0], 400)
            chiedi.assert_not_called()

    def test_chat_parallele_non_confondono_la_cronologia(self):
        iniziata, termina = threading.Event(), threading.Event()

        def chiedi(_):
            iniziata.set()
            termina.wait(3)
            return "Prima risposta."

        esiti = []
        with patch.object(server, "PASSWORD", ""), patch.object(server, "chiedi", chiedi):
            t = threading.Thread(target=lambda: esiti.append(self.request("/chat", {"message": "Primo"})[0]))
            t.start()
            try:
                self.assertTrue(iniziata.wait(2))
                self.assertEqual(self.request("/chat", {"message": "Secondo"})[0], 409)
            finally:
                termina.set()
                t.join()
            self.assertEqual(esiti, [200])
            self.assertEqual(self.request("/chat", {"message": "Secondo"})[0], 200)

    def test_audio_segnala_indisponibilita_anche_in_streaming(self):
        with (patch.object(server, "PASSWORD", ""), patch.object(server, "env", {}),
              patch.object(server.voce_locale, "disponibile", return_value=False)):
            for percorso in ("/tts", "/tts_stream"):
                status, headers, body = self.request(percorso, {"text": "Una prova"})
                self.assertEqual(status, 503)
                self.assertIn("application/json", headers["Content-Type"])
                self.assertIn("Voce", json.loads(body)["errore"])


if __name__ == "__main__":
    unittest.main()
