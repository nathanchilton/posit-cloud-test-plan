import tempfile
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from behave.model_type import Status

from framework import artifacts
from tests.fake_posit import BrowserTestCase


class Context(SimpleNamespace):
    """Supports `in`, like behave's context."""

    def __contains__(self, name):
        return name in vars(self)


class ArtifactsTest(BrowserTestCase):
    def setUp(self):
        super().setUp()
        self.context = Context(page=self.page, browser_context=self.browser_context)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name, "test-results")
        patcher = patch.object(artifacts, "ARTIFACTS_DIR", self.folder)
        patcher.start()
        self.addCleanup(patcher.stop)

    def finish(self, status):
        scenario = SimpleNamespace(name='A "scenario" / name', status=status)
        artifacts.finish_scenario(self.context, scenario)
        return sorted(path.suffix for path in self.folder.glob("*"))

    def test_failure_saves_a_screenshot_and_trace(self):
        self.page.goto(self.fake.url)
        artifacts.start_trace(self.context)
        self.page.reload()
        self.assertEqual(self.finish(Status.failed), [".png", ".zip"])
        self.assertTrue(zipfile.is_zipfile(next(self.folder.glob("*.zip"))))

    def test_error_also_counts_as_a_failure(self):
        self.assertEqual(self.finish(Status.error), [".png"])

    def test_what_happens_before_tracing_starts_is_not_recorded(self):
        self.page.set_content("<input>")
        self.page.locator("input").fill("fake-password-value")
        self.page.set_content("<p>logged in</p>")
        artifacts.start_trace(self.context)
        self.finish(Status.failed)
        with zipfile.ZipFile(next(self.folder.glob("*.zip"))) as trace:
            for name in trace.namelist():
                self.assertNotIn(b"fake-password-value", trace.read(name), name)

    def test_success_saves_nothing(self):
        artifacts.start_trace(self.context)
        self.assertEqual(self.finish(Status.passed), [])
        # The trace was stopped, so the next scenario can start one
        artifacts.start_trace(self.context)
