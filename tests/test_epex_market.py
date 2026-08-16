"""
Pytest tests for EPEX Spot Market Results scraping.

Tests the complete automation flow: navigation, table detection, data extraction,
validation, and CSV export for EPEX market results.
"""

import logging
import pytest
from pathlib import Path
from playwright.sync_api import Page

from pages.epex_market_page import (
    EpexMarketPage,
    MissingTableError,
    MissingColumnError,
    NoDataRowsError,
)
from utils.csv_writer import CSVWriter, CSVWriteError

logger = logging.getLogger(__name__)


class TestEpexMarketResults:
    """Test suite for EPEX Market Results automation."""

    # Test data constants
    EPEX_URL = "https://www.epexspot.com/en/market-results?market_area=GB&auction=&delivery_date=2026-08-14&underlying_year=&modality=Continuous&sub_modality=&technology=&data_mode=table&period=&production_period=&product=30"
    REQUIRED_COLUMNS = ["Low", "High", "Last", "Weight Avg"]
    CSV_OUTPUT_FILENAME = "epex_market_results.csv"

    def test_epex_market_results(self, page: Page, output_dir: Path) -> None:
        """
        End-to-end test for EPEX market results scraping.

        This test covers the complete automation workflow:
        1. Navigate to the EPEX market results page
        2. Wait for table to load
        3. Extract market data from the table
        4. Validate data structure and content
        5. Write data to CSV file
        6. Verify CSV file creation and content

        Args:
            page: Playwright page fixture.
            output_dir: Output directory path fixture.

        Raises:
            AssertionError: If any validation or assertion fails.
        """
        logger.info("=" * 80)
        logger.info("Starting EPEX Market Results Test")
        logger.info("=" * 80)

        # Step 1: Initialize the page object
        market_page = EpexMarketPage(page)
        logger.info("Step 1: Page Object initialized")

        # Step 2: Navigate to the EPEX market results page
        logger.info("Step 2: Navigating to EPEX market results page")
        market_page.navigate(self.EPEX_URL)
        logger.info("✓ Navigation successful")

        # Step 3: Wait for the market results table to load
        logger.info("Step 3: Waiting for market table to load")
        try:
            market_page.wait_for_market_table()
            logger.info("✓ Market table loaded successfully")
        except MissingTableError as e:
            pytest.fail(f"Failed to load market table: {e}")

        # Step 4: Verify page loaded successfully
        logger.info("Step 4: Verifying page state")
        assert page.title, "Page should have a title"
        logger.info(f"✓ Page title: {page.title}")

        # Step 5: Extract and validate table headers
        logger.info("Step 5: Extracting table headers")
        try:
            headers = market_page.get_table_headers()
            assert headers, "Headers should not be empty"
            logger.info(f"✓ Headers extracted: {headers}")
        except MissingTableError as e:
            pytest.fail(f"Failed to extract headers: {e}")

        # Step 6: Validate required columns exist
        logger.info("Step 6: Validating required columns")
        try:
            column_index_map = market_page.validate_required_columns(headers)
            assert len(column_index_map) == len(self.REQUIRED_COLUMNS), (
                f"Expected {len(self.REQUIRED_COLUMNS)} required columns, "
                f"found {len(column_index_map)}"
            )
            logger.info(f"✓ All required columns found: {list(column_index_map.keys())}")
        except MissingColumnError as e:
            pytest.fail(f"Missing required column: {e}")

        # Step 7: Extract market data
        logger.info("Step 7: Extracting market data from table")
        try:
            market_data = market_page.get_market_data()
            assert market_data, "Market data should not be empty"
            logger.info(f"✓ Extracted {len(market_data)} data rows")
        except NoDataRowsError as e:
            pytest.fail(f"Failed to extract market data: {e}")

        # Step 8: Validate market data structure
        logger.info("Step 8: Validating market data structure")
        assert isinstance(market_data, list), "Market data should be a list"
        assert len(market_data) > 0, "At least one data row should be extracted"
        logger.info(f"✓ Market data contains {len(market_data)} rows")

        # Validate first row structure
        first_row = market_data[0]
        assert isinstance(first_row, dict), "Each row should be a dictionary"
        logger.info(f"✓ First row structure is valid: {first_row}")

        # Step 9: Validate all required columns exist in data
        logger.info("Step 9: Validating required columns in extracted data")
        for row in market_data:
            for required_col in self.REQUIRED_COLUMNS:
                assert required_col in row, (
                    f"Required column '{required_col}' missing from data row"
                )
                assert row[required_col], (
                    f"Required column '{required_col}' has empty value in row"
                )
        logger.info(f"✓ All rows contain valid values for required columns")

        # Step 10: Write data to CSV
        logger.info("Step 10: Writing market data to CSV file")
        csv_writer = CSVWriter(output_dir=output_dir)
        try:
            csv_path = csv_writer.write_market_data(
                data=market_data,
                filename=self.CSV_OUTPUT_FILENAME,
                fieldnames=self.REQUIRED_COLUMNS,
            )
            logger.info(f"✓ CSV file written successfully: {csv_path}")
        except CSVWriteError as e:
            pytest.fail(f"Failed to write CSV file: {e}")

        # Step 11: Verify CSV file was created
        logger.info("Step 11: Verifying CSV file creation")
        try:
            csv_writer.verify_csv_file(csv_path)
            logger.info(f"✓ CSV file verified: {csv_path}")
        except FileNotFoundError as e:
            pytest.fail(f"CSV file verification failed: {e}")

        # Step 12: Verify CSV file content
        logger.info("Step 12: Verifying CSV file content")
        try:
            csv_data = csv_writer.read_csv_file(csv_path)
            assert csv_data, "CSV file should contain at least one row"
            logger.info(f"✓ CSV file contains {len(csv_data)} data rows")

            # Verify headers in CSV match required columns
            if csv_data:
                csv_row = csv_data[0]
                for required_col in self.REQUIRED_COLUMNS:
                    assert required_col in csv_row, (
                        f"Required column '{required_col}' missing from CSV"
                    )
                logger.info(f"✓ CSV headers match expected columns: {self.REQUIRED_COLUMNS}")

        except Exception as e:
            pytest.fail(f"CSV file content verification failed: {e}")

        # Final validation
        logger.info("Step 13: Final validation")
        assert csv_path.exists(), "CSV file should exist"
        assert csv_path.stat().st_size > 0, "CSV file should not be empty"
        logger.info(f"✓ CSV file size: {csv_path.stat().st_size} bytes")

        logger.info("=" * 80)
        logger.info("✓ ALL TESTS PASSED SUCCESSFULLY")
        logger.info("=" * 80)

    def test_page_loads_successfully(self, page: Page) -> None:
        """
        Test that the EPEX market results page loads successfully.

        This is a quick smoke test to verify basic page loading.

        Args:
            page: Playwright page fixture.
        """
        logger.info("Running smoke test: Page loads successfully")
        market_page = EpexMarketPage(page)
        market_page.navigate(self.EPEX_URL)
        assert page.title, "Page should have a title"
        logger.info(f"✓ Page loaded: {page.title}")

    def test_table_exists_on_page(self, page: Page) -> None:
        """
        Test that the market results table exists on the page.

        This test focuses on table detection and presence.

        Args:
            page: Playwright page fixture.
        """
        logger.info("Running test: Market results table exists")
        market_page = EpexMarketPage(page)
        market_page.navigate(self.EPEX_URL)

        try:
            market_page.wait_for_market_table()
            logger.info("✓ Market results table found")
        except MissingTableError as e:
            pytest.fail(f"Market results table not found: {e}")

    def test_table_headers_extractable(self, page: Page) -> None:
        """
        Test that table headers can be extracted successfully.

        This test verifies header extraction capability.

        Args:
            page: Playwright page fixture.
        """
        logger.info("Running test: Table headers are extractable")
        market_page = EpexMarketPage(page)
        market_page.navigate(self.EPEX_URL)
        market_page.wait_for_market_table()

        headers = market_page.get_table_headers()
        assert headers, "Headers should be extracted"
        assert len(headers) > 0, "Should have at least one header"
        logger.info(f"✓ Headers extracted: {headers}")

    def test_required_columns_exist(self, page: Page) -> None:
        """
        Test that all required columns exist in the table.

        This test ensures Low, High, Last, and Weight Avg columns are present.

        Args:
            page: Playwright page fixture.
        """
        logger.info("Running test: Required columns exist in table")
        market_page = EpexMarketPage(page)
        market_page.navigate(self.EPEX_URL)
        market_page.wait_for_market_table()

        headers = market_page.get_table_headers()

        try:
            column_map = market_page.validate_required_columns(headers)
            assert len(column_map) == len(self.REQUIRED_COLUMNS), (
                f"Expected {len(self.REQUIRED_COLUMNS)} columns, found {len(column_map)}"
            )
            logger.info(f"✓ All required columns found: {list(column_map.keys())}")
        except MissingColumnError as e:
            pytest.fail(f"Required column not found: {e}")

    def test_data_extraction_returns_valid_rows(self, page: Page) -> None:
        """
        Test that data extraction returns at least one valid row.

        This test verifies the data extraction functionality.

        Args:
            page: Playwright page fixture.
        """
        logger.info("Running test: Data extraction returns valid rows")
        market_page = EpexMarketPage(page)
        market_page.navigate(self.EPEX_URL)
        market_page.wait_for_market_table()

        try:
            market_data = market_page.get_market_data()
            assert market_data, "Should extract at least one row"
            assert len(market_data) > 0, "Data should not be empty"
            logger.info(f"✓ Extracted {len(market_data)} valid data rows")
        except NoDataRowsError as e:
            pytest.fail(f"Failed to extract data rows: {e}")

    def test_csv_file_creation(self, page: Page, output_dir: Path) -> None:
        """
        Test that CSV file is created successfully.

        This test verifies CSV file creation and basic structure.

        Args:
            page: Playwright page fixture.
            output_dir: Output directory path fixture.
        """
        logger.info("Running test: CSV file creation")
        market_page = EpexMarketPage(page)
        market_page.navigate(self.EPEX_URL)
        market_page.wait_for_market_table()

        market_data = market_page.get_market_data()
        csv_writer = CSVWriter(output_dir=output_dir)

        try:
            csv_path = csv_writer.write_market_data(
                data=market_data,
                filename="test_output.csv",
                fieldnames=self.REQUIRED_COLUMNS,
            )
            assert csv_path.exists(), "CSV file should be created"
            logger.info(f"✓ CSV file created: {csv_path}")
        except CSVWriteError as e:
            pytest.fail(f"CSV file creation failed: {e}")
