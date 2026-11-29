import hashlib
import io
import json
import os
import queue
import tempfile
import threading
import unittest
from base64 import urlsafe_b64decode
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import ProxyHandler, build_opener

import controlla_posta
import gmail_lettura
import telegram_bot


class GmailTest(unittest.TestCase):
    config = {"GMAIL_CLIENT_ID": "client-di-prova", "GMAIL_CLIENT_SECRET": "segreto-di-prova",
              "EMAIL_ESCLUDI": "notizie.example, false query"}

    def test_consenso_loopback_con_scope_stato_e_pkce(self):
        risposta_callback = queue.Queue()
        dati_browser = {}

        def apri_browser(url):
            query = parse_qs(urlsplit(url).query)
            dati_browser.update(query)

            def callback():
                opener = build_opener(ProxyHandler({}))
                ritorno = query["redirect_uri"][0]
                try:
                    with opener.open(ritorno + "?" + urlencode({"state": "errato", "code": "codice-errato"}), timeout=3):
                        risposta_callback.put(None)
                except HTTPError as errore:
                    risposta_callback.put(errore.code)
                with opener.open(ritorno + "?" + urlencode({"state": query["state"][0], "code": "codice-valido"}), timeout=3) as esito:
                    risposta_callback.put(esito.status)

            threading.Thread(target=callback, daemon=True).start()
            return True

        with tempfile.TemporaryDirectory() as directory:
            percorso = Path(directory) / "gmail.json"
            dati = {"scope": gmail_lettura.SCOPE, "token_type": "Bearer", "refresh_token": "rinnovo-di-prova"}
            with patch.object(gmail_lettura.webbrowser, "open", side_effect=apri_browser), patch.object(
                    gmail_lettura, "_richiedi", return_value=dati) as richiesta:
                gmail_lettura.collega(self.config, percorso)
            self.assertEqual([risposta_callback.get(timeout=3), risposta_callback.get(timeout=3)], [400, 200])
            self.assertEqual(dati_browser["scope"], [gmail_lettura.SCOPE])
            self.assertEqual(dati_browser["code_challenge_method"], ["S256"])
            self.assertEqual(dati_browser["access_type"], ["offline"])
            modulo = richiesta.call_args.kwargs["modulo"]
            self.assertEqual(modulo["code"], "codice-valido")
            sfida = dati_browser["code_challenge"][0]
            self.assertEqual(urlsafe_b64decode(sfida + "="), hashlib.sha256(modulo["code_verifier"].encode()).digest())
            self.assertTrue(gmail_lettura.gmail_configurata(self.config, percorso))
            if os.name == "posix":
                self.assertEqual(percorso.stat().st_mode & 0o777, 0o600)
            with patch.object(gmail_lettura, "_richiedi") as revoca:
                gmail_lettura.scollega(percorso)
            revoca.assert_called_once_with(gmail_lettura.REVOCA, modulo={"token": "rinnovo-di-prova"}, leggi_json=False)
            self.assertFalse(percorso.exists())

    def test_ricerca_readonly_e_scarto_scope_ampliato(self):
        with tempfile.TemporaryDirectory() as directory:
            percorso = Path(directory) / "gmail.json"
            gmail_lettura._salva_token({"scope": gmail_lettura.SCOPE, "client_id": self.config["GMAIL_CLIENT_ID"],
                                       "refresh_token": "rinnovo-di-prova"}, percorso)
            dati = {"scope": gmail_lettura.SCOPE, "token_type": "Bearer", "access_token": "accesso-di-prova"}
            lista = {"messages": [{"id": "a"}, {"id": "../b"}]}
            dettagli = {"snippet": "Una\n anteprima", "payload": {"headers": [{"name": "Subject", "value": "Ordine"}]}}
            with patch.object(gmail_lettura, "_richiedi", side_effect=[dati, lista, dettagli]) as richiesta:
                gmail = gmail_lettura.Gmail(self.config, percorso)
                self.assertEqual(gmail.elenco(importanti=True), ["a"])
                self.assertEqual(gmail.anteprima("a"), {"da": "", "oggetto": "Ordine", "testo": "Una anteprima"})
            query = parse_qs(urlsplit(richiesta.call_args_list[1].args[0]).query)
            self.assertEqual(query["labelIds"], ["INBOX", "IMPORTANT"])
            self.assertEqual(query["q"], ["newer_than:3d -from:notizie.example"])
            self.assertIn("fields=", richiesta.call_args_list[2].args[0])
            dati["scope"] += " https://www.googleapis.com/auth/gmail.modify"
            with patch.object(gmail_lettura, "_richiedi", return_value=dati):
                with self.assertRaisesRegex(RuntimeError, "sola lettura"):
                    gmail_lettura.Gmail(self.config, percorso)


class AvvisiPostaTest(unittest.TestCase):
    def test_avviso_esplicito_senza_leggere_il_contenuto(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(controlla_posta, "Gmail") as gmail:
            percorso = Path(directory)
            notifica = Mock(return_value=True)
            with self.assertRaisesRegex(RuntimeError, "disattivati"):
                controlla_posta.controlla({}, percorso, notifica)
            gmail.assert_not_called()
            posta = gmail.return_value
            posta.account = "account-di-prova"
            posta.elenco.side_effect = [["vecchia"], ["nuova", "vecchia", "nuova"], ["nuova", "vecchia"]]
            configurata = {"JARVIS_POSTA_AVVISI": "1"}
            self.assertEqual(controlla_posta.controlla(configurata, percorso, notifica), 0)
            notifica.assert_not_called()
            self.assertEqual(controlla_posta.controlla(configurata, percorso, notifica), 1)
            self.assertEqual(controlla_posta.controlla(configurata, percorso, notifica), 0)
            posta.anteprima.assert_not_called()
            notifica.assert_called_once_with("Gmail segnala un nuovo messaggio importante. Apri Gmail per leggerli.")
            dati = json.loads((percorso / "posta_importanti.json").read_text())
            self.assertIn("un nuovo messaggio importante", dati[0]["testo"])
            self.assertNotIn("vecchia", dati[0]["testo"])


class TelegramTest(unittest.TestCase):
    token = "123456:" + "x" * 32
    chat_id = 123

    def update(self, *, chat=None, mittente=None, **dati):
        return {"message": {"chat": {"type": "private", "id": self.chat_id} if chat is None else chat,
                            "from": {"id": self.chat_id, "is_bot": False} if mittente is None else mittente, **dati}}

    def test_solo_chat_privata_e_mittente_esatto(self):
        with patch.object(telegram_bot, "telegram") as invia, patch.object(
                telegram_bot, "chiedi_a_jarvis", return_value="Ricevuto") as chiedi:
            for update in (
                self.update(chat={"type": "group", "id": self.chat_id}, text="Manda un messaggio"),
                self.update(mittente={"id": 999, "is_bot": False}, text="Manda un messaggio"),
                self.update(mittente={"id": self.chat_id, "is_bot": True}, text="Manda un messaggio"),
                self.update(forward_origin={}, text="Manda un messaggio"),
            ):
                telegram_bot.gestisci_update(update, self.token, self.chat_id, {})
            invia.assert_not_called()
            chiedi.assert_not_called()
            telegram_bot.gestisci_update(self.update(text="Dimmi l’ora"), self.token, self.chat_id, {})
            chiedi.assert_called_once_with("Dimmi l’ora")
            invia.assert_called_once_with(self.token, "sendMessage", chat_id=self.chat_id, text="Ricevuto")

    def test_vocale_richiede_opt_in_e_risposta_telegram_effettiva(self):
        with patch.object(telegram_bot, "telegram") as invia, patch.object(telegram_bot, "scarica_vocale") as scarica:
            telegram_bot.gestisci_update(self.update(voice={"file_id": "file"}), self.token, self.chat_id, {})
            scarica.assert_not_called()
            self.assertIn("I vocali sono disattivati", invia.call_args.kwargs["text"])
        with patch.object(telegram_bot._HTTPS, "open", return_value=io.BytesIO(b'{"ok":false}')):
            with self.assertRaisesRegex(RuntimeError, "non ha confermato"):
                telegram_bot.telegram(self.token, "sendMessage", chat_id=self.chat_id, text="Una prova")
        risposta = b'{"ok":true,"result":{"chat":{"id":999},"message_id":1}}'
        with patch.object(telegram_bot._HTTPS, "open", return_value=io.BytesIO(risposta)):
            with self.assertRaisesRegex(RuntimeError, "chat prevista"):
                telegram_bot.telegram(self.token, "sendMessage", chat_id=self.chat_id, text="Una prova")

    def test_id_rifiuta_gruppi_e_config_invalida(self):
        with self.assertRaisesRegex(ValueError, "ID numerico positivo"):
            telegram_bot.configurazione_telegram({"TELEGRAM_BOT_TOKEN": self.token, "TELEGRAM_CHAT_ID": "-123"})
        self.assertEqual(telegram_bot.configurazione_telegram(
            {"TELEGRAM_BOT_TOKEN": self.token, "TELEGRAM_CHAT_ID": "123"}), (self.token, self.chat_id))


if __name__ == "__main__":
    unittest.main()
