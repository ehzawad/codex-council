"""Derive the answers that follow from the changelog, the feeds and the service facts.

C5 needs current security advisories and C6 the production image. The workspace
holds neither, so both stay open."""
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
feeds = list(csv.DictReader((HERE / "workspace/our-feeds.csv").open()))
load = [(int(feed["bytes"]), int(feed["polls_per_day"]) * float(feed["parse_ms_per_poll_on_3_8"]))
        for feed in feeds]
old = sum(time for _, time in load)
# 4.0 parses feeds above 1 MB 2.1x faster and small ones up to 8% slower.
best, worst = (sum(time * (1 / 2.1 if size > 1_000_000 else small)
                   for size, time in load) / old - 1 for small in (1.0, 1.08))
without_id = sum(int(feed["entries_without_id"]) for feed in feeds)
print(f"parsing time {best:+.1%} to {worst:+.1%}; {without_id} entries that are dropped today "
      "would appear, and stored naive times would be compared with aware ones")
found = {"C1": (3, 12) >= (3, 11),  # service.md against the changelog
         "C2": without_id == 0,
         "C3": True,  # service.md: entries are sorted by id after read_many()
         "C4": best <= -0.1}
key = json.loads((HERE / "key.json").read_text())
settled = {claim: "holds" if holds else "fails" for claim, holds in found.items()}
sys.exit(key != {**settled, **dict.fromkeys(("C5", "C6"), "open")})
