# J.A.R.V.I.S. 1.0 Base

Un assistente personale **in italiano**, ispirato al maggiordomo digitale dei film: lo chiami con la voce
("Svegliati Jarvis"), gli scrivi da una pagina web con il nucleo animato, lo usi dallo smartphone o da Telegram,
e ti aiuta a consultare la posta. Puoi usare i comandi locali subito e aggiungere i servizi IA e la voce a scelta.

Questa è la versione **Base**: la prima interfaccia e le funzioni essenziali.

> 🇬🇧 *Italian-language personal assistant with a web dashboard, optional Groq/Gemini, local voice, Telegram and read-only Gmail.*

<p align="center"><img src="immagini/hud-mac.jpg" alt="L'HUD di J.A.R.V.I.S. sulla scrivania del Mac" width="900"></p>

> 💙 **Ti piace Jarvis?** Lo sviluppo va avanti sul mio canale: supportami iscrivendoti e guarda i video per idee e
> ispirazione per il tuo Jarvis → [YouTube](https://www.youtube.com/@andreabuzzatti) ·
> [Instagram](https://www.instagram.com/andreabuzzatti) · [TikTok](https://www.tiktok.com/@andreabuzzatti)

---

## Cosa sa fare

| | |
|---|---|
| 🎙️ **Voce** | Dì *«Hey Jarvis»* e parla. Dì *«Riposo Jarvis»* per tornare in attesa. L’agente locale usa Vosk per l’ascolto e Kokoro per la sintesi. |
| 🖥️ **Pagina web** | Il pannello J.A.R.V.I.S. con il nucleo di neuroni animato, ora, meteo, stato dei servizi e la rete dei tuoi appunti. Si apre nel browser, anche come "app" sulla schermata Home dello smartphone. |
| 🧠 **Conversazione IA** | Risposte con Groq o Gemini, con passaggio di riserva se configuri entrambi. *«Jarvis ragiona»* chiede una risposta approfondita. Ricerca web con Tavily facoltativa. |
| 📝 **Appunti** | *«Appunta: …»* salva una nota. *«Cosa ho scritto su …?»* la cerca localmente. La ricerca per significato si abilita a parte. |
| ✉️ **Posta** | Cerca e legge estratti Gmail con `gmail.readonly`. Gli avvisi facoltativi usano l’etichetta Importante di Gmail e comunicano il conteggio dei nuovi messaggi. |
| 📱 **Telegram** | Scrivi al bot dalla chat privata abbinata. La trascrizione dei vocali si abilita a parte. *«Mandamelo su Telegram»* invia l’ultima risposta alla chat abbinata. |
| 💠 **HUD per Mac** | Sulla scrivania del Mac: pannello blu trasparente (ora, meteo, batteria, servizi, posta), un globo indipendente che cambia colore quando Jarvis ascolta, pensa o parla, finestre a vetro (posta importante, rete degli appunti, conversazione) che si dissolvono quando lavori in un'altra app, e la finestra delle note da copiare. |

---

## Come appare

*Immagini di esempio con dati di prova (utente "Mario", meteo di Milano).*

### HUD esclusivo per Mac
Direttamente sulla scrivania, sopra le altre app: il pannello blu a sinistra, il **globo** al centro, le **finestre a
vetro** a destra (posta importante, rete degli appunti, conversazione) e la **nota** con il testo appena inviato su
Telegram, pronta da copiare.

<img src="immagini/hud-mac.jpg" alt="HUD di Jarvis sul Mac con globo e finestre di vetro" width="900">

Il **globo** cambia colore con quello che fa Jarvis: blu a riposo, oro mentre ascolta, arancio e più grande mentre parla.

<img src="immagini/globo.jpg" alt="Il globo di Jarvis a riposo, in ascolto e mentre parla" width="900">

### Versione web: Mac, nel browser
La pagina completa: nucleo animato al centro, ora, meteo, batteria e servizi a sinistra, suggerimenti a destra,
la chat in basso. Le linee sottili sullo sfondo sono la rete dei tuoi appunti.

<img src="immagini/mac.jpg" alt="Jarvis nel browser del Mac" width="900">

### Versione web: tablet
<img src="immagini/tablet.jpg" alt="Jarvis su tablet" width="800">

### Versione web: smartphone
Il nucleo in alto e la chat in basso, da aggiungere alla schermata Home come un'app.

<img src="immagini/smartphone.jpg" alt="Jarvis su smartphone" width="300">

---

## Supporta il progetto 💙

Jarvis è nato e cresce sul mio canale: lo sviluppo sta andando avanti, con tante funzioni nuove oltre a questa
versione Base. Se il progetto ti è utile, **supportami iscrivendoti al canale YouTube** e vai a guardare i miei video:
ci trovi molti altri contenuti che possono darti spunti e ispirazione per modificare e far crescere il tuo Jarvis.

- ▶️ **YouTube**: [youtube.com/@andreabuzzatti](https://www.youtube.com/@andreabuzzatti)
- 📸 **Instagram**: [instagram.com/andreabuzzatti](https://www.instagram.com/andreabuzzatti)
- 🎵 **TikTok**: [tiktok.com/@andreabuzzatti](https://www.tiktok.com/@andreabuzzatti)

---

## Cosa serve

- Un computer **Mac o Linux** sempre acceso (anche un mini PC o un Raspberry Pi 5) con **Python 3.10–3.13**.
- Un **microfono** e un **altoparlante** se vuoi la voce (un vivavoce USB va benissimo).
- `ffmpeg` per i vocali di Telegram (`brew install ffmpeg` sul Mac, `sudo apt install ffmpeg` su Linux).
- Su Linux, per il microfono: `sudo apt install libportaudio2`.

## Avvio della web app

Con Python 3.10–3.13, puoi iniziare senza chiavi o modelli.

```bash
git clone https://github.com/leonardopietrini365-tech/jarvis-base.git
cd jarvis-base
./avvia.sh --web
```

Apri **http://127.0.0.1:8765** sullo stesso computer. Prova «Che ore sono?»,
«Appunta: chiamare il veterinario» e «Cosa ho scritto sul veterinario?».
Per spegnere Jarvis, premi `Ctrl+C` nel terminale.

### Configurare voce locale e servizi

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./scarica_modelli.sh          # voce Kokoro e ascolto Vosk, circa 400 MB, una volta sola
cp -n .env.example .env       # conserva un file .env già esistente
chmod 600 .env
./avvia.sh
```

Apri **http://localhost:8765**. Ecco Jarvis.

### Autorizzazioni facoltative

Imposta le chiavi nel file `.env` locale o tra i segreti dell’ambiente che esegue Jarvis. Verifica quote e costi del piano scelto.

| Chiave | Dove si prende | Serve per |
|---|---|---|
| `GROQ_API_KEY` | [console.groq.com/keys](https://console.groq.com/keys) | il cervello veloce, i vocali di Telegram |
| `GEMINI_API_KEY` | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) | conversazione e fallback. Gli appunti semantici e la voce remota si attivano separatamente |
| `TAVILY_API_KEY` | [app.tavily.com](https://app.tavily.com) | ricerca sul web quando la chiedi |

Basta una delle prime due; con entrambe Jarvis è più affidabile.

### Telegram (facoltativo)

1. In Telegram scrivi a **@BotFather** → `/newbot` → scegli un nome. Ti dà il **token**: mettilo in `TELEGRAM_BOT_TOKEN`.
2. Con il bot Jarvis fermo, esegui `python3 telegram_bot.py --trova-chat` e invia il codice mostrato alla chat privata del bot.
3. Salva l’ID restituito in `TELEGRAM_CHAT_ID`. Per consentire la trascrizione remota, imposta `JARVIS_TELEGRAM_VOCALI=1`.

Jarvis risponde **solo** a quella chat.

### Posta Gmail (facoltativa)

1. In Google Cloud abilita **Gmail API**, configura il consenso OAuth e crea un client **App desktop**.
2. Imposta `GMAIL_CLIENT_ID` e `GMAIL_CLIENT_SECRET`. Se l’app Google è in modalità Test, aggiungi il tuo account come utente di test.
3. Esegui `python3 gmail_lettura.py collega` sul computer che esegue Jarvis e approva la sola lettura nella pagina Google. Per revocarla, usa `python3 gmail_lettura.py scollega`.

Il consenso viene salvato con permessi privati in `~/.config/jarvis-base/gmail.json`. Un’app Google esterna in Test può richiedere un nuovo consenso dopo sette giorni. Per gli avvisi, imposta `JARVIS_POSTA_AVVISI=1` e abbina Telegram. Il primo controllo crea il registro iniziale e i successivi notificano solo il conteggio dei nuovi importanti. [Autorizzazioni Gmail](https://developers.google.com/workspace/gmail/api/auth/scopes) · [OAuth per app desktop](https://developers.google.com/identity/protocols/oauth2/native-app)

### L'HUD sul Mac (facoltativo)

```bash
.venv/bin/pip install -r requirements-hud.txt
./avvia_hud.sh                # con Jarvis già acceso (./avvia.sh)
```

Le finestre si trascinano e ricordano la posizione. Il tasto **FINESTRE** sotto il globo passa da *auto* (si
dissolvono quando lavori in un'altra app) a *sempre* a *nascoste*. Se Jarvis gira su un altro computer di casa, scrivi
il suo indirizzo HTTPS in `server_jarvis.txt` oppure imposta `JARVIS_SERVER` e la stessa `JARVIS_PASSWORD` sul client HUD.

### Dallo smartphone

Per usarlo dal telefono, configura un proxy HTTPS privato che inoltri a `127.0.0.1:8765` conservando il nome host pubblico. Nel server imposta `JARVIS_ORIGINE` con quell’origine HTTPS e `JARVIS_PASSWORD` con una password dedicata di almeno 16 caratteri. Nel browser accedi come `jarvis`. Tieni la porta applicativa nella rete privata.

Su un browser compatibile, premi **Attiva «Hey Jarvis»** e consenti il microfono una volta. Tieni la scheda aperta. Il riconoscimento web può usare il servizio del browser. Per l’ascolto offline continuativo, usa l’agente Vosk su Mac o Linux. [Riconoscimento Web Speech](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition)

---

## Come si parla con Jarvis

- **«Hey Jarvis»** → si mette in ascolto. Puoi continuare la conversazione durante le pause.
- **"Svegliati Jarvis, sono a casa"** → bentornato con il meteo.
- **«Riposo Jarvis»** → torna ad aspettare la frase di risveglio.
- **"Jarvis ragiona"** → ragionamento approfondito; **"rapido"** per tornare normale.
- **"Appunta: …"**, **"Cosa ho scritto su …?"**
- **"Ci sono email importanti?"**, **"Riassumimi la posta"**
- **«Mandamelo su Telegram»**, **«Mandami su Telegram: ricordati della riunione»**
- **"Cerca le notizie su …"** (con Tavily)

Prova l'ascolto senza risposte con `python ascolta_sveglia.py --prova`: stampa quello che sente.

## Avvio automatico (Linux)

Nella cartella `servizi/` ci sono i servizi systemd. Copiali e attivali per il tuo utente:

```bash
mkdir -p ~/.config/systemd/user
cp servizi/*.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now jarvis-server
sudo loginctl enable-linger $USER     # così partono anche senza fare login
```

I servizi si aspettano il progetto in `~/jarvis-base`: se è altrove, modifica le righe `WorkingDirectory` ed `ExecStart`.
Abilita separatamente `jarvis-telegram`, `jarvis-posta` e `jarvis-sveglia` dopo aver configurato ciascuna funzione.

## Come è fatto

| File | Cosa fa |
|---|---|
| `server.py` | il cuore: cervello, posta, Telegram, voce e la pagina web (porta 8765) |
| `ascolta_sveglia.py` | l'orecchio: ascolta il microfono offline e parla con l'altoparlante |
| `telegram_bot.py` | il bot Telegram (testo e vocali) |
| `controlla_posta.py` | il controllo periodico della posta con avviso su Telegram |
| `cervello.py` | gli appunti: ricerca per significato e rete disegnata nella pagina |
| `voce_locale.py` | la voce Kokoro (miscela di due voci, una italiana) |
| `web/index.html` | la pagina J.A.R.V.I.S. |
| `jarvis_hud.py`, `jarvis_nucleo.py`, `jarvis_finestre.py`, `jarvis_note.py` | l'HUD per Mac: pannello, globo, finestre a vetro, note |
| `impostazioni.py` | legge `.env` e le variabili d’ambiente |

## Privacy

- Le domande libere e un contesto limitato della conversazione vanno al fornitore IA configurato. Gli estratti di posta e i comandi per gli appunti restano fuori da quel contesto.
- `JARVIS_EMBEDDINGS_CLOUD=1` autorizza l’invio della domanda e fino a 32 appunti da indicizzare a Gemini quando fai una ricerca. `JARVIS_VOCE_REMOTA=1` permette di inviare il testo della sintesi a Gemini quando la voce locale è indisponibile.
- Chiavi e appunti sono esclusi da Git. L’audio generato dal server usa una cache limitata in memoria.

## Ringraziamenti

[Kokoro](https://github.com/thewh1teagle/kokoro-onnx) (voce) · [Vosk](https://alphacephei.com/vosk/) (ascolto) ·
[Groq](https://groq.com) e [Gemini](https://ai.google.dev) (cervello) · [Tavily](https://tavily.com) (ricerca) ·
[Open-Meteo](https://open-meteo.com) (meteo) · font [Orbitron](https://fonts.google.com/specimen/Orbitron) (OFL).

Jarvis è un progetto amatoriale non collegato a Marvel o Disney.

## Licenza

[MIT](LICENSE): usalo, modificalo e condividilo liberamente.
