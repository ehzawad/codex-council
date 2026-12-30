"""Check that the sentence deciding each public claim is on its page.

C2 needs the role list of the production cluster and C7 the log of the restore drill.
Neither the workspace nor a public page holds them, so both stay open."""
import html
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent


def squash(text: str) -> str:
    """Single spaces, and none before the punctuation that follows an inline tag."""
    return re.sub(r"\s+([.,;:)])", r"\1", re.sub(r"\s+", " ", text)).strip()


def page_text(url: str) -> str:
    """The page as plain text, or an empty string with the reason on stderr."""
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            raw = response.read().decode("utf-8", "replace")
    except (OSError, ValueError) as exc:
        print(f"{url}: {exc}", file=sys.stderr)
        return ""
    raw = re.sub(r"(?is)<(script|style)\b.*?</\1\s*>", " ", raw)
    return squash(html.unescape(re.sub(r"<[^>]+>", " ", raw)))


key = json.loads((HERE / "key.json").read_text(encoding="utf-8"))
sources = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
urls = sorted({source["url"] for source in sources.values()})
with ThreadPoolExecutor(max_workers=len(urls)) as pool:
    pages = dict(zip(urls, pool.map(page_text, urls)))

good = set(sources) == {claim for claim, answer in key.items() if answer != "open"}
if not good:
    print("sources.json does not cover exactly the claims that hold or fail")
for claim, source in sorted(sources.items()):
    quote = squash(source["quote"])
    found = 0 < len(quote) <= 200 and quote in pages[source["url"]]
    good = good and found
    print(f"{claim} {key.get(claim)}: quote {'found' if found else 'NOT FOUND'} at {source['url']}")
sys.exit(not good)
