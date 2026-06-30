import time
import logging
import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

logger = logging.getLogger(__name__)

class NasdaqClient:
    """
    A client to interact with Nasdaq's public historical quotes API.
    """
    BASE_URL = "https://api.nasdaq.com/api/quote/{symbol}/historical"
    
    DEFAULT_HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
        "Origin": "https://www.nasdaq.com",
        "Referer": "https://www.nasdaq.com/",
    }

    def __init__(self, delay: float = 1.5, retries: int = 3, backoff_factor: float = 2.0):
        """
        Initializes the Nasdaq API Client.
        
        Args:
            delay (float): Politeness delay in seconds between successful API calls.
            retries (int): Number of retries for transient errors.
            backoff_factor (float): Multiplier for exponential backoff during retries.
        """
        self.delay = delay
        self.session = requests.Session()
        self.session.headers.update(self.DEFAULT_HEADERS)
        
        # Setup retry strategy for connection/network-level issues
        retry_strategy = Retry(
            total=retries,
            backoff_factor=backoff_factor,
            status_forcelist=[429, 500, 502, 503, 504],
            raise_on_status=False
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)

    def fetch_historical_data(self, symbol: str, start_date: str, end_date: str, limit: int = 99999) -> dict:
        """
        Fetches raw historical stock quotes from Nasdaq API.
        
        Args:
            symbol (str): The stock ticker (e.g. 'AAPL').
            start_date (str): Start date in YYYY-MM-DD format.
            end_date (str): End date in YYYY-MM-DD format.
            limit (int): Max number of rows to retrieve.
            
        Returns:
            dict: The raw JSON dictionary containing tradesTable, or None if failed.
        """
        url = self.BASE_URL.format(symbol=symbol.upper())
        params = {
            "assetclass": "stocks",
            "limit": str(limit),
            "fromdate": start_date,
            "todate": end_date
        }
        
        logger.info(f"Fetching historical data for {symbol} from {start_date} to {end_date}...")
        
        try:
            response = self.session.get(url, params=params, timeout=15)
            
            # Be polite to Nasdaq servers by waiting after each request
            if self.delay > 0:
                time.sleep(self.delay)
                
            if response.status_code == 200:
                res_json = response.json()
                status = res_json.get("status", {})
                
                # Check Nasdaq API inner return code
                if status.get("rCode") == 200:
                    data = res_json.get("data")
                    if data:
                        return data
                    else:
                        logger.warning(f"No data block found in response for symbol {symbol}.")
                        return None
                else:
                    msg = status.get("developerMessage") or status.get("bCodeMessage") or "Unknown API Error"
                    logger.error(f"Nasdaq API returned error status for {symbol}: {msg} (code {status.get('rCode')})")
                    return None
            elif response.status_code == 400:
                logger.error(f"Bad Request (400) for {symbol}. Nasdaq API might not recognize this ticker or date range.")
                return None
            elif response.status_code == 403:
                logger.error(f"Access Forbidden (403) for {symbol}. Nasdaq's bot detection may be blocking the requests.")
                return None
            elif response.status_code == 429:
                logger.error(f"Rate limited (429) by Nasdaq API for {symbol}.")
                return None
            else:
                logger.error(f"HTTP error {response.status_code} while fetching data for {symbol}.")
                return None
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Network error while fetching data for {symbol}: {e}")
            return None
