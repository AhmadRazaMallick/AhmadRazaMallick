"""SQLite storage for the Northbridge Post. All timestamps are UTC."""
import json
import re
import sqlite3
import unicodedata
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

CATEGORIES = {"campus": "Campus", "technology": "Technology", "culture": "Culture", "sports": "Sports"}
SEED = Path(__file__).with_name("sample_stories.json")


class EditorialError(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


@contextmanager
def connection(database):
    with closing(sqlite3.connect(database, timeout=5)) as db:
        db.row_factory = sqlite3.Row
        with db:
            yield db


def initialize(database):
    database = Path(database)
    database.parent.mkdir(parents=True, exist_ok=True)
    with connection(database) as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""
            CREATE TABLE IF NOT EXISTS stories (
                id INTEGER PRIMARY KEY,
                slug TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                byline TEXT NOT NULL,
                summary TEXT NOT NULL,
                body TEXT NOT NULL,
                breaking INTEGER NOT NULL CHECK (breaking IN (0, 1)),
                status TEXT NOT NULL CHECK (status IN ('draft', 'published')),
                published_at TEXT,
                revision INTEGER NOT NULL DEFAULT 1,
                CHECK (status != 'published' OR published_at IS NOT NULL)
            )
        """)
        db.execute("CREATE INDEX IF NOT EXISTS edition ON stories(status, published_at DESC)")
        if db.execute("PRAGMA user_version").fetchone()[0] == 0:
            stories = json.loads(SEED.read_text(encoding="utf-8"))
            db.executemany("""
                INSERT INTO stories(slug, title, category, byline, summary, body, breaking, status, published_at)
                VALUES(:slug, :title, :category, :byline, :summary, :body, :breaking, 'published', :published_at)
            """, stories)
            db.execute("PRAGMA user_version = 1")


def published(db, category="", query="", day="", breaking=False):
    where = ["status = 'published'"]
    params = []
    if category:
        where.append("category = ?")
        params.append(category)
    if day:
        where.append("substr(published_at, 1, 10) = ?")
        params.append(day)
    if breaking:
        where.append("breaking = 1")
    if query:
        # instr treats punctuation, including % and _, as literal search text.
        columns = ("title", "summary", "body", "byline")
        where.append("(" + " OR ".join("instr(lower(" + col + "), lower(?)) > 0" for col in columns) + ")")
        params.extend([query] * len(columns))
    return db.execute("SELECT * FROM stories WHERE " + " AND ".join(where) +
                      " ORDER BY published_at DESC, id DESC", params).fetchall()


def edition_days(db):
    return [r[0] for r in db.execute("""
        SELECT DISTINCT substr(published_at, 1, 10) AS day FROM stories
        WHERE status = 'published' ORDER BY day DESC
    """)]


def story(db, slug, include_drafts=False):
    statement = "SELECT * FROM stories WHERE slug = ?"
    if not include_drafts:
        statement += " AND status = 'published'"
    return db.execute(statement, (slug,)).fetchone()


def draft_slug(db, title):
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    base = re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")[:70].rstrip("-") or "story"
    candidate = base
    index = 1
    while db.execute("SELECT 1 FROM stories WHERE slug = ?", (candidate,)).fetchone():
        index += 1
        candidate = f"{base}-{index}"
    return candidate


def save_story(db, form, existing_slug=None):
    values = {key: form.get(key, "").strip() for key in ("title", "category", "byline", "summary", "body", "status")}
    for key, limit in (("title", 150), ("byline", 80), ("summary", 320), ("body", 20000)):
        if not 1 <= len(values[key]) <= limit:
            raise EditorialError(f"Enter a {key} between 1 and {limit:,} characters.")
    if values["category"] not in CATEGORIES or values["status"] not in ("draft", "published"):
        raise EditorialError("Choose a listed section and publication status.")
    values["breaking"] = int(form.get("breaking") == "1")
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    db.execute("BEGIN IMMEDIATE")
    if existing_slug:
        old = story(db, existing_slug, include_drafts=True)
        if old is None:
            raise EditorialError("This story could not be found.", 404)
        if form.get("revision") != str(old["revision"]):
            raise EditorialError("Another edit was saved first. Reopen the story from the newsroom to see that version.", 409)
        values["published_at"] = old["published_at"]
        if values["status"] == "published" and not values["published_at"]:
            values["published_at"] = timestamp
        values["slug"] = existing_slug
        db.execute("""
            UPDATE stories SET title=:title, category=:category, byline=:byline, summary=:summary, body=:body,
                breaking=:breaking, status=:status, published_at=:published_at, revision=revision+1
            WHERE slug=:slug
        """, values)
        return existing_slug
    values["slug"] = draft_slug(db, values["title"])
    values["published_at"] = timestamp if values["status"] == "published" else None
    db.execute("""
        INSERT INTO stories(slug, title, category, byline, summary, body, breaking, status, published_at)
        VALUES(:slug, :title, :category, :byline, :summary, :body, :breaking, :status, :published_at)
    """, values)
    return values["slug"]
