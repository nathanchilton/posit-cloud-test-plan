"""Runs behave with the real hooks, login and steps, against local pages only."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).parent.parent
PASSWORD = "fake-password-value"

FEATURE = """Feature: Stub
    Scenario: Stub
        Given a Cloud Free user is on the "Your Workspace" page
        Then a failing step
"""
STEPS = """from behave import step


@step("a failing step")
def step_impl(context):
    raise AssertionError("failed on purpose")
"""
LOGIN_PAGE = """<input name="email"><button type="button">Continue</button>
<input name="password" type="password" {state}><button type="submit">Log In</button>
<p>Posit Cloud</p>
"""
# The browser is headless and cannot resolve any host, so only the local file loads
RUN = """import pathlib
import sys

from playwright.sync_api import BrowserType, Locator

launch = BrowserType.launch
BrowserType.launch = lambda self, **kwargs: launch(
    self, headless=True, args=["--host-resolver-rules=MAP * ~NOTFOUND"]
)
fill = Locator.fill
Locator.fill = lambda self, value, **kwargs: fill(self, value, timeout=2_000)

sys.path.insert(0, ".")
from pages.login_form import LoginForm

LoginForm.URL = pathlib.Path("login.html").resolve().as_uri()

from behave.__main__ import main

sys.exit(main([]))
"""


class FailedScenarioTest(unittest.TestCase):
    def run_scenario(self, password_field_state=""):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        folder = Path(temporary.name)
        for name in ("features", "framework", "pages"):
            shutil.copytree(ROOT / name, folder / name)
        for feature in (folder / "features").glob("*.feature"):
            feature.unlink()
        (folder / "features" / "stub.feature").write_text(FEATURE)
        (folder / "features" / "steps" / "stub.py").write_text(STEPS)
        (folder / "env.json").write_text(
            json.dumps({"USERNAME": "nobody@example.invalid", "PASSWORD": PASSWORD})
        )
        (folder / "login.html").write_text(
            LOGIN_PAGE.format(state=password_field_state)
        )
        (folder / "run.py").write_text(RUN)
        result = subprocess.run(
            [sys.executable, "-B", "run.py"],
            cwd=folder,
            capture_output=True,
            text=True,
            timeout=90,
        )
        self.assertNotEqual(result.returncode, 0)
        return result.stdout + result.stderr, folder / "test-results"

    def test_failure_after_login_saves_a_trace_without_the_password(self):
        output, results = self.run_scenario()
        self.assertIn("failed on purpose", output)
        self.assertNotIn(PASSWORD, output)
        self.assertEqual(len(list(results.glob("*.png"))), 1, output)
        traces = list(results.glob("*.zip"))
        self.assertEqual(len(traces), 1, output)
        with zipfile.ZipFile(traces[0]) as trace:
            for name in trace.namelist():
                self.assertNotIn(PASSWORD.encode(), trace.read(name), name)

    def test_login_failure_does_not_print_the_password(self):
        output, results = self.run_scenario(password_field_state="disabled")
        self.assertIn("Could not fill in the password field", output)
        self.assertNotIn(PASSWORD, output)
        self.assertEqual(list(results.glob("*.zip")), [])
