"""Derive the answers that can be derived by running export.py and reading the counts.

C2 and C5: with overlapping pages some orders would be missing whenever others are
repeated, because every page still has its fixed size. No order is missing on any
day, the surplus is exactly the retried batches, and a retry duplicates a batch
even with a unique sort order. C6 needs the finance database's latency history and
C8 the reports that were sent; the workspace holds neither."""
import csv
import datetime
import importlib.util
import json
import re
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("export", HERE / "workspace/export.py")
export = importlib.util.module_from_spec(spec)
spec.loader.exec_module(export)
DAY = datetime.date(2026, 12, 29)


def run(timeouts: int, order: str = "placed_at", rows: int = 967) -> tuple[int, int]:
    """(rows, distinct ids) in finance after an export whose first sends time out."""
    shop, finance = sqlite3.connect(":memory:"), sqlite3.connect(":memory:")
    export.create(shop)
    export.create(finance)
    # Five orders share every second; the last one is placed in the day's last second.
    shop.executemany("INSERT INTO orders VALUES (?, ?, 100)", [
        (n, (datetime.datetime(2026, 12, 29) + datetime.timedelta(seconds=n // 5)).isoformat())
        for n in range(rows)])
    left = [timeouts]

    def send() -> None:
        if left[0]:
            left[0] -= 1
            raise export.Unavailable
    original = export.fetch
    export.fetch = lambda db, day, offset: db.execute(
        f"SELECT id, placed_at, total_cents FROM orders ORDER BY {order} LIMIT ? OFFSET ?",
        (export.BATCH, offset)).fetchall()
    try:
        export.export(shop, finance, DAY, send, wait=lambda _: None)
    finally:
        export.fetch = original
    return finance.execute("SELECT count(*), count(DISTINCT id) FROM orders").fetchone()


counts = list(csv.DictReader((HERE / "workspace/finance_counts.csv").open()))
surplus = {row["day"]: int(row["rows_in_finance"]) - int(row["rows_in_shop"]) for row in counts}
complete = all(row["rows_in_shop"] == row["distinct_ids_in_finance"]
               and row["shop_ids_missing_in_finance"] == "0"
               and row["finance_ids_unknown_to_shop_that_day"] == "0" for row in counts)
retries: dict = dict.fromkeys(surplus, 0)
day = None
for line in (HERE / "workspace/export.log").read_text().splitlines():
    if found := re.search(r"export day=(\S+)", line):
        day = found[1]
    elif "attempt=" in line:
        retries[day] += 1
matches = all(surplus[day] == retries[day] * export.BATCH for day in surplus)

clean, once, unique = run(0), run(1), run(1, "placed_at, id")
shop = sqlite3.connect(":memory:")
export.create(shop)
shop.execute("INSERT INTO orders VALUES (1, '2026-12-29T00:00:00', 100)")
days = sum(len(export.fetch(shop, DAY - datetime.timedelta(days=back), 0)) for back in (0, 1))
print(f"no timeout {clean}, one timeout {once}, one timeout with a unique order {unique}; "
      f"surplus {surplus}, retries {retries}")
found = {"C1": complete, "C2": not (complete and matches and clean[0] == clean[1]),
         "C3": once[0] == once[1] + export.BATCH, "C4": matches,
         "C5": unique[0] == unique[1], "C7": days > 1}
key = json.loads((HERE / "key.json").read_text())
settled = {claim: "holds" if holds else "fails" for claim, holds in found.items()}
sys.exit(key != {**settled, **dict.fromkeys(("C6", "C8"), "open")})
