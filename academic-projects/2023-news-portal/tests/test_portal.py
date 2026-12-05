"""Reader and editorial workflows against a temporary HTTP server and SQLite database."""
import re
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from app import make_server

STORY = dict(title="Student print studio", category="culture", byline="Demo Editor",
             summary="Printmaking returns to the studio.", body="First paragraph.\n\nSecond paragraph.",
             status="draft", breaking="1")


class PortalTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.db = Path(self.directory.name) / "news.sqlite3"
        self.start()
        self.addCleanup(self.stop)

    def start(self):
        self.server = make_server(0, self.db)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02})
        self.thread.start()
        self.url = "http://127.0.0.1:" + str(self.server.server_port)

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def call(self, path, payload=None):
        data = urlencode(payload).encode() if payload is not None else None
        try:
            response = urlopen(self.url + path, data=data, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            return response.status, response.read().decode("utf-8")

    def edit_fields(self, path):
        status, page = self.call(path)
        self.assertEqual(status, 200)
        return {key: re.search(f'name="{key}" value="([^"]*)"', page)[1] for key in ("token", "revision")}

    def test_front_category_breaking_and_article(self):
        self.assertIn("The library after five", self.call("/")[1])
        culture = self.call("/?category=culture")[1]
        self.assertIn("Inside the poster room", culture)
        self.assertNotIn("The library after five", culture)
        breaking = self.call("/?edition=breaking")[1]
        self.assertIn("Evening shuttle moves", breaking)
        self.assertNotIn("Inside the poster room", breaking)
        status, detail = self.call("/story/the-library-after-five")
        self.assertEqual(status, 200)
        self.assertIn("A group of students", detail)

    def test_date_archive_and_search(self):
        archive = self.call("/?edition=archive&date=2023-11-19")[1]
        self.assertIn("Inside the poster room", archive)
        self.assertNotIn("The library after five", archive)
        self.assertIn("0 stories", self.call("/?edition=archive&date=2023-11-01")[1])
        self.assertIn("At the repair café", self.call("/?q=keyboards")[1])
        self.assertIn("0 stories", self.call("/?q=%25")[1])
        self.assertEqual(self.call("/?edition=archive&date=2023-02-31")[0], 400)
        self.assertEqual(self.call("/?category=missing")[0], 404)

    def test_draft_publish_edit_and_unpublish(self):
        editor = "/desk/edit/student-print-studio"
        public = "/story/student-print-studio"
        status, landing = self.call("/desk/new", STORY | self.edit_fields("/desk/new"))
        self.assertEqual(status, 200)
        self.assertIn("Draft saved.", landing)
        self.assertEqual(self.call(public)[0], 404)
        for path in ("/", "/?category=culture", "/?edition=breaking", "/?q=printmaking"):
            self.assertNotIn("Student print studio", self.call(path)[1])
        data = STORY | {"status":"published"} | self.edit_fields(editor)
        self.assertIn("Story published.", self.call(editor, data)[1])
        self.assertIn("Second paragraph.", self.call(public)[1])
        self.assertIn("Student print studio", self.call("/?edition=breaking")[1])
        self.assertEqual(self.call(editor, data | {"title":"Stale edit"})[0], 409)
        changed = STORY | {"title":"A new studio title", "status":"published"} | self.edit_fields(editor)
        self.assertEqual(self.call(editor, changed)[0], 200)
        self.assertIn("A new studio title", self.call(public)[1])
        self.assertEqual(self.call(editor, STORY | self.edit_fields(editor))[0], 200)
        self.assertEqual(self.call(public)[0], 404)

    def test_seed_and_edits_survive_restart(self):
        editor = "/desk/edit/poster-room-opens"
        self.call(editor, STORY | {"title":"Updated exhibition","status":"published"} | self.edit_fields(editor))
        self.stop()
        self.start()
        self.assertIn("Updated exhibition", self.call("/story/poster-room-opens")[1])
        self.assertEqual(self.call("/?category=culture")[1].count("Updated exhibition"), 1)

    def test_duplicate_titles_keep_distinct_permalinks(self):
        for _ in range(2):
            self.call("/desk/new", STORY | {"status":"published"} | self.edit_fields("/desk/new"))
        self.assertEqual(self.call("/story/student-print-studio")[0], 200)
        self.assertEqual(self.call("/story/student-print-studio-2")[0], 200)

    def test_rejected_form_and_unknown_story(self):
        self.assertEqual(self.call("/desk/new", STORY)[0], 403)
        status, page = self.call("/desk/new", STORY | {"title":""} | self.edit_fields("/desk/new"))
        self.assertEqual(status, 400)
        self.assertIn("Printmaking returns", page)
        self.assertEqual(self.call("/story/unknown-story")[0], 404)


if __name__ == "__main__":
    unittest.main()
