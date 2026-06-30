# Nasdaq Historical Quotes Dataset Builder

This is a professional Python utility to scrape and compile a clean historical stock price dataset using Nasdaq's public historical quotes API.

## Features
- **Fast and Lightweight:** Fetches clean JSON data directly from Nasdaq's API endpoints using Python `requests` with standard web headers.
- **Polite & Rate-limit Resistant:** Automatically uses requests HTTP adapters to handle transient errors, incorporates exponential backoff retries, and enforces a custom delay between symbols to prevent IP bans.
- **Data Normalization:** Converts values into clean numeric types (strips currency symbols and commas), formats dates to standard ISO `YYYY-MM-DD` format, and sorts the data chronologically (oldest to newest).
- **Multiple Output Formats:**
  - **CSV** (individual ticker files or a single combined file using `--combine`)
  - **JSON** (normalized records)
  - **Parquet** (ideal for pandas and large-scale data storage)
  - **SQLite Database** (merges data directly into a SQL database table with a compound primary key on `(symbol, date)` to handle duplicates and support updates)

---

## Installation

Ensure you have Python 3.8+ installed. Install dependencies using:

```bash
pip install -r requirements.txt
```

---

## Command Line Usage

Run the main runner script from the `src/` directory:

```bash
python3 src/dataset_builder.py [options]
```

### Options

| Flag | Argument | Description | Default |
|:---|:---|:---|:---|
| `-t`, `--tickers` | `T1,T2,...` | Comma-separated list of stock tickers to download. | `AAPL,MSFT,GOOGL,AMZN,TSLA` |
| `-f`, `--tickers-file` | `filepath` | Path to a text file containing tickers (one ticker per line). | None |
| `-s`, `--start-date` | `YYYY-MM-DD` | Start date for quotes. (Nasdaq API limit is 10 years). | 10 years ago |
| `-e`, `--end-date` | `YYYY-MM-DD` | End date for quotes. | Today |
| `-o`, `--output-dir` | `dirpath` | Directory to save downloaded files. | `./data` |
| `--format` | `csv`, `json`, `parquet`, `sqlite` | The file format of the dataset. | `csv` |
| `--db-name` | `filename.db` | Filename of the SQLite database (when using `--format sqlite`). | `nasdaq_stocks.db` |
| `--combine` | *(flag)* | Combines all tickers into a single `combined_dataset` file (CSV/Parquet). | `False` |
| `--delay` | `float` | Sleep duration in seconds between ticker queries. | `1.5` |

---

## Codebase Architecture

The project consists of three core Python modules:

1. **[src/nasdaq_client.py](file:///workspaces/stocks/src/nasdaq_client.py)**: Contains the `NasdaqClient` class, which handles HTTP requests, session management, request retries, custom headers (to bypass simple bot checks), and the politeness delay.
2. **[src/data_parser.py](file:///workspaces/stocks/src/data_parser.py)**: Contains the `NasdaqDataParser` class, which sanitizes text data (removes `$`, commas), normalizes date strings, and converts the parsed arrays into structured pandas DataFrames.
3. **[src/dataset_builder.py](file:///workspaces/stocks/src/dataset_builder.py)**: The command-line interface entry point. It manages arguments, calculates defaults, orchestrates downloads, and exports data to files or a SQLite database.

---

## Examples

### 1. Download specific tickers as individual CSVs (default)
```bash
python3 src/dataset_builder.py --tickers AAPL,NVDA,MSFT --start-date 2023-01-01
```

### 2. Download tickers from a text file, combine into a single Parquet file
Create a text file `symbols.txt`:
```text
AAPL
MSFT
AMZN
TSLA
```
Run the command:
```bash
python3 src/dataset_builder.py --tickers-file symbols.txt --format parquet --combine
```

### 3. Maintain a local SQLite database of stock data
```bash
python3 src/dataset_builder.py --tickers AAPL,MSFT,GOOGL --format sqlite --db-name stocks_archive.db
```
Running this multiple times will update existing rows and add new rows without creating duplicate entries.
