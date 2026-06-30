import logging
from datetime import datetime
import pandas as pd
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

class NasdaqDataParser:
    """
    Parses and cleans historical market data returned from Nasdaq's API.
    """
    
    @staticmethod
    def _clean_price(value: str) -> Optional[float]:
        """
        Strips '$', commas, and whitespace from a price string and casts to float.
        """
        if not value or not isinstance(value, str):
            return None
        value = value.strip().replace("$", "").replace(",", "")
        if value.upper() in ("N/A", "NONE", ""):
            return None
        try:
            return float(value)
        except ValueError:
            logger.warning(f"Could not parse price value: '{value}'")
            return None

    @staticmethod
    def _clean_volume(value: str) -> Optional[int]:
        """
        Strips commas and whitespace from a volume string and casts to int.
        """
        if not value or not isinstance(value, str):
            return None
        value = value.strip().replace(",", "")
        if value.upper() in ("N/A", "NONE", ""):
            return None
        try:
            return int(value)
        except ValueError:
            logger.warning(f"Could not parse volume value: '{value}'")
            return None

    @staticmethod
    def _clean_date(value: str) -> Optional[str]:
        """
        Converts dates from MM/DD/YYYY to YYYY-MM-DD format.
        """
        if not value or not isinstance(value, str):
            return None
        value = value.strip()
        try:
            # Parse MM/DD/YYYY format
            dt = datetime.strptime(value, "%m/%d/%Y")
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            logger.warning(f"Could not parse date value: '{value}'")
            return None

    @classmethod
    def parse_raw_rows(cls, raw_data: dict) -> List[Dict[str, Any]]:
        """
        Cleans and normalizes raw JSON rows.
        
        Args:
            raw_data (dict): The 'data' block from NasdaqClient.
            
        Returns:
            list: A list of clean dictionaries.
        """
        if not raw_data:
            return []
            
        trades_table = raw_data.get("tradesTable", {})
        rows = trades_table.get("rows", [])
        if not rows:
            logger.warning("No rows found in the historical data block.")
            return []
            
        cleaned_rows = []
        for row in rows:
            raw_date = row.get("date")
            clean_date = cls._clean_date(raw_date)
            
            if not clean_date:
                continue  # Skip rows with unparseable dates
                
            cleaned_row = {
                "date": clean_date,
                "close": cls._clean_price(row.get("close")),
                "volume": cls._clean_volume(row.get("volume")),
                "open": cls._clean_price(row.get("open")),
                "high": cls._clean_price(row.get("high")),
                "low": cls._clean_price(row.get("low")),
            }
            cleaned_rows.append(cleaned_row)
            
        return cleaned_rows

    @classmethod
    def to_dataframe(cls, cleaned_rows: List[Dict[str, Any]], symbol: str) -> pd.DataFrame:
        """
        Converts cleaned rows to a pandas DataFrame, adds the ticker symbol,
        and sorts chronologically.
        
        Args:
            cleaned_rows (list): List of parsed row dicts.
            symbol (str): The ticker symbol for this data.
            
        Returns:
            pd.DataFrame: Cleaned pandas DataFrame.
        """
        if not cleaned_rows:
            return pd.DataFrame(columns=["date", "symbol", "close", "volume", "open", "high", "low"])
            
        df = pd.DataFrame(cleaned_rows)
        df["symbol"] = symbol.upper()
        
        # Reorder columns logically
        columns_order = ["date", "symbol", "open", "high", "low", "close", "volume"]
        df = df[columns_order]
        
        # Sort by date ascending (oldest to newest)
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date").reset_index(drop=True)
        # Format the date column back to string YYYY-MM-DD
        df["date"] = df["date"].dt.strftime("%Y-%m-%d")
        
        return df
