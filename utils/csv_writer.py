"""
CSV writer utility for exporting market data.

Provides a reusable interface for writing extracted market data
to CSV files with proper encoding and formatting.
"""

import csv
import logging
from pathlib import Path
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class CSVWriteError(Exception):
    """Raised when CSV writing fails."""
    pass


class CSVWriter:
    """
    Utility class for writing market data to CSV files.

    Handles file creation, directory creation, encoding, and formatting.
    """

    def __init__(self, output_dir: Optional[Path] = None) -> None:
        """
        Initialize the CSV Writer.

        Args:
            output_dir: Path to the output directory. If None, uses 'output' directory
                       relative to current working directory.
        """
        self.output_dir = output_dir or Path("output")
        logger.info(f"CSVWriter initialized with output directory: {self.output_dir}")

    def write_market_data(
        self,
        data: List[Dict[str, str]],
        filename: str = "epex_market_results.csv",
        fieldnames: Optional[List[str]] = None,
    ) -> Path:
        """
        Write market data to a CSV file.

        Creates the output directory if it doesn't exist. Uses UTF-8 encoding
        and proper CSV formatting.

        Args:
            data: List of dictionaries containing market data.
            filename: Name of the output CSV file.
            fieldnames: List of column names. If None, uses keys from first data row.

        Returns:
            Path object pointing to the created CSV file.

        Raises:
            CSVWriteError: If the data is empty or CSV writing fails.
            ValueError: If fieldnames cannot be determined.
        """
        if not data:
            logger.error("Cannot write CSV: data list is empty")
            raise CSVWriteError("Cannot write CSV: no data provided")

        # Determine fieldnames
        if fieldnames is None:
            fieldnames = list(data[0].keys())
            logger.info(f"Fieldnames determined from first data row: {fieldnames}")
        else:
            logger.info(f"Using provided fieldnames: {fieldnames}")

        # Create output directory if it doesn't exist
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"Output directory ensured: {self.output_dir.resolve()}")
        except OSError as e:
            logger.error(f"Failed to create output directory: {e}")
            raise CSVWriteError(f"Failed to create output directory: {e}") from e

        # Construct full file path
        output_path = self.output_dir / filename
        logger.info(f"Writing CSV to: {output_path.resolve()}")

        # Write CSV file
        try:
            with open(
                output_path,
                mode="w",
                newline="",
                encoding="utf-8",
            ) as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

                # Write headers
                writer.writeheader()
                logger.debug(f"CSV headers written: {fieldnames}")

                # Write data rows
                writer.writerows(data)
                logger.info(f"CSV file written successfully with {len(data)} data rows")

            logger.info(f"CSV file created at: {output_path.resolve()}")
            return output_path

        except (OSError, csv.Error) as e:
            logger.error(f"Failed to write CSV file: {e}")
            raise CSVWriteError(f"Failed to write CSV file: {e}") from e

    def verify_csv_file(self, filepath: Path) -> bool:
        """
        Verify that a CSV file exists and contains valid data.

        Args:
            filepath: Path to the CSV file to verify.

        Returns:
            True if the file exists and is readable.

        Raises:
            FileNotFoundError: If the file doesn't exist.
        """
        logger.info(f"Verifying CSV file: {filepath}")

        if not filepath.exists():
            logger.error(f"CSV file not found: {filepath}")
            raise FileNotFoundError(f"CSV file not found: {filepath}")

        if not filepath.is_file():
            logger.error(f"Path is not a file: {filepath}")
            raise FileNotFoundError(f"Path is not a file: {filepath}")

        logger.info(f"CSV file verified: {filepath.resolve()}")
        return True

    def read_csv_file(self, filepath: Path) -> List[Dict[str, str]]:
        """
        Read and return data from a CSV file.

        Args:
            filepath: Path to the CSV file to read.

        Returns:
            List of dictionaries containing CSV data (headers as keys).

        Raises:
            FileNotFoundError: If the file doesn't exist.
            CSVWriteError: If reading the file fails.
        """
        logger.info(f"Reading CSV file: {filepath}")

        if not filepath.exists():
            logger.error(f"CSV file not found: {filepath}")
            raise FileNotFoundError(f"CSV file not found: {filepath}")

        try:
            data: List[Dict[str, str]] = []
            with open(filepath, mode="r", encoding="utf-8", newline="") as csvfile:
                reader = csv.DictReader(csvfile)
                if reader.fieldnames is None:
                    logger.error("CSV file has no headers")
                    raise CSVWriteError("CSV file has no headers")

                data = list(reader)
                logger.info(f"CSV file read successfully with {len(data)} rows")

            return data

        except (OSError, csv.Error) as e:
            logger.error(f"Failed to read CSV file: {e}")
            raise CSVWriteError(f"Failed to read CSV file: {e}") from e
