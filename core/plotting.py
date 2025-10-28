import os
import matplotlib.pyplot as plt
import logging
import re

def sanitize_filename(filename):
    """Sanitizes a filename by removing or replacing invalid characters."""
    return re.sub(r'[\\/\\:\\*"<>\\|]', '_', filename)

def plot_price_trends(df, output_dir):
    """Plots price trends for each item."""
    if df.empty:
        logging.warning("DataFrame is empty. Cannot plot price trends.")
        return

    output_path = os.path.join(output_dir, "individual")
    os.makedirs(output_path, exist_ok=True)

    plt.rcParams['axes.unicode_minus'] = False

    for name, group in df.groupby("cn_name"):
        sanitized_name = sanitize_filename(name)
        output_filename = os.path.join(output_path, f"{sanitized_name}_price_trend.png")
        if os.path.exists(output_filename):
            logging.info(f"Skipping existing plot: {output_filename}")
            continue

        plt.figure(figsize=(12, 6))

        if 'steam_price' in group.columns and group['steam_price'].notna().any():
            plt.plot(group["time"], group["steam_price"], label="Steam Price", marker='o', linestyle='-')
        if 'buff_price' in group.columns and group['buff_price'].notna().any():
            plt.plot(group["time"], group["buff_price"], label="Buff Price", marker='x', linestyle='--')

        group['avg_price'] = group[['steam_price', 'buff_price']].mean(axis=1)
        group['min_price'] = group[['steam_price', 'buff_price']].min(axis=1)
        group['max_price'] = group[['steam_price', 'buff_price']].max(axis=1)

        if group['avg_price'].notna().any():
            plt.plot(group["time"], group["avg_price"], label="Average Price", color='black', linewidth=2)
        if group['min_price'].notna().any():
            plt.plot(group["time"], group["min_price"], label="Minimum Price", color='green', linewidth=2, linestyle=':')
        if group['max_price'].notna().any():
            plt.plot(group["time"], group["max_price"], label="Maximum Price", color='red', linewidth=2, linestyle=':')

        plt.title("Trend")
        plt.xlabel("Time")
        plt.ylabel("Price (CNY)")
        plt.legend()
        plt.grid(True)
        plt.xticks(rotation=45)
        plt.tight_layout()

        plt.savefig(output_filename)
        plt.close()
        logging.info(f"Generated plot: {output_filename}")

def plot_steam_volume_trends(df, output_dir):
    """Plots Steam market volume over time."""
    if df.empty or 'steam_volume' not in df.columns or df['steam_volume'].notna().sum() < 2:
        logging.warning("Not enough data to plot Steam volume trends.")
        return

    output_filename = os.path.join(output_dir, "steam_market_volume_trend.png")
    if os.path.exists(output_filename):
        logging.info(f"Skipping existing plot: {output_filename}")
        return

    plt.figure(figsize=(12, 6))
    volume_by_time = df.groupby('time')['steam_volume'].sum()
    plt.plot(volume_by_time.index, volume_by_time.values, marker='o')
    plt.title("Steam Market Volume Trend")
    plt.xlabel("Time")
    plt.ylabel("Volume")
    plt.grid(True)
    plt.xticks(rotation=45)
    plt.tight_layout()

    plt.savefig(output_filename)
    plt.close()
    logging.info(f"Generated plot: {output_filename}")

def plot_summary_trends(df, output_dir, local=False, start_date=None, end_date=None):
    """Plots summary trends for all items."""
    if df.empty:
        logging.warning("DataFrame is empty. Cannot plot summary trends.")
        return

    if local:
        output_path = os.path.join(output_dir, "local_summary")
        if start_date and end_date:
            df = df[(df['time'] >= start_date) & (df['time'] <= end_date)]
            title = f"Local Price Trend ({start_date} to {end_date})"
        else:
            title = "Local Price Trend"
    else:
        output_path = os.path.join(output_dir, "summary")
        title = "Overall Price Trend"
    
    os.makedirs(output_path, exist_ok=True)
    output_filename = os.path.join(output_path, "summary_price_trend.png")

    if os.path.exists(output_filename):
        logging.info(f"Skipping existing plot: {output_filename}")
        return

    summary_df = df.groupby('time').agg(
        max_price=('steam_price', 'max'),
        min_price=('steam_price', 'min'),
        avg_price=('steam_price', 'mean')
    ).reset_index()

    plt.figure(figsize=(12, 6))

    plt.plot(summary_df["time"], summary_df["max_price"], label="Max Price", color='red')
    plt.plot(summary_df["time"], summary_df["min_price"], label="Min Price", color='green')
    plt.plot(summary_df["time"], summary_df["avg_price"], label="Average Price", color='black')

    plt.title(title)
    plt.xlabel("Time")
    plt.ylabel("Price (CNY)")
    plt.legend()
    plt.grid(True)
    plt.xticks(rotation=45)
    plt.tight_layout()

    plt.savefig(output_filename)
    plt.close()
    logging.info(f"Generated plot: {output_filename}")
