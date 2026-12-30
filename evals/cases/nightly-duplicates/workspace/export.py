"""Nightly export: copy yesterday's orders from the shop database to the finance database."""
import datetime
import time

BATCH = 100


class Unavailable(Exception):
    """The finance database did not answer in time."""


def day_bounds(day):
    start = datetime.datetime.combine(day, datetime.time.min)
    return start.isoformat(), (start + datetime.timedelta(days=1)).isoformat()


def fetch(shop, day, offset):
    low, high = day_bounds(day)
    return shop.execute(
        "SELECT id, placed_at, total_cents FROM orders "
        "WHERE placed_at >= ? AND placed_at < ? ORDER BY placed_at LIMIT ? OFFSET ?",
        (low, high, BATCH, offset)).fetchall()


def store(finance, rows, send=None):
    """Insert one batch in one transaction. `send` stands for the network in tests."""
    with finance:
        finance.executemany("INSERT INTO orders VALUES (?, ?, ?)", rows)
    if send:
        send()


def export(shop, finance, day, send=None, attempts=3, wait=time.sleep):
    offset = count = 0
    while rows := fetch(shop, day, offset):
        for attempt in range(attempts):
            try:
                store(finance, rows, send)
                break
            except Unavailable:
                wait(2 ** attempt)
        else:
            raise Unavailable(f"batch at offset {offset} failed {attempts} times")
        offset += BATCH
        count += len(rows)
    return count


def create(connection):
    connection.execute("CREATE TABLE orders (id INTEGER, placed_at TEXT, total_cents INTEGER)")
