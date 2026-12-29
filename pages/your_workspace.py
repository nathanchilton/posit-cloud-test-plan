import re
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, expect

# The tests only ever delete spaces whose whole name matches this pattern.
TEST_SPACE_PREFIX = "behave-auto-"
TEST_SPACE_NAME = re.compile(TEST_SPACE_PREFIX + "[0-9a-f]{8}")


class YourWorkspace:
    instance = None

    @classmethod
    def get_instance(cls):
        if cls.instance is None:
            cls.instance = YourWorkspace()
        return cls.instance

    def set_context(self, context):
        self.context = context
        self.page = context.page

    BASE_URL = "https://posit.cloud"

    # Selectors
    NEW_SPACE_BUTTON = "div.navMenu button.newSpace"  # CSS selector
    NEW_PROJECT_BUTTON = "button[title='New Project']"  # CSS selector
    NEW_RSTUDIO_PROJECT_BUTTON = "button.newRStudioProject"  # CSS selector
    PROJECT_NAME = "button.projectTitle"  # CSS selector
    RSTUDIO_CONSOLE = "div#rstudio_workbench_panel_console"  # CSS selector
    RSTUDIO_PROJECT_FILE = "div[title='project.Rproj']"
    DELETE_SPACE_BUTTON = "button#spaceDetailsDeleteSpaceButton"  # CSS selector
    # Name of the space that the delete button acts on.
    # Not verified against the live site: if it does not match, nothing is deleted.
    SPACE_DETAILS_NAME = "div.spaceDetails .spaceName"  # CSS selector

    def load(self):
        self.page.goto(self.BASE_URL)

    def ide_iframe(self):
        return self.page.frame_locator("iframe#contentIFrame")

    def get_account_id(self):

        link_with_account_id = self.page.locator(
            "//a[contains(@href, '/accounts/')]"
        ).first

        href_attribute = link_with_account_id.get_attribute("href")
        m = re.search("/accounts/(\\d+)/", href_attribute)
        if not m:
            raise Exception("Account ID was not found in the DOM!")
        return m.group(1)

    def open_accounts_spaces_page(self):
        # "networkidle": also wait for the requests that fill in the space count
        self.page.goto(
            f"{self.BASE_URL}/accounts/{self.get_account_id()}/spaces",
            wait_until="networkidle",
        )

    def get_spaces_count(self):
        spaces_count_element = self.page.locator("div.sectionTitleDetails")
        expect(spaces_count_element).to_be_visible()

        # This counter shows 0 until its data arrives, so only read it after
        # open_accounts_spaces_page(), which waits for the page's requests to finish.

        spaces_count = int(
            re.search("(\d+)", spaces_count_element.text_content()).group(1)
        )
        return spaces_count

    def open_space_is_a_test_space(self):
        name = self.page.locator(self.SPACE_DETAILS_NAME)
        if name.count() != 1:
            print("Not deleting: could not read the name of the open space.")
            return False
        text = name.text_content().strip()
        if not TEST_SPACE_NAME.fullmatch(text):
            print(f"Not deleting '{text}': it was not created by these tests.")
            return False
        return True

    def delete_test_space(self):
        if self.get_spaces_count() == 0 or not self.open_space_is_a_test_space():
            return

        # TODO: Instead of using the browser interface, we could send a DELETE request like this:
        # https://api.posit.cloud/v1/spaces/485315?project_cleanup=delete

        self.page.locator(self.DELETE_SPACE_BUTTON).click()

        # Find prompt that asks if the user is "absolutely sure"
        absolutely_sure_message = self.page.get_by_text(
            re.compile(".*If you are absolutely sure.*")
        ).text_content()

        # Use a regular expression to extract the message that the user is instructed to type
        text_to_type = re.search('.*"([^"]+)".*', absolutely_sure_message).group(1)

        # Type in the requested text and click the Delete button
        self.page.locator("input#deleteSpaceTest").fill(text_to_type)

        # Check again, directly before the irreversible click
        if not self.open_space_is_a_test_space():
            raise AssertionError("The open space changed; it was not deleted.")
        self.page.locator("button#deleteSpaceSubmit").click()

        # The confirmation closes once the space has been deleted
        try:
            expect(self.page.locator("input#deleteSpaceTest")).to_be_hidden(
                timeout=30_000
            )
        except AssertionError as error:
            raise AssertionError("The old test space may not have been deleted.") from error

    def create_space(self, name):
        try:
            self.click_new_space_button()
            self.page.locator("input#name").fill(name)
            self.page.locator("dialog button[type='submit']").click()
            # The dialog closes once the space has been created
            expect(self.page.locator("input#name")).to_be_hidden(timeout=30_000)
        except (PlaywrightError, AssertionError) as error:
            raise AssertionError(
                f"Could not create the space '{name}'. The account may have reached its "
                "space limit. These tests never delete a space they did not create, so "
                "use a dedicated test account, or remove the space yourself if you are "
                "sure you no longer need it."
            ) from error

    def click_new_space_button(self):
        self.page.locator(self.NEW_SPACE_BUTTON).click()

    def click_new_project_button(self):
        self.page.locator(self.NEW_PROJECT_BUTTON).click()

    def click_new_rstudio_project_button(self):
        self.page.locator(self.NEW_RSTUDIO_PROJECT_BUTTON).click()

    def project_name(self):
        return self.page.locator(self.PROJECT_NAME)

    def rstudio_console(self):
        return self.ide_iframe().locator(self.RSTUDIO_CONSOLE)

    def rstudio_project_file(self):
        return self.ide_iframe().locator(self.RSTUDIO_PROJECT_FILE)


your_workspace = YourWorkspace.get_instance()
