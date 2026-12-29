"""A local stand-in for the parts of posit.cloud that the page objects use.

The markup mirrors the selectors in pages/, not the live site.
"""

import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

from playwright.sync_api import sync_playwright

SPACES_PAGE = """<!DOCTYPE html>
<a href="/accounts/1/spaces">Spaces</a>
<div class="navMenu"><button class="newSpace">New Space</button></div>
<div class="sectionTitleDetails">0 spaces</div>
<div id="details"></div>
<dialog id="confirm">
  <p>If you are absolutely sure, type "delete space" below.</p>
  <input id="deleteSpaceTest">
  <button id="deleteSpaceSubmit">Delete</button>
</dialog>
<dialog id="create">
  <input id="name">
  <button type="submit">Create</button>
</dialog>
<script>
const byId = (id) => document.getElementById(id);
const post = (url, body) => fetch(url, {method: "POST", body: JSON.stringify(body)});

fetch("/api/spaces").then((r) => r.json()).then((spaces) => {
  document.querySelector("div.sectionTitleDetails").textContent = spaces.length + " spaces";
  if (!spaces.length) return;
  byId("details").innerHTML =
    '<div class="spaceDetails"><h2 class="spaceName"></h2>' +
    '<button id="spaceDetailsDeleteSpaceButton">Delete Space</button></div>';
  byId("details").querySelector(".spaceName").textContent = spaces[0];
  byId("spaceDetailsDeleteSpaceButton").onclick = () => byId("confirm").showModal();
});

byId("deleteSpaceSubmit").onclick = async () => {
  const response = await post("/api/delete", byId("deleteSpaceTest").value);
  if (response.ok) byId("confirm").close();
};
document.querySelector("button.newSpace").onclick = () => byId("create").showModal();
byId("create").querySelector("button").onclick = async () => {
  const response = await post("/api/create", byId("name").value);
  if (response.ok) byId("create").close();
};
</script>
"""


class FakePosit:
    def __init__(self):
        self.reset()
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def reply(self, status, content_type, body):
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.end_headers()
                self.wfile.write(body.encode())

            def do_GET(self):
                if self.path == "/api/spaces":
                    time.sleep(fake.delay)
                    self.reply(200, "application/json", json.dumps(fake.spaces))
                else:
                    self.reply(200, "text/html", SPACES_PAGE)

            def do_POST(self):
                length = int(self.headers["Content-Length"])
                body = json.loads(self.rfile.read(length))
                if self.path == "/api/delete":
                    if fake.refuse_delete:
                        return self.reply(500, "text/plain", "refused")
                    fake.deleted.append(fake.spaces.pop(0))
                elif len(fake.spaces) >= fake.limit:
                    return self.reply(403, "text/plain", "space limit")
                else:
                    fake.spaces.append(body)
                self.reply(200, "text/plain", "ok")

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def reset(self, spaces=(), delay=0, limit=1, refuse_delete=False):
        self.spaces = list(spaces)
        self.deleted = []
        self.delay = delay
        self.limit = limit
        self.refuse_delete = refuse_delete

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class BrowserTestCase(unittest.TestCase):
    """Headless browser that can only reach the local fake."""

    @classmethod
    def setUpClass(cls):
        cls.fake = FakePosit()
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch(headless=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.fake.close()

    def setUp(self):
        self.fake.reset()
        self.browser_context = self.browser.new_context()
        self.browser_context.route(
            "**/*",
            lambda route: (
                route.continue_()
                if route.request.url.startswith(self.fake.url)
                else route.abort()
            ),
        )
        self.page = self.browser_context.new_page()
        self.context = SimpleNamespace(
            page=self.page, browser_context=self.browser_context
        )

    def tearDown(self):
        self.browser_context.close()
