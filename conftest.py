"""
Pytest configuration and fixtures for EPEX Market scraping tests.

Provides browser fixtures and configuration options for Playwright
synchronous API usage across all tests.
"""

import logging
import pytest
from pathlib import Path
from typing import Generator
from playwright.sync_api import sync_playwright, Browser, BrowserContext, Page

# Common realistic user agent to reduce automation fingerprinting
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Safari/537.36"
)


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

logger = logging.getLogger(__name__)


def pytest_addoption(parser: pytest.Parser) -> None:
    """
    Register custom command-line options for Pytest.

    Allows users to specify browser type and headed/headless mode.
    """
    parser.addoption(
        "--browser",
        action="store",
        default="chromium",
        help="Browser type: chromium, firefox, or webkit (default: chromium)",
        choices=["chromium", "firefox", "webkit"],
    )
    parser.addoption(
        "--headed",
        action="store_true",
        default=False,
        help="Run browser in headed mode (default: headless)",
    )


@pytest.fixture(scope="session")
def browser_type(request: pytest.FixtureRequest) -> str:
    """
    Get the browser type from command-line option.

    Args:
        request: Pytest request fixture.

    Returns:
        Browser type string: "chromium", "firefox", or "webkit".
    """
    return request.config.getoption("--browser")


@pytest.fixture(scope="session")
def headed_mode(request: pytest.FixtureRequest) -> bool:
    """
    Get headed/headless mode from command-line option.

    Args:
        request: Pytest request fixture.

    Returns:
        True if headed mode is requested, False for headless.
    """
    return request.config.getoption("--headed")


@pytest.fixture(scope="session")
def browser(browser_type: str, headed_mode: bool) -> Generator[Browser, None, None]:
    """
    Session-scoped fixture providing a Playwright browser instance.

    The browser instance is created once per test session and shared
    across all tests. It respects the --browser and --headed CLI options.

    Args:
        browser_type: Type of browser to launch (from pytest option).
        headed_mode: Whether to run in headed mode (from pytest option).

    Yields:
        Playwright Browser instance.
    """
    logger.info(f"Launching {browser_type} browser (headed={headed_mode})")

    playwright = sync_playwright().start()

    # Select the appropriate browser launcher
    if browser_type == "firefox":
        browser = playwright.firefox.launch(headless=not headed_mode)
    elif browser_type == "webkit":
        browser = playwright.webkit.launch(headless=not headed_mode)
    else:  # chromium (default)
        # Add common launch args to reduce automation detection
        launch_args = [
            "--disable-blink-features=AutomationControlled",
            "--disable-infobars",
        ]
        browser = playwright.chromium.launch(
            headless=not headed_mode,
            args=launch_args,
        )

    logger.info(f"{browser_type} browser launched successfully")

    yield browser

    logger.info(f"Closing {browser_type} browser")
    browser.close()
    playwright.stop()


@pytest.fixture
def context(browser: Browser) -> Generator[BrowserContext, None, None]:
    """
    Test-scoped fixture providing a Playwright browser context.

    A new context is created for each test, allowing isolated browser
    state (cookies, storage, etc.) across tests.

    Args:
        browser: Browser instance from browser fixture.

    Yields:
        Playwright BrowserContext instance.
    """
    logger.info("Creating new browser context")
    # Use a realistic UA and viewport to reduce bot detection.
    try:
        context = browser.new_context(
            user_agent=DEFAULT_USER_AGENT,
            viewport={"width": 1366, "height": 768},
            locale="en-US",
        )
    except TypeError:
        # Some browser types may not accept these arguments in older Playwright
        context = browser.new_context()

    # Stealthy init script to override common automation fingerprint values
    stealth_script = """
    Object.defineProperty(navigator, 'webdriver', {get: () => false});
    Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']});
    Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4]});
    window.chrome = { runtime: {} };
    """
    try:
        context.add_init_script(stealth_script)
    except Exception:
        logger.debug("Could not add stealth init script to context")
    yield context
    logger.info("Closing browser context")
    context.close()


@pytest.fixture
def page(context: BrowserContext) -> Generator[Page, None, None]:
    """
    Test-scoped fixture providing a Playwright page object.

    A new page is created for each test within a fresh context.
    This is the primary fixture used by test functions.

    Args:
        context: BrowserContext instance from context fixture.

    Yields:
        Playwright Page instance.
    """
    logger.info("Creating new page in context")
    page = context.new_page()
    yield page
    logger.info("Closing page")
    page.close()


@pytest.fixture
def output_dir() -> Path:
    """
    Provide the output directory path for CSV files.

    Returns:
        Path object pointing to the output directory.
    """
    return Path(__file__).parent / "output"
