
import os
import json
import pandas as pd

from dotenv import load_dotenv
import logging
from concurrent.futures import ThreadPoolExecutor
import re
from .plotting import plot_price_trends, plot_steam_volume_trends, plot_summary_trends

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

from .plotting import plot_price_trends, plot_steam_volume_trends, plot_summary_trends

# Load environment variables
load_dotenv()
DATA_SOURCE_DIR = os.getenv("DATA_SOURCE_DIR", "./crawl-SteamTradingSiteTracker/output/")
CACHE_DIR = os.getenv("CACHE_DIR", "./cache/")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "./output/")
MAX_THREADS = int(os.getenv("MAX_THREADS", 16))
LOCAL_START_DATE = os.getenv("LOCAL_START_DATE", "2025-10-20")
LOCAL_END_DATE = os.getenv("LOCAL_END_DATE", "2025-10-28")

# Ensure directories exist
os.makedirs(CACHE_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

CACHE_FILE = os.path.join(CACHE_DIR, "processed_data.pkl")

def parse_filename_date(filename):
    """Extracts date from filename."""
    match = re.search(r"(\d{4}-\d{2}-\d{2}-\d{2}-\d{2})", filename)
    if match:
        return pd.to_datetime(match.group(1), format="%Y-%m-%d-%H-%M")
    return None

def load_single_file(filepath):
    """Loads and processes a single JSON file with multiple JSON objects."""
    try:
        file_date = parse_filename_date(os.path.basename(filepath))
        if not file_date:
            logging.warning(f"Could not parse date from filename: {os.path.basename(filepath)}")
            return []

        processed_data = []
        with open(filepath, 'r', encoding='utf-8') as f:
            for line in f:
                try:
                    item = json.loads(line)
                    if item.get("appid") == 730:
                        # Add more data extraction as needed
                        processed_data.append({
                            "time": file_date,
                            "cn_name": item.get("cn_name"),
                            "steam_price": item.get("steam_order", {}).get("sell_price"),
                            "buff_price": item.get("buff_sell", {}).get("price"),
                            "steam_volume": item.get("steam_volume", {}).get("volume"),
                        })
                except json.JSONDecodeError:
                    # This can happen if a line is not a valid JSON object.
                    # We can log this if we want to be strict.
                    pass
        return processed_data
    except Exception as e:
        logging.error(f"Error processing file {filepath}: {e}")
        return []

def load_data():
    """Loads data from JSON files or cache."""
    if os.path.exists(CACHE_FILE):
        logging.info(f"Loading data from cache: {CACHE_FILE}")
        return pd.read_pickle(CACHE_FILE)

    logging.info(f"Loading data from source: {DATA_SOURCE_DIR}")
    filepaths = [os.path.join(DATA_SOURCE_DIR, f) for f in os.listdir(DATA_SOURCE_DIR) if f.endswith(".json")]
    
    all_data = []
    with ThreadPoolExecutor(max_workers=MAX_THREADS) as executor:
        results = executor.map(load_single_file, filepaths)
        for result in results:
            all_data.extend(result)

    if not all_data:
        logging.warning("No data loaded. Exiting.")
        return pd.DataFrame()

    df = pd.DataFrame(all_data)
    df.to_pickle(CACHE_FILE)
    logging.info(f"Data loaded and cached to {CACHE_FILE}")
    return df




def main():

    """Main function to run the data processing and visualization."""

    df = load_data()

    if not df.empty:

        plot_price_trends(df, OUTPUT_DIR)

        plot_steam_volume_trends(df, OUTPUT_DIR)

        plot_summary_trends(df, OUTPUT_DIR)

        plot_summary_trends(df, OUTPUT_DIR, local=True, start_date=LOCAL_START_DATE, end_date=LOCAL_END_DATE)

if __name__ == "__main__":
    main()
