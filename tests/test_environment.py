import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ENVIRONMENT = Path(__file__).parent.parent / "features" / "environment.py"

# One step that only passes, so a run can never get as far as a web page
FEATURE = """Feature: Stub
    Scenario: Stub
        Given a stub step
"""
STEPS = """from behave import step


@step("a stub step")
def step_impl(context):
    pass
"""


class MissingCredentialsTest(unittest.TestCase):
    def run_behave(self, env_json):
        with tempfile.TemporaryDirectory() as folder:
            features = Path(folder, "features")
            Path(features, "steps").mkdir(parents=True)
            shutil.copy(ENVIRONMENT, features)
            shutil.copytree(ENVIRONMENT.parent.parent / "framework", Path(folder, "framework"))
            Path(features, "stub.feature").write_text(FEATURE)
            Path(features, "steps", "stub.py").write_text(STEPS)
            if env_json is not None:
                Path(folder, "env.json").write_text(env_json)
            return subprocess.run(
                [sys.executable, "-B", "-m", "behave"],
                cwd=folder,
                capture_output=True,
                text=True,
                timeout=60,
            )

    def assert_fails_clearly(self, env_json):
        result = self.run_behave(env_json)
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, output)
        self.assertIn("Missing credentials", output)
        self.assertNotIn("AttributeError", output)
        self.assertIn("0 steps passed", output)

    def test_no_env_json(self):
        self.assert_fails_clearly(None)

    def test_missing_password(self):
        self.assert_fails_clearly(json.dumps({"USERNAME": "nobody@example.invalid"}))

    def test_empty_password(self):
        self.assert_fails_clearly(
            json.dumps({"USERNAME": "nobody@example.invalid", "PASSWORD": ""})
        )
