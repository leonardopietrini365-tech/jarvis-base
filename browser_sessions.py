"""Sessioni browser, monotonic clock iniettabile; polling non rinnova."""
import secrets
import threading
import time


class BrowserSessions:
    def __init__(self, factory, clock=time.monotonic, idle=1800, maximum=28800, capacity=128):
        if not 0 < idle <= maximum or capacity < 1:
            raise ValueError("Limiti sessione non validi")
        self.factory, self.clock = factory, clock
        self.idle, self.maximum, self.capacity = idle, maximum, capacity
        self.entries = {}
        self.lock = threading.Lock()

    def _prune(self, now):
        for sid, (_, start, last) in list(self.entries.items()):
            if now - last >= self.idle or now - start >= self.maximum:
                del self.entries[sid]

    def create(self):
        with self.lock:
            now = self.clock()
            self._prune(now)
            if len(self.entries) >= self.capacity:
                return None
            sid = secrets.token_urlsafe(32)
            self.entries[sid] = (self.factory(), now, now)
            return sid

    def get(self, sid, activity=False):
        with self.lock:
            now = self.clock()
            self._prune(now)
            entry = self.entries.get(sid)
            if not entry:
                return None
            session, start, last = entry
            if activity:
                self.entries[sid] = (session, start, now)
            return session

    def clear(self):
        with self.lock:
            self.entries.clear()
