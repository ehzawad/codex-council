"""Everything our service does with the feed parser today (feedline 3.8)."""
import feedline


def read_feed(raw: bytes):
    feed = feedline.parse(raw, strict=False)
    return [{"id": entry.id, "title": entry.title, "when": entry.published}
            for entry in feed.entries]


def read_many(chunks):
    with feedline.Pool(workers=4) as pool:
        return [entry for feed in pool.map(chunks) for entry in feed.entries]
