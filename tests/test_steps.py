import runpy
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from faker import Faker

from pages.your_workspace import TEST_SPACE_NAME, your_workspace

STEPS = Path(__file__).parent.parent / "features" / "steps" / "project-creation.py"


class NewSpaceNameTest(unittest.TestCase):
    def test_the_step_creates_a_name_that_can_be_deleted_later(self):
        steps = {}

        def record(text):
            return lambda function: steps.setdefault(text, function)

        with patch("behave.step", record):
            runpy.run_path(str(STEPS))
        with patch.object(your_workspace, "create_space") as create_space:
            for _ in range(20):
                steps["the user creates a new space"](SimpleNamespace(fake=Faker()))
        for call in create_space.call_args_list:
            self.assertRegex(call.args[0], f"^{TEST_SPACE_NAME.pattern}$")
