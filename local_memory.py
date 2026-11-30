"""Adattatore Markdown; nessun embedding remoto."""
import os
import threading
import time
import cervello

LOCK = threading.RLock()


class MarkdownMemory:
    def save(self, text):
        with LOCK:
            cervello.CERVELLO.mkdir(exist_ok=True)
            with (cervello.CERVELLO / "note.md").open("a", encoding="utf-8") as file:
                file.write(f"- {time.strftime('%d/%m/%Y %H:%M')} {text.replace(chr(10), ' ').replace(chr(13), ' ')}\n")
                file.flush()
                os.fsync(file.fileno())

    def search(self, text):
        with LOCK:
            result = cervello.cerca(text, "")
            return result, cervello.ultimi()

    def graph(self):
        with LOCK:
            return cervello.grafo("")
