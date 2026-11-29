import base64
import json
import stat
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch
from urllib.error import HTTPError

import ascolta_sveglia
import jarvis_config


class ClientLocaleTest(unittest.TestCase):
    def test_credenziali_limitate_all_origine_e_a_https(self):
        with patch.multiple(jarvis_config, SERVER="http://127.0.0.1:8765", PORTA=8765,
                            ORIGINE="https://jarvis.example.test", PASSWORD="password-di-prova"):
            for url in ("http://127.0.0.1:8765/chat", "https://jarvis.example.test:443/chat"):
                valore = jarvis_config.intestazioni_jarvis(url)["Authorization"]
                self.assertEqual(base64.b64decode(valore.removeprefix("Basic ")), b"jarvis:password-di-prova")
            for url in ("http://127.0.0.1:8766", "https://jarvis.example.test.altro.test", "http://jarvis.example.test"):
                self.assertNotIn("Authorization", jarvis_config.intestazioni_jarvis(url))
        with patch.multiple(jarvis_config, SERVER="http://jarvis.example.test", PASSWORD="password-di-prova"):
            with self.assertRaisesRegex(ValueError, "HTTPS"):
                jarvis_config.richiesta_jarvis("/chat", {"message": "dato privato"}, base=jarvis_config.SERVER)

    def test_richiesta_locale_e_redirect_rifiutato(self):
        ricevute = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                dati = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                ricevute.append((self.path, self.headers.get("Authorization"), dati))
                if self.path == "/reindirizza":
                    self.send_response(302)
                    self.send_header("Location", "/destinazione")
                    self.end_headers()
                else:
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b'{"ok": true}')

            def do_GET(self):
                ricevute.append((self.path, self.headers.get("Authorization"), None))
                self.send_error(404)

            def log_message(self, *argomenti):
                pass

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{server.server_port}"
                with patch.multiple(jarvis_config, SERVER=base, PORTA=server.server_port, PASSWORD="prova"):
                    self.assertEqual(jarvis_config.leggi_json_jarvis("/comando", {"azione": "ascolta"}, base=base), {"ok": True})
                    with self.assertRaises(HTTPError) as errore:
                        jarvis_config.leggi_json_jarvis("/reindirizza", {}, base=base)
                    self.assertEqual(errore.exception.code, 302)
                    errore.exception.close()
            finally:
                server.shutdown()
                thread.join()
        self.assertEqual(ricevute, [("/comando", "Basic amFydmlzOnByb3Zh", {"azione": "ascolta"}),
                                    ("/reindirizza", "Basic amFydmlzOnByb3Zh", {})])


class OrecchioLocaleTest(unittest.TestCase):
    def test_frasi_risveglio_e_riposo(self):
        for testo in ("Hey Jarvis", "ehi, giarvis", "Svegliati Jarvis"):
            self.assertTrue(ascolta_sveglia.e_la_sveglia(testo))
        for testo in ("ho detto hey Jarvis", "ehi guarda qui", "hey jarvissimo", "riposo Jarvis"):
            self.assertFalse(ascolta_sveglia.e_la_sveglia(testo))
        for testo in ("Riposo Jarvis", "Jarvis, riposo!", "vai in attesa"):
            self.assertTrue(ascolta_sveglia.e_attesa(testo))
        self.assertFalse(ascolta_sveglia.e_attesa("ricordami il riposo Jarvis"))

    def test_audio_in_file_privato_rimosso_alla_fine(self):
        percorsi = []

        def suona(percorso):
            file_audio = Path(percorso)
            self.assertEqual(stat.S_IMODE(file_audio.stat().st_mode), 0o600)
            self.assertEqual(file_audio.read_bytes(), b"audio simulato")
            percorsi.append(file_audio)

        with patch.object(ascolta_sveglia, "suona", side_effect=suona), patch.object(ascolta_sveglia, "segnala"):
            ascolta_sveglia.riproduci(b"audio simulato")
            ascolta_sveglia.riproduci(b"audio simulato")
        self.assertNotEqual(percorsi[0], percorsi[1])
        self.assertTrue(all(not percorso.exists() for percorso in percorsi))
