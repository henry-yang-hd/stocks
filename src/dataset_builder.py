import os
import argparse
import logging
import sqlite3
from datetime import datetime, timedelta
import pandas as pd
from nasdaq_client import NasdaqClient
from data_parser import NasdaqDataParser

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("dataset_builder.log")
    ]
)
logger = logging.getLogger("dataset_builder")

def get_default_start_date() -> str:
    """
    Returns a date exactly 10 years ago from today, formatted as YYYY-MM-DD.
    """
    today = datetime.now()
    try:
        ten_years_ago = today.replace(year=today.year - 10)
    except ValueError:
        # Handle leap day (Feb 29) if today is Feb 29 and 10 years ago wasn't a leap year
        ten_years_ago = today - timedelta(days=365.25 * 10)
    return ten_years_ago.strftime("%Y-%m-%d")

def save_to_sqlite(df: pd.DataFrame, db_path: str):
    """
    Saves the DataFrame to a SQLite database. Creates the table with a compound
    primary key (symbol, date) to prevent duplicates and support overwriting/updating.
    """
    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.cursor()
        # Create table with PRIMARY KEY constraint
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS historical_quotes (
                date TEXT,
                symbol TEXT,
                open REAL,
                high REAL,
                low REAL,
                close REAL,
                volume INTEGER,
                PRIMARY KEY (symbol, date)
            )
        """)
        conn.commit()
        
        # Prepare records for insertion
        records = df.to_dict(orient="records")
        if not records:
            return
            
        # Insert or Replace on conflict
        cursor.executemany("""
            INSERT OR REPLACE INTO historical_quotes (date, symbol, open, high, low, close, volume)
            VALUES (:date, :symbol, :open, :high, :low, :close, :volume)
        """, records)
        conn.commit()
        logger.info(f"Saved {len(records)} records for {df['symbol'].iloc[0]} to SQLite database: {db_path}")
    finally:
        conn.close()

def main():
    parser = argparse.ArgumentParser(
        description="Build a dataset of historical stock prices from Nasdaq."
    )
    
    # Tickers input
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "-t", "--tickers",
        type=str,
        help="Comma-separated list of stock tickers (e.g. 'AAPL,MSFT,TSLA')"
    )
    group.add_argument(
        "-f", "--tickers-file",
        type=str,
        help="Path to a text file containing one ticker per line"
    )
    
    # Date Range
    parser.add_argument(
        "-s", "--start-date",
        type=str,
        help="Start date in YYYY-MM-DD format (default: 10 years ago, which is Nasdaq's limit)"
    )
    parser.add_argument(
        "-e", "--end-date",
        type=str,
        default=datetime.now().strftime("%Y-%m-%d"),
        help="End date in YYYY-MM-DD format (default: today)"
    )
    
    # Output Settings
    parser.add_argument(
        "-o", "--output-dir",
        type=str,
        default="./data",
        help="Directory to save downloaded files (default: './data')"
    )
    parser.add_argument(
        "--format",
        type=str,
        choices=["csv", "json", "parquet", "sqlite"],
        default="csv",
        help="Storage format for the output dataset (default: 'csv')"
    )
    parser.add_argument(
        "--db-name",
        type=str,
        default="nasdaq_stocks.db",
        help="Filename of the SQLite database (only used when --format is 'sqlite')"
    )
    parser.add_argument(
        "--combine",
        action="store_true",
        help="Combine all fetched tickers into a single CSV or Parquet file (only used with --format csv or parquet)"
    )
    
    # Scraping Behavior
    parser.add_argument(
        "--delay",
        type=float,
        default=1.5,
        help="Politeness delay in seconds between queries (default: 1.5)"
    )
    
    args = parser.parse_args()
    
    # 1. Parse Tickers
    ticker_list = []
    if args.tickers:
        ticker_list = [t.strip().upper() for t in args.tickers.split(",") if t.strip()]
    elif args.tickers_file:
        if not os.path.exists(args.tickers_file):
            logger.error(f"Tickers file not found: {args.tickers_file}")
            return
        with open(args.tickers_file, "r") as f:
            ticker_list = [line.strip().upper() for line in f if line.strip() and not line.strip().startswith("#")]
    else:
        # Sensible defaults for testing
        ticker_list = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"]
        logger.info(f"No tickers specified. Using defaults: {ticker_list}")
        
    # 2. Determine Date Range
    start_date = args.start_date or get_default_start_date()
    end_date = args.end_date
    
    # 3. Create Output Directory
    os.makedirs(args.output_dir, exist_ok=True)
    
    # 4. Initialize Client
    client = NasdaqClient(delay=args.delay)
    
    # Track statistics
    successful = []
    failed = []
    
    # List to store dataframes for combination later (if requested)
    all_dfs = []
    
    logger.info(f"Starting dataset generation. Output format: {args.format}")
    
    for symbol in ticker_list:
        try:
            raw_data = client.fetch_historical_data(symbol, start_date, end_date)
            if not raw_data:
                logger.error(f"Failed to retrieve data for symbol: {symbol}")
                failed.append(symbol)
                continue
                
            # Clean and parse rows
            cleaned_rows = NasdaqDataParser.parse_raw_rows(raw_data)
            if not cleaned_rows:
                logger.warning(f"No valid records found for symbol: {symbol}")
                failed.append(symbol)
                continue
                
            # Convert to chronological dataframe
            df = NasdaqDataParser.to_dataframe(cleaned_rows, symbol)
            
            # Save based on format
            if args.format == "sqlite":
                db_path = os.path.join(args.output_dir, args.db_name)
                save_to_sqlite(df, db_path)
            else:
                if args.combine:
                    all_dfs.append(df)
                else:
                    output_file = os.path.join(args.output_dir, f"{symbol.lower()}.{args.format}")
                    if args.format == "csv":
                        df.to_csv(output_file, index=False)
                    elif args.format == "json":
                        df.to_json(output_file, orient="records", date_format="iso", indent=2)
                    elif args.format == "parquet":
                        df.to_parquet(output_file, index=False)
                    logger.info(f"Saved {len(df)} records for {symbol} to {output_file}")
            
            successful.append(symbol)
            
        except Exception as e:
            logger.error(f"Error processing symbol {symbol}: {e}", exc_info=True)
            failed.append(symbol)
            
    # Handle combination of files if requested
    if args.combine and all_dfs:
        combined_df = pd.concat(all_dfs, ignore_index=True)
        combined_file = os.path.join(args.output_dir, f"combined_dataset.{args.format}")
        if args.format == "csv":
            combined_df.to_csv(combined_file, index=False)
        elif args.format == "parquet":
            combined_df.to_parquet(combined_file, index=False)
        logger.info(f"Combined {len(combined_df)} records for {len(successful)} tickers into {combined_file}")
        
    # Summary report
    logger.info("=== Generation Summary ===")
    logger.info(f"Total Tickers Attempted: {len(ticker_list)}")
    logger.info(f"Successful ({len(successful)}): {', '.join(successful)}")
    if failed:
        logger.warning(f"Failed ({len(failed)}): {', '.join(failed)}")
        
if __name__ == "__main__":
    main()
