# Plan of Action: Nasdaq Stock Price Dataset Builder

This plan outlines the design and steps used to build a historical stock price dataset in Python, gathered from [Nasdaq's Historical Quotes](https://www.nasdaq.com/market-activity/quotes/historical).

---

## 1. Analysis of Nasdaq's Data Retrieval
When a user visits the Nasdaq Historical Quotes page, the webpage dynamically loads historical data by making a background HTTP GET request to Nasdaq's internal API:
* **Endpoint:** `https://api.nasdaq.com/api/quote/{symbol}/historical`
* **Query Parameters:**
  * `assetclass`: `stocks`
  * `fromdate`: Start date (format: `YYYY-MM-DD`)
  * `todate`: End date (format: `YYYY-MM-DD`)
  * `limit`: Number of rows to return (e.g., `99999` to get all available history)
* **Response Format:** JSON containing a list of records with keys: `date`, `close`, `volume`, `open`, `high`, `low`.

---

## 2. Selected Approach: Direct API Requests (Approach A)
We use the `requests` library to query `api.nasdaq.com` directly.
* **How it works:** Mimic a modern browser request using custom headers (e.g., `User-Agent`, `Accept`, `Referer`, `Origin`).
* **Pros:**
  * Fast and lightweight.
  * Directly returns structured JSON.
  * No external browser automation dependencies.
* **Cons:**
  * Nasdaq uses anti-bot protection. If they block or rate-limit our IP, requests will fail with `403 Forbidden` or `429 Too Many Requests`. This is mitigated via connection retries and a politeness delay.

---

## 3. Implementation Workflow

### Step 1: Endpoint Prototyping
We verified via test scripts that Nasdaq's internal API permits direct requests with standard browser headers, and verified that the API has a maximum history depth of **10 years**.

### Step 2: Code Architecture
We built a modular pipeline in `/workspaces/stocks` comprising:
1. **`nasdaq_client.py`**: A clean API client/scraper class that fetches raw JSON for a given ticker and date range, incorporating retries, timeouts, and delays.
2. **`data_parser.py`**: Standardizes the scraped data (cleans currency symbols and commas, parses dates, casts numbers to floats/integers, and sorts chronologically).
3. **`dataset_builder.py`**: A CLI script that processes single or multiple tickers, implements rate-limiting, and writes outputs to disk.

### Step 3: Data Storage & Format
The utility supports four storage options:
* **CSV Files:** Individual files per ticker (or merged into one using `--combine`).
* **JSON Files:** Raw records saved as JSON.
* **Parquet Files:** Columnar files optimized for analytical databases or pandas dataframes.
* **SQLite Database:** A single relational database file using compound primary keys `(symbol, date)` to allow incremental upserts without creating duplicates.
