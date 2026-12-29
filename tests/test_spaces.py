from unittest.mock import patch

from playwright.sync_api import expect

from pages.your_workspace import TEST_SPACE_NAME, YourWorkspace
from tests.fake_posit import BrowserTestCase


def quick_expect(locator):
    """expect(), without waiting 30 seconds for a dialog that will not close."""
    assertions = expect(locator)

    class Quick:
        def to_be_visible(self):
            assertions.to_be_visible()

        def to_be_hidden(self, timeout=None):
            assertions.to_be_hidden(timeout=1_000)

    return Quick()


class SpacesTest(BrowserTestCase):
    def setUp(self):
        super().setUp()
        self.workspace = YourWorkspace()
        self.workspace.BASE_URL = self.fake.url
        self.workspace.set_context(self.context)

    def delete(self):
        self.page.goto(self.fake.url)
        self.workspace.open_accounts_spaces_page()
        self.workspace.delete_test_space()
        self.page.wait_for_load_state("networkidle")
        self.page.wait_for_timeout(500)

    def test_keeps_a_space_the_tests_did_not_create(self):
        self.fake.reset(spaces=["My thesis"])
        self.delete()
        self.assertEqual(self.fake.deleted, [])

    def test_keeps_spaces_that_only_contain_a_test_space_name(self):
        for name in ("behave-auto-0123abcd notes", "my behave-auto-0123abcd"):
            with self.subTest(name):
                self.fake.reset(spaces=[name])
                self.delete()
                self.assertEqual(self.fake.deleted, [])

    def test_keeps_the_space_when_two_names_match_the_selector(self):
        self.fake.reset(spaces=["behave-auto-0123abcd"])
        self.page.goto(self.fake.url)
        self.workspace.open_accounts_spaces_page()
        self.page.evaluate(
            """() => document.querySelector(".spaceName")
            .after(Object.assign(document.createElement("h2"),
                                 {className: "spaceName", textContent: "My thesis"}))"""
        )
        self.workspace.delete_test_space()
        self.page.wait_for_timeout(500)
        self.assertEqual(self.fake.deleted, [])

    def test_deletes_a_space_the_tests_created(self):
        self.fake.reset(spaces=["behave-auto-0123abcd"])
        self.delete()
        self.assertEqual(self.fake.deleted, ["behave-auto-0123abcd"])

    def test_keeps_a_space_that_only_starts_like_a_test_space(self):
        self.fake.reset(spaces=["behave-auto-notes"])
        self.delete()
        self.assertEqual(self.fake.deleted, [])

    def test_keeps_the_space_when_its_name_cannot_be_read(self):
        self.fake.reset(spaces=["behave-auto-0123abcd"])
        self.workspace.SPACE_DETAILS_NAME = ".no-such-element"
        self.delete()
        self.assertEqual(self.fake.deleted, [])

    def test_does_not_confirm_if_the_open_space_changes(self):
        self.fake.reset(spaces=["behave-auto-0123abcd"])
        self.page.goto(self.fake.url)
        self.workspace.open_accounts_spaces_page()
        self.page.wait_for_load_state("networkidle")
        self.page.evaluate(
            """() => document.getElementById("spaceDetailsDeleteSpaceButton")
            .addEventListener("click", () => {
                document.querySelector(".spaceName").textContent = "My thesis";
            })"""
        )
        with self.assertRaisesRegex(AssertionError, "not deleted"):
            self.workspace.delete_test_space()
        self.assertEqual(self.fake.deleted, [])

    def test_a_refused_deletion_fails_the_step(self):
        self.fake.reset(spaces=["behave-auto-0123abcd"], refuse_delete=True)
        with patch("pages.your_workspace.expect", quick_expect):
            with self.assertRaisesRegex(AssertionError, "not have been deleted"):
                self.delete()

    def test_creates_a_space(self):
        name = "behave-auto-0123abcd"
        self.assertRegex(name, TEST_SPACE_NAME)
        self.page.goto(self.fake.url)
        self.workspace.create_space(name)
        self.assertEqual(self.fake.spaces, [name])

    def test_space_limit_fails_clearly_and_deletes_nothing(self):
        self.fake.reset(spaces=["My thesis"])
        self.page.goto(self.fake.url)
        with patch("pages.your_workspace.expect", quick_expect):
            with self.assertRaisesRegex(AssertionError, "space limit"):
                self.workspace.create_space("behave-auto-0123abcd")
        self.assertEqual(self.fake.spaces, ["My thesis"])
        self.assertEqual(self.fake.deleted, [])

    def test_waits_for_the_space_count_on_a_slow_connection(self):
        self.fake.reset(spaces=["behave-auto-0123abcd"], delay=3)
        self.delete()
        self.assertEqual(self.fake.deleted, ["behave-auto-0123abcd"])
