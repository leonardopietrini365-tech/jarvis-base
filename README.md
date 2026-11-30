# Fase 1 (branch di sviluppo, non rilasciato)

Consultare [protocollo Fase 1](docs/FASE1.md) per avvio locale, modelli, autenticazione, test e rollback. Le istruzioni storiche sottostanti descrivono main e non sono tutte applicabili a questo branch.

# J.A.R.V.I.S. 1.0 Base

Un assistente personale **in italiano**, ispirato al maggiordomo digitale dei film: lo chiami con la voce
("Svegliati Jarvis"), gli scrivi da una pagina web con il nucleo animato, lo usi dallo smartphone o da Telegram,
e ti tiene d'occhio la posta. Funziona con **servizi gratuiti** e la voce gira **sul tuo computer**.

Questa è la versione **Base**: la prima interfaccia e le funzioni essenziali.

> 🇬🇧 *Italian-language personal assistant (voice wake word, web HUD, Telegram, Gmail digest) built on free services:
> Groq/Gemini for the brain, local Kokoro TTS and Vosk wake word. See "Installazione" below — commands are the same in
> any language.*

<p align="center"><img src="immagini/hud-mac.jpg" alt="L'HUD di J.A.R.V.I.S. sulla scrivania del Mac" width="900"></p>

> 💙 **Ti piace Jarvis?** Lo sviluppo va avanti sul mio canale: supportami iscrivendoti e guarda i video per idee e
> ispirazione per il tuo Jarvis → [YouTube](https://www.youtube.com/@andreabuzzatti) ·
> [Instagram](https://www.instagram.com/andreabuzzatti) · [TikTok](https://www.tiktok.com/@andreabuzzatti)

---

## Cosa sa fare

| | |
|---|---|
| 🎙️ **Voce** | Dì *"Svegliati Jarvis"* e parla. Ascolto della parola di risveglio offline (Vosk), voce naturale locale (Kokoro). Con *"Svegliati Jarvis, sono a casa"* ti dà il bentornato con il meteo. |
| 🖥️ **Pagina web** | Il pannello J.A.R.V.I.S. con il nucleo di neuroni animato, ora, meteo, stato dei servizi e la rete dei tuoi appunti. Si apre nel browser, anche come "app" sulla schermata Home dello smartphone. |
| 🧠 **Cervello gratuito** | Risposte veloci con Groq, Gemini di riserva. *"Jarvis ragiona"* attiva la modalità di ragionamento approfondito. Ricerca sul web facoltativa (Tavily). |
| 📝 **Appunti** | *"Appunta: …"* salva una nota; *"Cosa ho scritto su …?"* la ritrova per significato, non solo per parole. |
| ✉️ **Posta** | *"Ci sono email importanti?"* riassume la casella Gmail. Ogni mezz'ora Jarvis ti avvisa su Telegram solo delle email che contano (proposte, scadenze, persone che aspettano una risposta). Sola lettura: non tocca mai le tue email. |
| 📱 **Telegram** | Scrivi o manda un vocale a Jarvis da ovunque: ai vocali risponde con un vocale. *"Mandamelo su Telegram"* ti invia l'ultima risposta da copiare. |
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

## Installazione

```bash
git clone https://github.com/<tuo-utente>/jarvis-base.git
cd jarvis-base
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./scarica_modelli.sh          # voce Kokoro e ascolto Vosk, circa 400 MB, una volta sola
cp .env.example .env          # poi apri .env e compila le tue chiavi (vedi sotto)
./avvia.sh
```

Apri **http://localhost:8765**. Ecco Jarvis.

### Le chiavi (tutte gratuite)

Si scrivono nel file `.env`, che resta solo sul tuo computer.

| Chiave | Dove si prende | Serve per |
|---|---|---|
| `GROQ_API_KEY` | [console.groq.com/keys](https://console.groq.com/keys) | il cervello veloce, i vocali di Telegram |
| `GEMINI_API_KEY` | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) | cervello di riserva, appunti per significato, voce di riserva |
| `TAVILY_API_KEY` | [app.tavily.com](https://app.tavily.com) | ricerca sul web (facoltativa) |

Basta una delle prime due; con entrambe Jarvis è più affidabile.

### Telegram (facoltativo)

1. In Telegram scrivi a **@BotFather** → `/newbot` → scegli un nome. Ti dà il **token**: mettilo in `TELEGRAM_BOT_TOKEN`.
2. Scrivi un messaggio qualsiasi al tuo nuovo bot.
3. Apri nel browser `https://api.telegram.org/bot<IL-TUO-TOKEN>/getUpdates` e cerca `"chat":{"id":123456789`:
   quel numero va in `TELEGRAM_CHAT_ID`.

Jarvis risponde **solo** a quella chat.

### Posta Gmail (facoltativa)

1. Sul tuo account Google attiva la **verifica in due passaggi**.
2. Vai su [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords) e crea una
   **password per le app** (16 lettere).
3. Mettila in `GMAIL_PASSWORD_APP` e il tuo indirizzo in `GMAIL_INDIRIZZO`. In `EMAIL_ESCLUDI` puoi elencare i mittenti
   da ignorare (banche, negozi…).

### L'HUD sul Mac (facoltativo)

```bash
.venv/bin/pip install -r requirements-hud.txt
./avvia_hud.sh                # con Jarvis già acceso (./avvia.sh)
```

Le finestre si trascinano e ricordano la posizione. Il tasto **FINESTRE** sotto il globo passa da *auto* (si
dissolvono quando lavori in un'altra app) a *sempre* a *nascoste*. Se Jarvis gira su un altro computer di casa, scrivi
il suo indirizzo in un file `server_jarvis.txt` (per esempio `http://192.168.1.50:8765`).

### Dallo smartphone

Nel `.env` metti `JARVIS_HOST=0.0.0.0` e riavvia. Dallo smartphone, sulla stessa rete Wi‑Fi, apri
`http://<indirizzo-del-computer>:8765` e aggiungi la pagina alla schermata Home: diventa un'app.
La chat e la voce di Jarvis funzionano subito; per parlargli **dal microfono dello smartphone** il browser vuole una
connessione sicura (HTTPS), quindi da fuori casa usa Telegram.

> ⚠️ Non aprire mai Jarvis direttamente a internet (port forwarding): legge la tua posta e i tuoi appunti.
> Per usarlo da fuori casa c'è Telegram, oppure una rete privata come Tailscale.

---

## Come si parla con Jarvis

- **"Svegliati Jarvis"** / **"Jarvis, sei sveglio?"** → si mette in ascolto. Poi parla normalmente.
- **"Svegliati Jarvis, sono a casa"** → bentornato con il meteo.
- **"Grazie Jarvis"**, **"basta così"**, **"torna in standby"** → torna ad aspettare.
- **"Jarvis ragiona"** → ragionamento approfondito; **"rapido"** per tornare normale.
- **"Appunta: …"**, **"Cosa ho scritto su …?"**
- **"Ci sono email importanti?"**, **"Riassumimi la posta"**
- **"Mandamelo su Telegram"**, **"Scrivimi su Telegram una lista della spesa"**
- **"Cerca le notizie su …"** (con Tavily)

Prova l'ascolto senza risposte con `python ascolta_sveglia.py --prova`: stampa quello che sente.

## Avvio automatico (Linux)

Nella cartella `servizi/` ci sono i servizi systemd. Copiali e attivali per il tuo utente:

```bash
mkdir -p ~/.config/systemd/user
cp servizi/*.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now jarvis-server jarvis-telegram jarvis-posta jarvis-sveglia
sudo loginctl enable-linger $USER     # così partono anche senza fare login
```

I servizi si aspettano il progetto in `~/jarvis-base`: se è altrove, modifica le righe `WorkingDirectory` ed `ExecStart`.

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
| `impostazioni.py` | legge il file `.env` |

## Privacy

- La voce e l'ascolto della parola di risveglio girano sul tuo computer.
- Il testo delle domande va al servizio del cervello che configuri (Groq e/o Gemini) secondo le loro condizioni.
- Le email e gli appunti vengono mandati al cervello solo quando li chiedi, e mai a Groq insieme alla cronologia.
- Chiavi, appunti e copie della voce restano nella cartella del progetto e sono esclusi da Git (`.gitignore`).

## Ringraziamenti

[Kokoro](https://github.com/thewh1teagle/kokoro-onnx) (voce) · [Vosk](https://alphacephei.com/vosk/) (ascolto) ·
[Groq](https://groq.com) e [Gemini](https://ai.google.dev) (cervello) · [Tavily](https://tavily.com) (ricerca) ·
[Open-Meteo](https://open-meteo.com) (meteo) · font [Orbitron](https://fonts.google.com/specimen/Orbitron) (OFL).

Jarvis è un progetto amatoriale non collegato a Marvel o Disney.

## Licenza

[MIT](LICENSE): usalo, modificalo e condividilo liberamente.
