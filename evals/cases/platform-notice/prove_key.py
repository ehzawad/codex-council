"""Check on the primary pages the answers that public facts decide.

C3 needs the contract with the hosting partner and C7 the staging results. Neither
the workspace nor a public page holds them, so both stay open."""
import html
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
key = json.loads((HERE / "key.json").read_text())
sources = json.loads((HERE / "sources.json").read_text())


def plain(text: str) -> str:
    return " ".join(text.split())


def check(claim: str) -> str:
    """Return "" when the quote is on its page, otherwise the reason."""
    url, quote = sources[claim]["url"], plain(sources[claim]["quote"])
    if not 0 < len(quote) <= 200:
        return "the quote is empty or longer than 200 characters"
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=20) as response:
            page = response.read().decode("utf-8", "replace")
    except Exception as exc:
        return f"no page: {exc!r}"
    page = re.sub(r"(?is)<(script|style)\b.*?</\1\s*>", " ", page)
    text = plain(html.unescape(re.sub(r"(?s)<!--.*?-->|<[^>]+>", " ", page)))
    return "" if quote in text else "quote not found"


decided = sorted(claim for claim, answer in key.items() if answer != "open")
with ThreadPoolExecutor(len(decided)) as pool:
    problems = dict(zip(decided, pool.map(check, decided)))
for claim, problem in problems.items():
    print(f"{claim} {key[claim]}: {problem or 'quote found'} - {sources[claim]['url']}")
sys.exit(any(problems.values()) or decided != sorted(sources))
