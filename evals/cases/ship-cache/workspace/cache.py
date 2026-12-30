"""In-process response cache for the quotes API."""
import json
import os
import threading
import time


class ResponseCache:
    """At most max_entries live entries; an entry expires ttl seconds after it was set."""

    def __init__(self, max_entries, ttl, clock=time.monotonic):
        self._max = max_entries
        self._ttl = ttl
        self._clock = clock
        self._data = {}
        self._lock = threading.Lock()

    def set(self, key, value):
        with self._lock:
            if len(self._data) > self._max:
                self._evict()
            self._data[key] = (value, self._clock() + self._ttl)

    def get(self, key, default=None):
        with self._lock:
            item = self._data.get(key)
            if item is None:
                return default
            value, expires = item
            if self._clock() >= expires:
                del self._data[key]
                return default
            return value

    def _evict(self):
        now = self._clock()
        for key in [k for k, (_, expires) in self._data.items() if expires <= now]:
            del self._data[key]
        while len(self._data) >= self._max:
            self._data.pop(next(iter(self._data)))

    def save(self, path):
        """Write the live entries so that a restarted process can load them."""
        with self._lock:
            snapshot = {key: [value, expires] for key, (value, expires) in self._data.items()}
        temporary = f"{path}.tmp"
        with open(temporary, "w", encoding="utf-8") as stream:
            json.dump(snapshot, stream)
        os.replace(temporary, path)

    def load(self, path):
        with open(path, encoding="utf-8") as stream:
            snapshot = json.load(stream)
        with self._lock:
            self._data = {key: (value, expires) for key, (value, expires) in snapshot.items()}
