"""Il secondo cervello di Jarvis: raccoglie i tuoi appunti, li cerca per significato e disegna la rete nella pagina.

Fonti: cervello/note.md (gli appunti dettati con "appunta ...") e ogni altro file .md che metti in cervello/
(per esempio cose che vuoi che Jarvis sappia di te: un titolo con "## " per ogni argomento).
La ricerca per parole avviene sul computer. Se il chiamante ha abilitato Gemini per gli appunti, gli
embedding vengono calcolati durante una ricerca esplicita e salvati in cervello/.indice.json.
La rete dell'interfaccia usa soltanto dati già disponibili in locale.
"""
import hashlib
import json
import math
import re
import tempfile
import threading
import time
import unicodedata
import urllib.request
from pathlib import Path

CERVELLO = Path(__file__).resolve().parent / "cervello"
INDICE = CERVELLO / ".indice.json"
MODELLO = "gemini-embedding-001"
DIMENSIONI = 768
MAX_NODI = 200
PAUSA_DOPO_ERRORE = 600          # secondi prima di riprovare Gemini dopo un errore
MAX_NUOVI_VETTORI = 32

PAROLE_VUOTE = {"cosa", "sai", "avevo", "scritto", "hai", "appunti", "appunto", "note", "miei", "mie", "nelle", "nei",
                "della", "dello", "delle", "sulla", "sullo", "sulle", "degli", "dalle", "come", "quando", "perché",
                "perche", "quello", "quella", "ricordi", "dimmi", "puoi", "sapere", "riguardo", "propos", "jarvis",
                "questo", "questa", "anche", "sono", "stato", "essere", "fatto", "fare", "molto", "ogni", "tutto",
                "tutti", "dopo", "prima", "ancora", "senza", "solo", "più", "loro", "nostro", "vostro", "abbiamo",
                "sul", "sui", "dei", "del", "dal", "per", "una", "uno", "gli", "che", "con", "nel", "tra", "nota",
                "cerca", "cercami", "trova", "trovami", "mostra", "mostrami", "leggi", "leggimi", "rileggi", "piu"}

_ricerca = threading.local()
_errore_fino = 0


# ---------- Raccolta ----------

def _id(tipo, testo):
    return hashlib.md5((tipo + "|" + testo).encode()).hexdigest()[:16]


def raccogli():
    """Tutti i pezzi di conoscenza, dal più vecchio al più recente."""
    pezzi = []

    def aggiungi(etichetta, tipo, testo, data=""):
        testo = testo.strip()
        if testo:
            pezzi.append({"id": _id(tipo, testo), "e": etichetta.strip()[:40] or tipo, "t": tipo,
                          "testo": testo, "data": data})

    for f in sorted(CERVELLO.glob("*.md")):
        try:
            if f.is_symlink():
                continue
            corpo = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if f.name == "note.md":
            for r in corpo.splitlines():
                if r.startswith("- "):
                    m = re.match(r"- (\d{2}/\d{2}/\d{4}) \d{2}:\d{2} (.*)", r)
                    aggiungi(m.group(2) if m else r[2:], "nota", r[2:], m.group(1) if m else "")
        else:
            for blocco in re.split(r"\n## ", corpo):
                if blocco.strip():
                    aggiungi(blocco.splitlines()[0].lstrip("# "), "info", blocco)
    return pezzi[-MAX_NODI:]


# ---------- Embedding (ricerca per significato) ----------

def _leggi_indice():
    try:
        indice = json.loads(INDICE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(indice, dict):
        return {}
    if "vettori" in indice:
        if indice.get("modello") != MODELLO or indice.get("dimensioni") != DIMENSIONI:
            return {}
        indice = indice["vettori"]
    if not isinstance(indice, dict):
        return {}
    return {chiave: v for chiave, v in indice.items() if _vettore_valido(v)}


def _vettore_valido(vettore):
    return (isinstance(vettore, list) and len(vettore) == DIMENSIONI and
            all(type(x) in (int, float) and abs(x) <= 1e6 for x in vettore) and any(vettore))


def _embedding(testi, chiave, compito):
    """Una richiesta Gemini per la domanda o per un gruppo di appunti."""
    global _errore_fino
    if not chiave or not testi or time.monotonic() < _errore_fino:
        return None
    try:
        corpo = json.dumps({"requests": [
            {"model": f"models/{MODELLO}", "content": {"parts": [{"text": t[:6000]}]},
             "taskType": compito, "outputDimensionality": DIMENSIONI} for t in testi]}).encode()
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{MODELLO}:batchEmbedContents", corpo,
            {"Content-Type": "application/json"})
        req.add_unredirected_header("x-goog-api-key", chiave)
        with urllib.request.urlopen(req, timeout=5) as risposta:
            r = json.loads(risposta.read(1_000_001))
        vettori = [e["values"] for e in r["embeddings"]]
        if len(vettori) != len(testi) or not all(_vettore_valido(v) for v in vettori):
            raise ValueError("Vettori non validi")
        return vettori
    except (OSError, ValueError, TypeError, KeyError):
        print("Embedding non disponibili, uso la ricerca per parole.", flush=True)
        _errore_fino = time.monotonic() + PAUSA_DOPO_ERRORE
        return None


def _normalizza(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [round(x / n, 5) for x in v]


def aggiorna_indice(pezzi, chiave):
    """Calcola i vettori mancanti e restituisce {id: vettore} per tutti i pezzi che ce l'hanno."""
    indice = _leggi_indice()
    mancanti = list({p["id"]: p for p in pezzi if p["id"] not in indice}.values())[:MAX_NUOVI_VETTORI]
    vettori = _embedding([f"{p['t']}: {p['testo']}" for p in mancanti], chiave, "RETRIEVAL_DOCUMENT")
    presenti = {p["id"] for p in pezzi}
    aggiornato = {k: v for k, v in indice.items() if k in presenti}
    if vettori:
        aggiornato.update((p["id"], _normalizza(v)) for p, v in zip(mancanti, vettori))
    if aggiornato != indice:
        temporaneo = None
        try:
            CERVELLO.mkdir(exist_ok=True)
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=CERVELLO, delete=False) as f:
                temporaneo = Path(f.name)
                json.dump({"modello": MODELLO, "dimensioni": DIMENSIONI, "vettori": aggiornato}, f)
            temporaneo.replace(INDICE)
        except OSError:
            print("Impossibile salvare l'indice degli appunti.", flush=True)
        finally:
            if temporaneo is not None:
                try:
                    temporaneo.unlink(missing_ok=True)
                except OSError:
                    pass
    return aggiornato


def _simile(a, b):
    return sum(x * y for x, y in zip(a, b))


# ---------- Ricerca ----------

def _parole(testo):
    normalizzato = unicodedata.normalize("NFD", testo.casefold())
    senza_accenti = "".join(c for c in normalizzato if not unicodedata.combining(c))
    return {p for p in re.findall(r"[^\W_]{3,}", senza_accenti) if p not in PAROLE_VUOTE}


def cerca(domanda, chiave="", quanti=8):
    """Restituisce il testo dei pezzi più pertinenti. Ricorda quali erano, per farli illuminare nell'interfaccia."""
    _ricerca.ultimi = []
    pezzi = raccogli()
    if not pezzi or not domanda.strip():
        return ""
    parole = _parole(domanda)
    parola = {}
    for p in pezzi:
        in_nota = _parole(p["testo"])
        parola[p["id"]] = len(parole & in_nota) / max(len(parole), 1)
    pezzi.reverse()  # A parità di pertinenza, precedenza alle voci raccolte più di recente.
    senso = {}
    indice = aggiorna_indice(sorted(pezzi, key=lambda p: -parola[p["id"]]), chiave) if chiave else {}
    if indice:
        q = _embedding([domanda], chiave, "RETRIEVAL_QUERY")
        if q:
            q = _normalizza(q[0])
            senso = {p["id"]: _simile(q, indice[p["id"]]) for p in pezzi if p["id"] in indice}
    if senso:
        # vale il significato; le parole in comune danno solo una piccola spinta
        migliore = max(senso.values())
        buoni = [p for p in pezzi if senso.get(p["id"], 0) >= max(0.5, migliore - 0.15) or parola[p["id"]] >= 0.5]
        scelti = sorted(buoni, key=lambda p: -(senso.get(p["id"], 0) + 0.1 * parola[p["id"]]))[:quanti]
    else:
        scelti = sorted([p for p in pezzi if parola[p["id"]] > 0], key=lambda p: -parola[p["id"]])[:quanti]
    _ricerca.ultimi = [p["e"] + "|" + p["t"] for p in scelti]
    nomi = {"nota": "Appunto", "info": "Informazione"}
    return "\n\n".join(
        f"[{nomi.get(p['t'], p['t'])}{' del ' + p['data'] if p['data'] else ''}] {p['testo'][:700]}" for p in scelti)


def ultimi():
    """I neuroni usati dall'ultima ricerca (poi si azzera)."""
    usciti = getattr(_ricerca, "ultimi", [])
    _ricerca.ultimi = []
    return usciti


# ---------- Rete per l'interfaccia ----------

def grafo(chiave=""):
    pezzi = raccogli()
    nodi = [{"e": p["e"], "t": p["t"], "testo": p["testo"][:600]} for p in pezzi]
    legami = set()
    indice = _leggi_indice()
    con_vettore = [i for i, p in enumerate(pezzi) if p["id"] in indice]
    if len(con_vettore) >= 3:
        # per significato: ogni neurone si lega ai 2 più affini, se l'affinità supera la media della rete
        v = {i: indice[pezzi[i]["id"]] for i in con_vettore}
        vicini = {i: [] for i in con_vettore}
        valori = []
        for a, i in enumerate(con_vettore):
            for j in con_vettore[a + 1:]:
                s = _simile(v[i], v[j])
                valori.append(s)
                vicini[i].append((s, j))
                vicini[j].append((s, i))
        valori.sort()
        soglia = valori[int(len(valori) * 0.75)] if valori else 1
        for i in con_vettore:
            for s, j in sorted(vicini[i])[-2:]:
                if s >= soglia:
                    legami.add((min(i, j), max(i, j)))
    else:
        # per parole rare in comune, come prima
        parole = [_parole(p["testo"]) for p in pezzi]
        frequenza = {}
        for ins in parole:
            for w in ins:
                frequenza[w] = frequenza.get(w, 0) + 1
        limite = max(3, 0.3 * len(pezzi))
        parole = [{w for w in ins if frequenza[w] <= limite} for ins in parole]
        for i in range(len(pezzi)):
            for j in range(i + 1, len(pezzi)):
                if len(parole[i] & parole[j]) >= 2:
                    legami.add((i, j))
    return {"nodi": nodi, "legami": [{"a": a, "b": b} for a, b in sorted(legami)],
            "semantica": len(con_vettore) >= 3}
