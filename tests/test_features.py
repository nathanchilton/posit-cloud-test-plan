import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent


def dry_run(*args):
    """List scenarios without running hooks or steps."""
    return subprocess.run(
        [sys.executable, "-B", "-m", "behave", "--dry-run", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    ).stdout


class FeatureFilesTest(unittest.TestCase):
    def test_every_feature_file_has_the_extension_behave_loads(self):
        for path in (ROOT / "features").iterdir():
            if path.is_file() and path.suffix != ".py":
                self.assertEqual(path.suffix, ".feature", path.name)

    def test_work_in_progress_is_skipped_by_default(self):
        output = dry_run("features/5-project-management.feature")
        self.assertIn("19 skipped", output)
        self.assertNotIn("undefined", output)

    def test_work_in_progress_can_be_listed(self):
        output = dry_run("-t", "@wip", "features/5-project-management.feature")
        self.assertIn("75 undefined", output)
