"""Start the News Portal with: python app.py"""
import argparse
import hmac
import re
import secrets
import sqlite3
import sys
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import newsroom
import views

ROOT = Path(__file__).resolve().parent
MAX_FORM_BYTES = 320 * 1024


def fields(encoded):
    try:
        entries = parse_qs(encoded, keep_blank_values=True, max_num_fields=20, errors="strict")
    except (ValueError, UnicodeError) as error:
        raise newsroom.EditorialError("This form could not be read.") from error
    if any(len(value) != 1 for value in entries.values()):
        raise newsroom.EditorialError("Submit each field once.")
    return {key: value[0] for key, value in entries.items()}


class Handler(BaseHTTPRequestHandler):
    server_version = "NorthbridgePost/1"
    sys_version = ""

    def respond(self, status, text, mime="text/html", location=None):
        payload = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'")
        if location:
            self.send_header("Location", location)
        self.end_headers()
        if payload:
            self.wfile.write(payload)

    def do_GET(self):
        self.dispatch(False)

    def do_POST(self):
        self.dispatch(True)

    def dispatch(self, writing):
        try:
            port = self.server.server_port
            hosts = {f"localhost:{port}", f"127.0.0.1:{port}"}
            if port == 80:
                hosts.update(("localhost", "127.0.0.1"))
            if self.headers.get("Host") not in hosts:
                raise newsroom.EditorialError("Open the local address printed by the server.", 403)
            target = urlsplit(self.path)
            if writing:
                self.submit(target.path)
            elif target.path == "/static/press.css":
                self.respond(200, (ROOT / "static" / "press.css").read_text(encoding="utf-8"), "text/css")
            elif target.path == "/favicon.ico":
                self.respond(204, "")
            else:
                with newsroom.connection(self.server.database) as db:
                    page = self.page(db, target.path, fields(target.query))
                self.respond(200, page)
        except newsroom.EditorialError as error:
            self.respond(error.status, views.problem(error.status, str(error)))
        except (sqlite3.Error, OSError) as error:
            print(f"Request failed: {type(error).__name__}", file=sys.stderr)
            if not isinstance(error, (BrokenPipeError, ConnectionResetError)):
                self.respond(500, views.problem(500, "The newspaper could not be loaded. Check the server terminal and data folder."))

    def page(self, db, path, params):
        if path == "/":
            category = params.get("category", "")
            query = params.get("q", "").strip()
            edition = params.get("edition", "")
            day = params.get("date", "")
            if category and category not in newsroom.CATEGORIES:
                raise newsroom.EditorialError("This section does not exist.", 404)
            if edition not in ("", "breaking", "archive") or len(query) > 120:
                raise newsroom.EditorialError("Choose a listed edition or a shorter search term.")
            if day:
                try:
                    if date.fromisoformat(day).isoformat() != day:
                        raise ValueError
                except ValueError as error:
                    raise newsroom.EditorialError("Enter an edition date as YYYY-MM-DD.") from error
            days = newsroom.edition_days(db) if edition == "archive" else []
            if days and not day:
                day = days[0]
            rows = newsroom.published(db, category, query, day, breaking=edition == "breaking")
            if not any((category, query, edition, day)):
                return views.front(rows)
            return views.listing(rows, category, query, edition, day, days)
        if path == "/desk":
            rows = db.execute("SELECT * FROM stories ORDER BY (status='draft') DESC, id DESC").fetchall()
            notice = {"draft": "Draft saved.", "published": "Story published."}.get(params.get("saved"), "")
            return views.desk(rows, notice)
        if path == "/desk/new":
            return views.editor(None, self.server.form_token)
        match = re.fullmatch(r"/(story|desk/edit)/([a-z0-9-]+)", path)
        if match:
            kind, slug = match.groups()
            edit = kind == "desk/edit"
            row = newsroom.story(db, slug, include_drafts=edit)
            if row is not None:
                if edit:
                    return views.editor(row, self.server.form_token, slug)
                related = newsroom.published(db, category=row["category"])
                return views.article(row, related)
        raise newsroom.EditorialError("The requested page is unavailable.", 404)

    def submit(self, path):
        match = re.fullmatch(r"/desk/edit/([a-z0-9-]+)", path)
        if path != "/desk/new" and not match:
            raise newsroom.EditorialError("This editing page does not exist.", 404)
        slug = match.group(1) if match else None
        if self.headers.get_content_type() != "application/x-www-form-urlencoded":
            raise newsroom.EditorialError("Use the story editor to submit changes.", 415)
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError as error:
            raise newsroom.EditorialError("The form length is missing.", 411) from error
        if not 0 < length <= MAX_FORM_BYTES:
            raise newsroom.EditorialError("The submitted form is too large or empty.", 413)
        try:
            form = fields(self.rfile.read(length).decode("utf-8"))
        except UnicodeDecodeError as error:
            raise newsroom.EditorialError("Use UTF-8 text in the story editor.") from error
        if not hmac.compare_digest(form.get("token", "").encode(), self.server.form_token.encode()):
            raise newsroom.EditorialError("Reopen the story editor and submit the form again.", 403)
        try:
            with newsroom.connection(self.server.database) as db:
                newsroom.save_story(db, form, slug)
        except newsroom.EditorialError as error:
            self.respond(error.status, views.editor(form, self.server.form_token, slug, str(error)))
            return
        self.respond(303, "", location="/desk?saved=" + form["status"].strip())


def make_server(port, database):
    newsroom.initialize(database)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.database = database
    server.form_token = secrets.token_urlsafe(32)
    return server


def main():
    parser = argparse.ArgumentParser(description="Run the Northbridge Post on this computer.")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", type=Path, default=ROOT / "data" / "news.sqlite3")
    args = parser.parse_args()
    with make_server(args.port, args.db) as server:
        print(f"News Portal: http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
