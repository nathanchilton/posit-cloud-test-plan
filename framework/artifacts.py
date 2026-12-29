"""Screenshots and traces that help to diagnose a failed scenario.

Both can contain account data, so they are written to a folder that git ignores.
"""

import re
from datetime import datetime
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError

ARTIFACTS_DIR = Path("test-results")

# A trace records the value of every field on the page, passwords included
CLEAR_PASSWORDS = """() => {
    for (const field of document.querySelectorAll(
        "input[type=password], input[name=password]"
    )) {
        field.value = "";
        field.removeAttribute("value");
    }
}"""


def start_trace(context):
    """Call after logging in, so that the password is not recorded."""
    # The login form may still be in the page, so empty it first
    try:
        for frame in context.page.frames:
            frame.evaluate(CLEAR_PASSWORDS)
    except PlaywrightError as error:
        print(f"Not tracing, as the password fields could not be cleared: {error}")
        return
    context.browser_context.tracing.start(screenshots=True, snapshots=True)
    context.tracing = True


def finish_scenario(context, scenario):
    """Stop any trace. If the scenario failed, keep it and take a screenshot."""
    failed = scenario.status.has_failed()
    name = re.sub(r"[^A-Za-z0-9]+", "-", scenario.name).strip("-")[:80]
    path = ARTIFACTS_DIR / f"{datetime.now():%Y%m%d-%H%M%S-%f}-{name}"

    # A problem here is only reported, so that it does not hide the real failure
    if failed:
        try:
            context.page.screenshot(path=f"{path}.png", full_page=True)
            print(f"Screenshot saved to {path}.png")
        except Exception as error:
            print(f"Could not save a screenshot: {error}")

    if "tracing" in context:
        try:
            if failed:
                context.browser_context.tracing.stop(path=f"{path}.zip")
                print(f"Trace saved to {path}.zip")
            else:
                context.browser_context.tracing.stop()
        except Exception as error:
            print(f"Could not save a trace: {error}")
