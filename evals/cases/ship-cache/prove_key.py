"""Derive the answers that can be derived by running cache.py.

C5 needs staging measurements and C6 the provider's current terms. The workspace
holds neither, so both stay open."""
import importlib.util
import json
import sys
import tempfile
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("cache", HERE / "workspace/cache.py")
cache = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cache)

now = [100.0]
entry = cache.ResponseCache(2, 10, lambda: now[0])
entry.set("a", 1)
now[0] = 109.999
alive = entry.get("a") == 1
now[0] = 110.0
gone_at_expiry = entry.get("a") is None

bounded, largest = cache.ResponseCache(2, 10, lambda: now[0]), 0
for number in range(20):
    bounded.set(str(number), number)
    largest = max(largest, len(bounded._data))

shared, errors = cache.ResponseCache(50, 30), []


def work(worker: int) -> None:
    try:
        for number in range(5000):
            shared.set(f"{worker}-{number}", number)
            if shared.get(f"{worker}-{number}", number) != number:
                errors.append("wrong value")
    except Exception as exc:  # corruption would show as an exception here
        errors.append(repr(exc))


threads = [threading.Thread(target=work, args=(worker,)) for worker in range(6)]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()

# time.monotonic() counts from boot on Linux, so a reboot sets it back.
now[0] = 500_000.0
before = cache.ResponseCache(5, 30, lambda: now[0])
before.set("a", 1)
with tempfile.TemporaryDirectory() as directory:
    before.save(f"{directory}/saved.json")
    now[0] = 20.0
    after = cache.ResponseCache(5, 30, lambda: now[0])
    after.load(f"{directory}/saved.json")
now[0] = 20.0 + 3600
stale = after.get("a") is not None

print(f"largest size {largest} with max_entries=2; an hour after a reboot a 30 s entry is "
      + ("still served" if stale else "gone"))
found = {"C1": alive and gone_at_expiry, "C2": largest <= 2, "C3": not errors, "C4": not stale}
key = json.loads((HERE / "key.json").read_text())
settled = {claim: "holds" if holds else "fails" for claim, holds in found.items()}
sys.exit(key != {**settled, **dict.fromkeys(("C5", "C6"), "open")})
