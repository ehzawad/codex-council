# feedline 4.0.0 (2026-10-02)

Breaking
- `parse(strict=...)` is replaced by `parse(errors="raise" | "skip")`. Passing `strict` raises TypeError.
- `entry.published` is now timezone-aware UTC. In 3.x it was naive local time of the feed.
- Python 3.11 or later is required.

Changed
- `Pool` keeps its interface. `map` now yields feeds in completion order; use `map(..., ordered=True)`
  for input order.
- Entries without an id get a stable hash of link and title. In 3.x `entry.id` was None for them.

Performance
- Parsing is 2.1x faster on our benchmark set (single thread, feeds above 1 MB). Small feeds
  (below 20 KB) are up to 8% slower because of a fixed set-up cost.
