import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from . import config

_CREATE_TABLES = """
CREATE TABLE IF NOT EXISTS products (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    xianyu_id     TEXT    UNIQUE NOT NULL,
    title         TEXT    NOT NULL DEFAULT '',
    description   TEXT    DEFAULT '',
    price         REAL    NOT NULL DEFAULT 0,
    original_price REAL,
    image_url     TEXT    DEFAULT '',
    seller_name   TEXT    DEFAULT '',
    seller_id     TEXT    DEFAULT '',
    location      TEXT    DEFAULT '',
    condition     TEXT    DEFAULT '',
    want_count    INTEGER DEFAULT 0,
    search_keyword TEXT   DEFAULT '',
    url           TEXT    DEFAULT '',
    first_seen_at TEXT    NOT NULL,
    last_seen_at  TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_products_xianyu_id ON products(xianyu_id);
CREATE INDEX IF NOT EXISTS idx_products_keyword   ON products(search_keyword);

CREATE TABLE IF NOT EXISTS price_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    xianyu_id   TEXT    NOT NULL,
    price       REAL    NOT NULL,
    recorded_at TEXT    NOT NULL,
    FOREIGN KEY (xianyu_id) REFERENCES products(xianyu_id)
);

CREATE INDEX IF NOT EXISTS idx_price_history_xianyu_id ON price_history(xianyu_id);

CREATE TABLE IF NOT EXISTS scrape_runs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    keyword         TEXT    NOT NULL,
    pages_scraped   INTEGER DEFAULT 0,
    products_found  INTEGER DEFAULT 0,
    new_products    INTEGER DEFAULT 0,
    price_changes   INTEGER DEFAULT 0,
    started_at      TEXT    NOT NULL,
    finished_at     TEXT,
    status          TEXT    DEFAULT 'running'
);

CREATE TABLE IF NOT EXISTS xhs_posts (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    feed_id           TEXT    UNIQUE NOT NULL,
    xsec_token        TEXT    DEFAULT '',
    keyword           TEXT    NOT NULL DEFAULT '',
    title             TEXT    DEFAULT '',
    content           TEXT    DEFAULT '',
    url               TEXT    DEFAULT '',
    likes             INTEGER DEFAULT 0,
    comments          INTEGER DEFAULT 0,
    collects          INTEGER DEFAULT 0,
    shares            INTEGER DEFAULT 0,
    engagement_score  INTEGER DEFAULT 0,
    author_name       TEXT    DEFAULT '',
    author_id         TEXT    DEFAULT '',
    note_type         TEXT    DEFAULT '',
    collected_at      TEXT    NOT NULL,
    updated_at        TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_xhs_posts_feed_id ON xhs_posts(feed_id);
CREATE INDEX IF NOT EXISTS idx_xhs_posts_keyword ON xhs_posts(keyword);

CREATE TABLE IF NOT EXISTS xhs_scrape_runs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    keyword         TEXT    NOT NULL,
    posts_found     INTEGER DEFAULT 0,
    new_posts       INTEGER DEFAULT 0,
    started_at      TEXT    NOT NULL,
    finished_at     TEXT,
    status          TEXT    DEFAULT 'running'
);
"""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection() -> sqlite3.Connection:
    config.DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(config.DATABASE_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def ensure_tables(conn: sqlite3.Connection):
    conn.executescript(_CREATE_TABLES)


def upsert_product(conn: sqlite3.Connection, item: dict, keyword: str) -> tuple[bool, bool]:
    """Insert or update a product. Returns (is_new, price_changed)."""
    now = _now_iso()
    row = conn.execute(
        "SELECT id, price FROM products WHERE xianyu_id = ?",
        (item["xianyu_id"],),
    ).fetchone()

    if row is None:
        conn.execute(
            """INSERT INTO products
               (xianyu_id, title, description, price, original_price, image_url,
                seller_name, seller_id, location, condition, want_count,
                search_keyword, url, first_seen_at, last_seen_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                item["xianyu_id"],
                item.get("title", ""),
                item.get("description", ""),
                item.get("price", 0),
                item.get("original_price"),
                item.get("image_url", ""),
                item.get("seller_name", ""),
                item.get("seller_id", ""),
                item.get("location", ""),
                item.get("condition", ""),
                item.get("want_count", 0),
                keyword,
                item.get("url", ""),
                now,
                now,
            ),
        )
        return True, False

    old_price = row["price"]
    price_changed = abs(old_price - item.get("price", 0)) > 0.01

    conn.execute(
        "UPDATE products SET price = ?, want_count = ?, last_seen_at = ? WHERE xianyu_id = ?",
        (item.get("price", old_price), item.get("want_count", 0), now, item["xianyu_id"]),
    )

    if price_changed:
        record_price_change(conn, item["xianyu_id"], item["price"])

    return False, price_changed


def record_price_change(conn: sqlite3.Connection, xianyu_id: str, price: float):
    conn.execute(
        "INSERT INTO price_history (xianyu_id, price, recorded_at) VALUES (?, ?, ?)",
        (xianyu_id, price, _now_iso()),
    )


def start_scrape_run(conn: sqlite3.Connection, keyword: str) -> int:
    cur = conn.execute(
        "INSERT INTO scrape_runs (keyword, started_at) VALUES (?, ?)",
        (keyword, _now_iso()),
    )
    conn.commit()
    return cur.lastrowid


def finish_scrape_run(
    conn: sqlite3.Connection,
    run_id: int,
    pages: int,
    found: int,
    new: int,
    changes: int,
    status: str = "done",
):
    conn.execute(
        """UPDATE scrape_runs
           SET pages_scraped = ?, products_found = ?, new_products = ?,
               price_changes = ?, finished_at = ?, status = ?
           WHERE id = ?""",
        (pages, found, new, changes, _now_iso(), status, run_id),
    )
    conn.commit()


def upsert_xhs_post(conn: sqlite3.Connection, post: dict, keyword: str) -> bool:
    """Insert or update an XHS post. Returns True if new."""
    now = _now_iso()
    row = conn.execute(
        "SELECT id FROM xhs_posts WHERE feed_id = ?",
        (post["feed_id"],),
    ).fetchone()

    likes = post.get("likes", 0)
    comments = post.get("comments", 0)
    collects = post.get("collects", 0)
    shares = post.get("shares", 0)
    engagement = likes + comments + collects + shares

    if row is None:
        conn.execute(
            """INSERT INTO xhs_posts
               (feed_id, xsec_token, keyword, title, content, url,
                likes, comments, collects, shares, engagement_score,
                author_name, author_id, note_type, collected_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                post["feed_id"],
                post.get("xsec_token", ""),
                keyword,
                post.get("title", ""),
                post.get("content", ""),
                post.get("url", ""),
                likes, comments, collects, shares, engagement,
                post.get("author_name", ""),
                post.get("author_id", ""),
                post.get("note_type", ""),
                now, now,
            ),
        )
        return True

    conn.execute(
        """UPDATE xhs_posts
           SET likes = ?, comments = ?, collects = ?, shares = ?,
               engagement_score = ?, content = ?, updated_at = ?
           WHERE feed_id = ?""",
        (likes, comments, collects, shares, engagement,
         post.get("content", ""), now, post["feed_id"]),
    )
    return False


def start_xhs_scrape_run(conn: sqlite3.Connection, keyword: str) -> int:
    cur = conn.execute(
        "INSERT INTO xhs_scrape_runs (keyword, started_at) VALUES (?, ?)",
        (keyword, _now_iso()),
    )
    conn.commit()
    return cur.lastrowid


def finish_xhs_scrape_run(
    conn: sqlite3.Connection,
    run_id: int,
    found: int,
    new: int,
    status: str = "done",
):
    conn.execute(
        """UPDATE xhs_scrape_runs
           SET posts_found = ?, new_posts = ?, finished_at = ?, status = ?
           WHERE id = ?""",
        (found, new, _now_iso(), status, run_id),
    )
    conn.commit()


def get_xhs_stats(conn: sqlite3.Connection) -> dict:
    total_posts = conn.execute("SELECT COUNT(*) FROM xhs_posts").fetchone()[0]
    total_runs = conn.execute("SELECT COUNT(*) FROM xhs_scrape_runs").fetchone()[0]

    keywords = conn.execute(
        "SELECT keyword, COUNT(*) as cnt FROM xhs_posts GROUP BY keyword ORDER BY cnt DESC"
    ).fetchall()

    last_run = conn.execute(
        "SELECT * FROM xhs_scrape_runs ORDER BY id DESC LIMIT 1"
    ).fetchone()

    return {
        "total_posts": total_posts,
        "total_runs": total_runs,
        "keywords": [(r["keyword"], r["cnt"]) for r in keywords],
        "last_run": dict(last_run) if last_run else None,
    }


def get_stats(conn: sqlite3.Connection) -> dict:
    total_products = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    total_runs = conn.execute("SELECT COUNT(*) FROM scrape_runs").fetchone()[0]
    total_price_changes = conn.execute("SELECT COUNT(*) FROM price_history").fetchone()[0]

    keywords = conn.execute(
        "SELECT search_keyword, COUNT(*) as cnt FROM products GROUP BY search_keyword ORDER BY cnt DESC"
    ).fetchall()

    last_run = conn.execute(
        "SELECT * FROM scrape_runs ORDER BY id DESC LIMIT 1"
    ).fetchone()

    return {
        "total_products": total_products,
        "total_runs": total_runs,
        "total_price_changes": total_price_changes,
        "keywords": [(r["search_keyword"], r["cnt"]) for r in keywords],
        "last_run": dict(last_run) if last_run else None,
    }
