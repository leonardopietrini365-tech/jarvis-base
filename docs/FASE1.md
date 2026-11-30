# Fase 1 — Collaudo locale (bozza)
Base: 12bf995c2bda745b18aa27630c5c7a6839df01a0. Non eseguire merge senza valutazione.

## Modelli e installazione esplicita
- Qwen3 4B Instruct 2507 Q4_K_M, 2.5 GB, Apache 2.0, prefisso manifest 0edcdef34593: https://ollama.com/library/qwen3:4b-instruct-2507-q4_K_M
- GPT-OSS 20B, 14 GB, prefisso f38aa0c53da5: https://ollama.com/library/gpt-oss:20b
- I prefissi sono quelli pubblicati dal registry; il controllo non equivale a verifica crittografica di ogni blob. Prima della distribuzione verificare il digest completo e le licenze.
- Nessun download automatico. Installare Ollama esplicitamente; usare un runtime locale senza cloud (OLLAMA_NO_CLOUD=1, OLLAMA_HOST=127.0.0.1:11434), verificare le impostazioni del runtime e bloccare l'egress se necessario. Avviare il daemon con questi parametri prima di Jarvis. Solo con autorizzazione al download: ollama pull qwen3:4b-instruct-2507-q4_K_M oppure ollama pull gpt-oss:20b.
- python hardware_info.py: stima RAM, CPU, GPU, spazio, scelta indicativa; nessun download.
- Variabili: JARVIS_PROFILE=local (default), JARVIS_MODEL, JARVIS_OLLAMA_PORT=11434, JARVIS_TIMEOUT=90, JARVIS_CONTEXT=4096, JARVIS_TEMPERATURE=0.3, JARVIS_MAX_TOKENS=800. Non serve .env.
- Cloud solo opt-in (JARVIS_PROFILE=cloud, JARVIS_CLOUD_PROVIDER=groq o gemini, relativa chiave). Il messaggio corrente viene trasmesso al provider: non inserire dati personali. Nessun fallback e nessuna memoria nei prompt cloud. Integrazioni esterne sospese anche in cloud nella fase 1.

## Prova isolata su Mac
1. Creare un worktree separato: git worktree add ../jarvis-fase1 feature/local-ai-core. Non copiare .env o appunti personali.
2. Installare esplicitamente le dipendenze in un venv e i modelli vocali Vosk/Kokoro dopo autorizzazione. Usare il modello Ollama già installato oppure effettuare il download esplicito sopra. Avviare Ollama locale.
3. Eseguire python -m unittest discover -s tests -v; poi python server.py (oppure ./avvia.sh). Per il browser aprire /access senza query. Individuare il file privato con python -m local_auth path, aprirlo localmente e incollare il token nel campo password; non copiarlo in log o URL. Ruotare con python -m local_auth rotate; le vecchie sessioni vengono invalidate al successivo accesso. I vecchi .jarvis-token del worktree non sono più utilizzati; eliminarli dopo verifica senza divulgarne il valore.
4. Verificare /stato, inviare venti richieste italiane, provare Jarvis ragiona / rapido, salvare e recuperare appunti fittizi. Ripetere offline con rete disattivata.
5. Concedere permesso microfono a Terminale, avviare ascolta_sveglia.py e avvia_hud.sh. Pronunciare Hey Jarvis ed Ehi Jarvis, dettare una domanda italiana, ascoltare la risposta Kokoro, dire torna in standby; ripetere 10 volte. Registrare successi, falsi risvegli, latenza e problemi. Il riconoscimento del browser è disabilitato.
6. Spegnere Ollama, verificare errore entro 5 secondi, senza fallback; ripetere con Kokoro assente, verificare errore voce. Non usare dati reali.
7. Benchmark: python benchmark_local.py (20 richieste, non scarica modelli). Ripetere per entrambi i modelli; annotare hardware e digest. TTFT non disponibile con risposta non-streaming.
8. Rollback: fermare i processi del worktree, tornare al worktree originale senza sovrascrivere appunti o .env. Non ripristinare token di prova. Rimuovere il worktree solo dopo aver salvato eventuali dati di test.

## Limiti aperti
Test automatici simulati, nessuna prova fisica del Mac. La rete del browser è limitata tramite CSP; non è una sandbox di sistema. Ollama è un processo distinto: verificare assenza egress anche a livello OS. La memoria Markdown è condivisa intenzionalmente tra sessioni autorizzate; cronologia separata per browser, client nativi condividono una sessione operatore. Il lock Markdown vale per un singolo processo server; accessi da editor esterni non coordinati. TTS stream ora bufferizzato, da verificare latenza. Nessuna integrazione esterna attiva, quindi nessun invio o duplicato possibile; futura riattivazione richiede idempotenza persistente. Nessuna equivalenza con teacher dichiarata.

## Correzioni post-audit
- Soglie proposte, non approvate: 1800 s inattività, 28800 s durata massima (JARVIS_SESSION_IDLE e JARVIS_SESSION_MAX). Solo chat e comando esplicito rapido/profondo rinnovano inattività; polling non rinnova. I client nativi non scadono.
- Comando nativo `scrivi da copiare <richiesta>` genera testo con provider locale e aggiorna la finestra note; `appunta` resta persistente su Markdown. Browser non può pubblicare la nota nativa.
- Avvio: `python tests/startup_probe.py` e suite completa; 10 s invariati; marker monotoni e stack a 8 s. Primo tentativo nuovo token/directory, successivi warm; non equivale a cache OS fredda. Nessuna causa dello stallo storico ancora provata.
- Lettura Markdown UTF-8 (BOM ammesso), errori di codifica non ignorati. File legacy non UTF-8 richiedono conversione esplicita con backup.
- Token per utente/worktree, permessi POSIX 0700/0600, Windows directory in profilo utente con ACL esplicita; verifica da secondo utente standard ancora obbligatoria. Non assumere sicurezza ACL da test con stesso utente.
