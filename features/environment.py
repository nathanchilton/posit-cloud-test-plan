from behave import *
from playwright.sync_api import sync_playwright
import os.path
import json

from framework.artifacts import finish_scenario


def get_login_credentials(context):
    if os.path.isfile("env.json"):
        from dotmap import DotMap

        ENV_JSON = DotMap(json.load(open("env.json"))).toDict()
        context.USERNAME = ENV_JSON.get("USERNAME")
        context.PASSWORD = ENV_JSON.get("PASSWORD")

    if not (getattr(context, "USERNAME", None) and getattr(context, "PASSWORD", None)):
        # An exception, not exit(): behave then reports the reason and fails the run
        raise RuntimeError(
            """Missing credentials.

        Please create an env.json file in the root of this project,
            with valid credentials for a "Cloud Free" posit.cloud account.

            The file should look like this, but contain real credentials:
            {
                "USERNAME": "username@example.com",
                "PASSWORD": "vszUd_LOL-Th1S1SN0TMyP@$$w0RDxxx!"
            }
            """
        )


def set_up_faker():
    from faker import Faker

    fake = Faker()
    return fake


def before_all(context):

    get_login_credentials(context)
    context.fake = set_up_faker()

    playwright = sync_playwright().start()
    context.playwright = playwright

    browser_ = playwright.chromium.launch(headless=False)
    context.browser_context = browser_.new_context()
    context.page = context.browser_context.new_page()


def after_scenario(context, scenario):
    finish_scenario(context, scenario)


def after_all(context):
    # Playwright was never started if before_all failed
    if "playwright" in context:
        context.playwright.stop()
