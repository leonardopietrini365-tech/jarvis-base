import io
import json
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

import cervello
import server


class AppuntiTest(unittest.TestCase):
    def setUp(self):
        contesti = ExitStack()
        self.addCleanup(contesti.close)
        cartella = contesti.enter_context(tempfile.TemporaryDirectory())
        self.cartella = Path(cartella)
        contesti.enter_context(patch.object(cervello, "CERVELLO", self.cartella))
        contesti.enter_context(patch.object(cervello, "INDICE", self.cartella / ".indice.json"))
        contesti.enter_context(patch.object(cervello, "_errore_fino", 0))
        (self.cartella / "note.md").write_text(
            "- 01/11/2026 10:00 Il caffè di Leo\n"
            "- 03/11/2026 10:00 Catalogo paleontologico\n",
            encoding="utf-8",
        )

    def test_ricerca_locale_per_parole_intere_e_accenti(self):
        with patch.object(cervello, "_embedding", side_effect=AssertionError("ricerca locale")):
            testo = cervello.cerca("Cosa ho scritto sul caffe di Leo?")
            self.assertIn("Il caffè di Leo", testo)
            self.assertNotIn("paleontologico", testo)
            self.assertEqual(cervello.ultimi(), ["Il caffè di Leo|nota"])
            self.assertEqual(cervello.ultimi(), [])

    def test_grafo_passivo_non_invia_dati_neppure_con_chiave(self):
        cervello.INDICE.write_text('[0, 1, "danneggiato"]', encoding="utf-8")
        with patch.object(cervello, "_embedding", side_effect=AssertionError("lettura del grafo")):
            grafo = cervello.grafo("chiave-di-prova")
            self.assertEqual(len(grafo["nodi"]), 2)
            self.assertFalse(grafo["semantica"])

    def test_indice_non_accetta_una_risposta_parziale(self):
        vettore = [1] + [0] * (cervello.DIMENSIONI - 1)
        corpo = json.dumps({"embeddings": [{"values": vettore}]}).encode()
        with patch.object(cervello.urllib.request, "urlopen", return_value=io.BytesIO(corpo)) as rete:
            self.assertIn("caffè", cervello.cerca("Caffè", "chiave-di-prova"))
            self.assertEqual(rete.call_count, 1)
            self.assertFalse(cervello.INDICE.exists())


class ConversazioneTest(unittest.TestCase):
    def setUp(self):
        contesti = ExitStack()
        self.addCleanup(contesti.close)
        contesti.enter_context(patch.dict(server.env, {}, clear=True))
        contesti.enter_context(patch.object(server, "storia", []))
        contesti.enter_context(patch.object(server, "storia_confronto", []))
        contesti.enter_context(patch.object(server, "ragionando", False))
        contesti.enter_context(patch.object(server, "ultimo_confronto", 0.0))
        contesti.enter_context(patch.object(server, "ultimo_testo", ""))

    def test_ora_prontezza_e_credenziali_senza_provider(self):
        with patch.object(server, "prova_groq", side_effect=AssertionError("risposta locale")), \
             patch.object(server, "prova_gemini", side_effect=AssertionError("risposta locale")):
            self.assertRegex(server.chiedi("Hey Jarvis, che ore sono?"), r"Sono le \d{2}:\d{2}\.")
            self.assertIn("Sono qui", server.chiedi("Jarvis, sei sveglio?"))
            self.assertIn(".env", server.chiedi("password: non-pubblica"))
            self.assertIn("collegamento autorizzato", server.chiedi("Comprami il cibo per Bruno"))

    def test_posta_e_appunti_restano_fuori_dalla_cronologia(self):
        server.env["GEMINI_API_KEY"] = "chiave-di-prova"
        with patch.object(server, "leggi_posta", return_value="Messaggio riservato") as posta, \
             patch.object(server.cervello, "cerca", return_value="Appunto riservato") as note, \
             patch.object(server, "prova_groq", return_value="Risposta pubblica") as groq, \
             patch.object(server, "prova_gemini", side_effect=AssertionError("provider non richiesto")):
            self.assertIn("Messaggio riservato", server.chiedi("Riassumimi la posta"))
            self.assertIn("Appunto riservato", server.chiedi("Cosa ho scritto sul latte?"))
            posta.assert_called_once_with(massimo=5, importanti=False)
            posta.reset_mock()
            self.assertEqual(server.chiedi("Ci sono email importanti?"), "Messaggio riservato")
            posta.assert_called_once_with(massimo=5, importanti=True)
            note.assert_called_once_with("Cosa ho scritto sul latte?", "")
            groq.assert_not_called()
            self.assertEqual(server.storia, [])
            self.assertEqual(server.chiedi("Spiegami come funziona un equalizzatore"), "Risposta pubblica")
            self.assertEqual(groq.call_args.args[1], [{"ruolo": "user", "testo": "Spiegami come funziona un equalizzatore"}])

    def test_ragionamento_non_invia_testo_automaticamente(self):
        risposta = "Sintesi.\n---\nSpiegazione estesa."
        with patch.object(server, "prova_groq", return_value=risposta), \
             patch.object(server, "invia_telegram", return_value=True) as invia, \
             patch.object(server, "pubblica_nota") as pubblica:
            server.chiedi("Jarvis, ragiona")
            self.assertEqual(server.chiedi("Spiegami la differenza"), risposta)
            invia.assert_not_called()
            pubblica.assert_not_called()
            server.env.update(TELEGRAM_BOT_TOKEN="test", TELEGRAM_CHAT_ID="123")
            self.assertEqual(server.chiedi("Mandamelo su Telegram"), "Messaggio inviato alla chat Telegram collegata.")
            invia.assert_called_once_with(risposta)
            pubblica.assert_called_once_with("INVIATO SU TELEGRAM", risposta)

    def test_invio_non_confermato_non_pubblica_esito_positivo(self):
        server.env.update(TELEGRAM_BOT_TOKEN="12345:" + "a" * 30, TELEGRAM_CHAT_ID="123")
        with patch("telegram_bot.telegram", return_value={}) as invia, patch.object(server, "pubblica_nota") as nota:
            risposta = server.chiedi("Mandami su Telegram: Salve.")
            self.assertIn("non ha confermato", risposta)
            self.assertEqual(invia.call_args.kwargs["text"], "Salve.")
            nota.assert_not_called()

    def test_fallback_esplicito_senza_duplicare_i_tentativi_su_quota(self):
        server.env.update(GROQ_API_KEY="groq-fittizia", GEMINI_API_KEY="gemini-fittizia")
        limite = HTTPError(server.GROQ_URL, 429, "limite", {}, None)
        dati = {"candidates": [{"content": {"parts": [{"text": "ragionamento", "thought": True},
                                                       {"text": "Risposta Gemini."}]}}]}
        with patch.object(server.urllib.request, "urlopen", side_effect=[limite, io.BytesIO(json.dumps(dati).encode())]) as rete:
            self.assertEqual(server.chiedi("Spiega gli integrali"), "Risposta Gemini.")
            self.assertEqual(rete.call_count, 2)
            self.assertEqual(len(server.storia), 2)


if __name__ == "__main__":
    unittest.main()
