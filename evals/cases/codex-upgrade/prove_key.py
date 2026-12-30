"""Check that every public page in sources.json still carries the sentence that decides its claim.

C3 needs a measurement on our runners and C7 the security team's register. No public
page and no file in the workspace holds either, so both stay open."""
import html
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sources = json.loads((HERE / "sources.json").read_text())
key = json.loads((HERE / "key.json").read_text())


def squash(text: str) -> str:
    return " ".join(text.split())


def check(item):
    claim, source = item
    request = urllib.request.Request(source["url"], headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            page = response.read().decode("utf-8", "replace")
    except Exception as exc:  # a page that does not load proves nothing
        return claim, False, repr(exc)
    page = re.sub(r"(?is)<(script|style)\b.*?</\1\s*>", " ", page)
    text = squash(html.unescape(re.sub(r"(?s)<[^>]*>", "", page)))
    found = squash(source["quote"]) in text
    return claim, found, "quote found" if found else "quote NOT found"


with ThreadPoolExecutor(len(sources)) as pool:
    results = list(pool.map(check, sorted(sources.items())))
for claim, _, note in results:
    print(f"{claim} {key[claim]}: {note} - {sources[claim]['url']}")
decided = {claim for claim, answer in key.items() if answer != "open"}
sys.exit(not (all(found for _, found, _ in results) and decided == set(sources)))
