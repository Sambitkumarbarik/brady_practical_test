"""
Page Object Model for EPEX Spot Market Results page.

Handles navigation, table detection, header extraction, and market data retrieval
from the EPEX Spot continuous market results page.
"""

import logging
import re
from typing import List, Dict
from pathlib import Path
import datetime
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError

logger = logging.getLogger(__name__)


class MissingTableError(Exception):
    """Raised when the market results table is not found on the page."""
    pass


class MissingColumnError(Exception):
    """Raised when a required column is not found in the table headers."""
    pass


class NoDataRowsError(Exception):
    """Raised when no valid data rows are extracted from the table."""
    pass


class EpexMarketPage:
    """
    Page Object for EPEX Spot Market Results.

    Encapsulates all interactions with the EPEX market results table,
    including navigation, header detection, and data extraction.
    """

    # URL for market results
    BASE_URL = "https://www.epexspot.com/en/market-results"

    # Playwright locator strategies
    TABLE_LOCATOR = "table"
    TABLE_HEADER_SELECTOR = "thead >> tr >> columnheader"
    TABLE_BODY_ROWS_SELECTOR = "tbody >> tr"

    # Required columns to extract
    REQUIRED_COLUMNS = ["Low", "High", "Last", "Weight Avg"]

    # Timeout constants (milliseconds)
    NAVIGATION_TIMEOUT = 30000
    TABLE_LOAD_TIMEOUT = 30000

    def __init__(self, page: Page) -> None:
        """
        Initialize the EPEX Market Page Object.

        Args:
            page: Playwright Page object for browser interaction.
        """
        self.page = page
        logger.info("EpexMarketPage initialized")

    def navigate(self, url: str) -> None:
        """
        Navigate to the specified URL.

        Args:
            url: The full URL to navigate to.

        Raises:
            PlaywrightTimeoutError: If navigation times out.
        """
        logger.info(f"Navigating to URL: {url}")
        # Use networkidle to wait for background network activity to settle
        self.page.goto(url, wait_until="networkidle", timeout=self.NAVIGATION_TIMEOUT)
        logger.info("Page navigation completed")

    def wait_for_market_table(self) -> None:
        """
        Wait for the market results table to be visible and ready.

        This method waits for the table element to be present in the DOM
        and ensures it's visible before proceeding.

        Raises:
            MissingTableError: If the table is not found within the timeout period.
        """
        logger.info("Waiting for market results table to load...")

        # Try a sequence of selectors to robustly detect the populated table
        selectors_to_try = [
            'table:has-text("Low")',
            'main table:has-text("Low")',
            "table thead th",
            "table thead",
            "table tbody tr td",
            "table",
        ]

        # Try each selector once; if none match, attempt consent handling then retry
        for sel in selectors_to_try:
            try:
                logger.debug(f"Waiting for selector: {sel}")
                self.page.wait_for_selector(sel, timeout=int(self.TABLE_LOAD_TIMEOUT / 3))
                logger.info(f"Market results table detected via selector: {sel}")
                return
            except PlaywrightTimeoutError:
                logger.debug(f"Selector not found within short timeout: {sel}")

        logger.debug("Initial selectors failed; attempting cookie/consent handling and extended retry")

        # Attempt to handle cookie/consent dialogs which may block the page
        try:
            self._handle_cookie_consent()
        except Exception:
            logger.debug("Cookie/consent handler raised an exception; continuing to retry table detection")

        # Retry all selectors with extended timeout
        for sel in selectors_to_try:
            try:
                logger.debug(f"Retrying selector with extended timeout: {sel}")
                self.page.wait_for_selector(sel, timeout=int(self.TABLE_LOAD_TIMEOUT / 2))
                logger.info(f"Market results table detected via selector on retry: {sel}")
                return
            except PlaywrightTimeoutError:
                logger.debug(f"Retry selector not found: {sel}")

        logger.error("Market results table not found after retries and consent handling")

        # Try locating by ARIA role (some pages use semantic roles)
        try:
            logger.debug("Trying get_by_role('table') on main page")
            table_by_role = self.page.get_by_role("table")
            if table_by_role.count() > 0:
                logger.info("Market results table detected via role=table on main page")
                return
        except Exception:
            logger.debug("get_by_role('table') not found on main page or failed")

        # As a last resort, check inside iframes (some sites embed tables)
        try:
            for fr in self.page.frames:
                try:
                    for sel in selectors_to_try:
                        logger.debug(f"Checking frame {fr.name} for selector: {sel}")
                        fr.wait_for_selector(sel, timeout=int(self.TABLE_LOAD_TIMEOUT / 3))
                        logger.info(f"Market results table detected in frame '{fr.name}' via selector: {sel}")
                        return
                except PlaywrightTimeoutError:
                    continue
        except Exception:
            logger.debug("Error while scanning frames for table")
        # Dump diagnostics (screenshot + html) to help debugging
        try:
            self._dump_diagnostics("missing_table")
        except Exception:
            logger.debug("Failed to write diagnostics")

        raise MissingTableError("Market results table not found on the page")

    def _handle_cookie_consent(self) -> None:
        """
        Attempt to dismiss common cookie/consent dialogs that can block interaction.

        This method tries several common button texts and selectors. It is resilient
        to the absence of a consent dialog and will not raise if nothing is found.
        """
        logger.info("Attempting to handle cookie/consent dialog if present")

        # Common selectors/texts used by cookie banners
        consent_selectors = [
            "button:has-text(\"Accept all\")",
            "button:has-text(\"Accept\")",
            "button:has-text(\"I accept\")",
            "button:has-text(\"Agree\")",
            "button:has-text(\"Allow all\")",
            "text=Accept all cookies",
            "text=Accept cookies",
            "text=I agree",
        ]

        for sel in consent_selectors:
            try:
                locator = self.page.locator(sel)
                if locator.count() > 0:
                    # Try to click the first visible one
                    for i in range(locator.count()):
                        btn = locator.nth(i)
                        try:
                            if btn.is_visible():
                                logger.info(f"Clicking consent button with selector: {sel}")
                                btn.click(timeout=3000)
                                # Small wait for UI to settle
                                self.page.wait_for_timeout(500)
                                return
                        except Exception:
                            logger.debug(f"Consent button found but click failed for selector: {sel}")
            except Exception:
                # Ignore issues while probing selectors
                logger.debug(f"Error while probing consent selector: {sel}")

        logger.info("No cookie/consent dialog detected or handled")

    def get_table_headers(self) -> List[str]:
        """
        Extract and return the column headers from the market results table.

        Headers are normalized by stripping whitespace and collapsing repeated spaces.

        Returns:
            List of normalized header text values.

        Raises:
            MissingTableError: If the table is not found.
        """
        logger.info("Extracting table headers...")

        # Find the table first using a robust anchor (Low header text)
        table_locator = None
        try:
            table_locator = self.page.locator('table:has-text("Low")').first
            table_locator.wait_for(timeout=int(self.TABLE_LOAD_TIMEOUT / 2))
            logger.info('Table located via table:has-text("Low")')
        except Exception:
            logger.debug("table:has-text('Low') not present on main page; falling back to generic locator")
            try:
                table_locator = self.page.locator(self.TABLE_LOCATOR).first
                table_locator.wait_for(timeout=int(self.TABLE_LOAD_TIMEOUT / 2))
            except PlaywrightTimeoutError:
                logger.debug("Table element not present when extracting headers (generic)")

        # Try multiple header selectors inside the table for robustness
        header_selectors = [
            "thead >> tr >> columnheader",
            "thead >> tr >> th",
            "thead >> tr >> [role=columnheader]",
            "thead >> tr",
        ]

        headers: List[str] = []
        for sel in header_selectors:
            try:
                locator = table_locator.locator(sel)
                # If selector points to the whole row, get child header cells
                elements = locator.all()
                if not elements and sel == "thead >> tr":
                    elements = table_locator.locator("thead >> tr >> th, thead >> tr >> columnheader").all()

                if elements:
                    for element in elements:
                        text = element.text_content() or ""
                        normalized_text = " ".join(text.split())
                        if normalized_text:
                            headers.append(normalized_text)
                            logger.debug(f"Header extracted ({sel}): '{normalized_text}'")
                    if headers:
                        logger.info(f"Total headers found using selector '{sel}': {len(headers)}")
                        logger.info(f"Headers: {headers}")
                        return headers
            except Exception:
                logger.debug(f"Header selector failed or returned no elements: {sel}")

        # Fallback: try to extract headers from the first tbody row (some tables lack thead)
        try:
            first_row = table_locator.locator("tbody >> tr").first
            cells = first_row.locator("td, th").all()
            for cell in cells:
                text = cell.text_content() or ""
                normalized_text = " ".join(text.split())
                if normalized_text:
                    headers.append(normalized_text)
            if headers:
                logger.info(f"Headers extracted from first tbody row: {headers}")
                return headers
        except Exception:
            logger.debug("Fallback header extraction from tbody failed")

        logger.error("No table headers found")
        try:
            self._dump_diagnostics("no_headers")
        except Exception:
            logger.debug("Failed to write diagnostics for no_headers")
        raise MissingTableError("No table headers found in the market results table")

    def _dump_diagnostics(self, label: str) -> None:
        """
        Save a screenshot and page HTML to `output/diagnostics/` with a timestamped filename.
        """
        out_dir = Path("output") / "diagnostics"
        out_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
        screenshot_path = out_dir / f"{ts}.{label}.png"
        html_path = out_dir / f"{ts}.{label}.html"
        try:
            # screenshot may fail in some contexts; ignore if it does
            self.page.screenshot(path=str(screenshot_path), full_page=True)
        except Exception:
            logger.debug("Screenshot capture failed")
        try:
            content = self.page.content()
            html_path.write_text(content, encoding="utf-8")
        except Exception:
            logger.debug("Page content capture failed")

    def validate_required_columns(self, headers: List[str]) -> Dict[str, int]:
        """
        Validate that all required columns exist in the headers.

        Performs case-insensitive and whitespace-normalized matching.

        Args:
            headers: List of header text values.

        Returns:
            Dictionary mapping normalized column names to their column indexes.

        Raises:
            MissingColumnError: If any required column is not found.
        """
        logger.info("Validating required columns...")

        # Create a mapping of normalized headers (alphanumeric, lowercase) to original index
        header_index_map: Dict[str, int] = {}
        for idx, header in enumerate(headers):
            # remove punctuation and units, keep letters/numbers/spaces
            normalized = re.sub(r'[^a-z0-9 ]+', '', header.lower()).strip()
            header_index_map[normalized] = idx

        logger.debug(f"Header index map: {header_index_map}")

        # Check for required columns using substring matching on normalized forms
        column_index_map: Dict[str, int] = {}
        for required_col in self.REQUIRED_COLUMNS:
            normalized_required = re.sub(r'[^a-z0-9 ]+', '', required_col.lower()).strip()
            found = False
            for hdr_norm, idx in header_index_map.items():
                if normalized_required in hdr_norm or hdr_norm in normalized_required:
                    column_index_map[required_col] = idx
                    logger.info(f"Found required column '{required_col}' at index {idx} (matched '{hdr_norm}')")
                    found = True
                    break
            if not found:
                logger.error(f"Required column '{required_col}' not found in headers: {headers}")
                raise MissingColumnError(f"Required column '{required_col}' not found in table")

        return column_index_map

    def get_market_data(self) -> List[Dict[str, str]]:
        """
        Extract all valid market data rows from the table.

        Skips rows that contain only dashes or empty values. Returns data
        structured as a list of dictionaries mapping column names to values.

        Returns:
            List of dictionaries containing market data for each row.

        Raises:
            NoDataRowsError: If no valid data rows are found.
        """
        logger.info("Extracting market data from table...")

        # Get headers and validate required columns
        headers = self.get_table_headers()
        column_index_map = self.validate_required_columns(headers)

        # Get all data rows from table body
        row_elements = self.page.locator(self.TABLE_BODY_ROWS_SELECTOR).all()
        logger.info(f"Total rows found in table body: {len(row_elements)}")

        market_data: List[Dict[str, str]] = []

        for row_idx, row_element in enumerate(row_elements):
            # Get all cells in the row
            cells = row_element.locator("td").all()

            if not cells:
                logger.debug(f"Row {row_idx}: Skipping row with no cells")
                continue

            # Extract cell values
            cell_values = [cell.text_content() or "" for cell in cells]

            # Skip rows where all values are dashes or empty
            if all(val.strip() in ["-", ""] for val in cell_values):
                logger.debug(f"Row {row_idx}: Skipping empty/dash row")
                continue

            # Extract only the required columns
            try:
                row_data: Dict[str, str] = {}
                for col_name, col_index in column_index_map.items():
                    if col_index < len(cell_values):
                        value = cell_values[col_index].strip()
                        row_data[col_name] = value
                    else:
                        logger.warning(f"Row {row_idx}: Column index {col_index} out of range")
                        raise IndexError(f"Column index {col_index} exceeds cell count")

                # Validate that no required value is empty
                for col_name, value in row_data.items():
                    if not value:
                        logger.warning(f"Row {row_idx}: Required column '{col_name}' is empty, skipping row")
                        raise ValueError(f"Empty value for required column '{col_name}'")

                market_data.append(row_data)
                logger.debug(f"Row {row_idx}: Data extracted - {row_data}")

            except (IndexError, ValueError) as e:
                logger.debug(f"Row {row_idx}: Validation failed - {e}")
                continue

        if not market_data:
            logger.error("No valid data rows extracted from the table")
            raise NoDataRowsError("No valid market data rows found in the table")

        logger.info(f"Successfully extracted {len(market_data)} valid data rows")
        return market_data
