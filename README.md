## Overview

This project automates the extraction of market data from the EPEX Spot continuous market results page. The automation:

- Navigates to the EPEX market results page
- Waits reliably for dynamic table content to load
- Extracts market data columns: **Low**, **High**, **Last**, and **Weight Avg**
- Validates page structure and data integrity
- Exports results to CSV with proper formatting
- Provides comprehensive logging and error handling

### Target Page

```
https://www.epexspot.com/en/market-results?market_area=GB&auction=&delivery_date=2026-08-14&underlying_year=&modality=Continuous&sub_modality=&technology=&data_mode=table&period=&production_period=&product=30
```

---

## Architecture

```
project/
│
├── pages/
│   ├── __init__.py
│   └── epex_market_page.py          # Page Object Model
│
├── utils/
│   ├── __init__.py
│   └── csv_writer.py                # CSV utility
│
├── tests/
│   ├── __init__.py
│   └── test_epex_market.py          # Pytest tests
│
├── output/                          # CSV output directory
│   └── epex_market_results.csv      # Generated CSV file
│
├── conftest.py                      # Pytest fixtures & configuration
├── requirements.txt                 # Python dependencies
├── README.md                        # This file
└── .gitignore                       # Git ignore file (optional)
```

---

## Key Features

### Page Object Model (POM)
- **`EpexMarketPage`** class encapsulates all page interactions
- Robust methods: `navigate()`, `wait_for_market_table()`, `get_table_headers()`, `get_market_data()`
- Meaningful custom exceptions for error handling

### Locator Strategy
- Uses Playwright's **semantic locators** (`get_by_role()`, `role` selectors)
- Prefers table semantics: `table`, `thead`, `tbody`, `columnheader`, `cell`
- **Header matching**: Case-insensitive, whitespace-normalized
- **Column detection**: Dynamic, based on header names rather than fixed indexes
- Avoids brittle XPath and generated CSS classes

### Error Handling
- Custom exceptions with clear error messages:
  - `MissingTableError`: Table not found on page
  - `MissingColumnError`: Required column missing from headers
  - `NoDataRowsError`: No valid data rows extracted
  - `CSVWriteError`: CSV file writing failures
- Meaningful logging at each step
- Graceful failure with actionable error messages

### CSV Export
- **Reusable `CSVWriter` utility**
- UTF-8 encoding with proper `newline=""` handling
- Automatic output directory creation
- Fieldnames derived from data or explicitly provided
- File verification and reading capabilities

### Dynamic Content Handling
- **Explicit waits** for table load (no arbitrary `time.sleep()`)
- Playwright's auto-waiting for element visibility
- Proper timeout configuration (30s navigation, 10s table load)
- Row validation to skip empty/dash-only rows

### Test Organization
- **Pytest fixtures** in `conftest.py`:
  - `browser`: Session-scoped, configured via CLI options
  - `context`: Test-scoped, fresh for each test
  - `page`: Test-scoped, new page per test
  - `output_dir`: Output directory for CSV files
- **CLI options**:
  - `--browser` (chromium, firefox, webkit)
  - `--headed` (for debugging)
- **Individual tests**:
  - End-to-end test (complete workflow)
  - Component tests (page load, table detection, etc.)

### Code Quality
- **PEP 8 compliant**
- **Type hints** throughout
- **Docstrings** for all public classes and methods
- **Single-responsibility functions**
- **No code duplication**
- **Logging at appropriate levels** (INFO for major steps, DEBUG for details)

---

## Setup

### Prerequisites
- Python 3.8 or higher
- pip package manager

### Installation

#### 1. Clone/Navigate to Project Directory
```bash
cd brady_Practical_task
```

#### 2. Create Virtual Environment (Recommended)
```bash
python -m venv venv
```

**On Windows:**
```bash
venv\Scripts\activate
```

**On macOS/Linux:**
```bash
source venv/bin/activate
```

#### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

#### 4. Install Playwright Browsers
```bash
playwright install
```

**To install only specific browsers:**
```bash
playwright install chromium
playwright install firefox
playwright install webkit
```

---

## Usage

### Running the Main Test

**Default (headless, Chromium):**
```bash
pytest tests/test_epex_market.py::TestEpexMarketResults::test_epex_market_results -v
```

**With Firefox:**
```bash
pytest tests/test_epex_market.py::TestEpexMarketResults::test_epex_market_results -v --browser firefox
```

**With WebKit:**
```bash
pytest tests/test_epex_market.py::TestEpexMarketResults::test_epex_market_results -v --browser webkit
```

**In headed mode (for debugging):**
```bash
pytest tests/test_epex_market.py::TestEpexMarketResults::test_epex_market_results -v --headed
```

### Running All Tests

```bash
pytest tests/ -v
```

### Running Specific Test

```bash
pytest tests/test_epex_market.py::TestEpexMarketResults::test_table_headers_extractable -v
```

### Running with Detailed Logging

```bash
pytest tests/test_epex_market.py -v -s
```

The `-s` flag shows all print statements and logging output.

### View Generated CSV

After successful test execution, the CSV file will be located at:
```
output/epex_market_results.csv
```

**Example CSV content:**
```csv
Low,High,Last,Weight Avg
134.90,193.98,181.00,158.24
136.22,157.64,152.00,146.09
124.70,155.73,148.00,140.57
130.81,157.00,155.01,140.64
128.92,171.80,167.33,149.39
127.77,159.00,148.00,143.72
```
