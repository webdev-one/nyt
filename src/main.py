import sys
import time
from datetime import date, timedelta

from downloader import download

if __name__ == "__main__":
    # No arguments: today's puzzle.
    # One date: that day's puzzle.
    # Date range: every puzzle in the range (inclusive).
    dates = [date.fromisoformat(arg) for arg in sys.argv[1:3]]
    if not dates:
        download()
    else:
        current, end = dates[0], dates[-1]
        while current <= end:
            download(current)
            current += timedelta(days=1)
            time.sleep(1)
