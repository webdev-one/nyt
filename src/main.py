import logging
import os
import sys
import time
from datetime import date, datetime, timedelta
from datetime import time as clock_time
from zoneinfo import ZoneInfo

from downloader import DATA, download, renew_cookies

logger = logging.getLogger(__name__)

LOG_FILE = DATA / "logs" / "nyt.log"
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()

NEW_YORK = ZoneInfo("America/New_York")
ONE_DAY = timedelta(days=1)

DAYS_TO_CHECK = 7  # current puzzle and the past six
MINUTES_AFTER_RELEASE = 5
FAST_RETRY = 10 * 60  # every ten minutes for the first hour
SLOW_RETRY = 60 * 60  # hourly after the first hour


def set_up_logging():
    """Send messages to the container log and, if possible, to LOG_FILE."""
    logging.basicConfig(
        level=LOG_LEVEL,
        format="%(asctime)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )
    try:
        log_file = logging.FileHandler(LOG_FILE)
    except OSError as error:
        logger.info(f"Logging to the container log only: {error!r}")
        return
    log_file.setFormatter(logging.getLogger().handlers[0].formatter)
    logging.getLogger().addHandler(log_file)


def release_time(day: date) -> float:
    """When to first check for a puzzle, as a Unix timestamp."""
    # Sun and Mon puzzles are released 6 pm NY time the evening before,
    # all others at 10 pm
    hour = 18 if day.weekday() in (0, 6) else 22
    release = clock_time(hour, MINUTES_AFTER_RELEASE)
    return datetime.combine(day - ONE_DAY, release, NEW_YORK).timestamp()


def current_puzzle() -> date:
    """Date of the most recently released puzzle."""
    day = datetime.fromtimestamp(time.time(), NEW_YORK).date() + ONE_DAY
    while release_time(day) > time.time():
        day -= ONE_DAY
    return day


def try_download(day: date) -> bool:
    """Tries to download a puzzle."""
    try:
        return download(day)
    except (OSError, ValueError, KeyError) as error:
        logger.info(f"{day}: {error!r}")
        return False


def try_renew():
    """Tries to renew the login cookie."""
    try:
        renew_cookies()
    except (OSError, ValueError) as error:
        logger.info(f"Cookie not renewed: {error!r}")


def run_forever():
    while True:
        day = current_puzzle()
        next_release = release_time(day + ONE_DAY)

        if try_download(day):
            # Check older puzzles if current puzzle succeeds
            for days_ago in range(1, DAYS_TO_CHECK):
                try_download(day - timedelta(days=days_ago))
            try_renew()
            wake_at = next_release
            due = datetime.fromtimestamp(next_release, NEW_YORK)
            logger.info(f"Next check: {due:%a %d %b, %H:%M} New York time.")
        else:
            # Only current puzzle is retried on failure
            first_hour = time.time() < release_time(day) + 60 * 60
            retry = FAST_RETRY if first_hour else SLOW_RETRY
            wake_at = min(time.time() + retry, next_release)

        time.sleep(max(0, wake_at - time.time()))


def run_dates(start: date, end: date):
    while start <= end:
        try_download(start)
        start += ONE_DAY
        time.sleep(1)


if __name__ == "__main__":
    # No arguments: keep running and download each puzzle as it is released.
    # One date: that day's puzzle.
    # Date range: every puzzle in the range (inclusive).
    dates = [date.fromisoformat(arg) for arg in sys.argv[1:3]]
    for folder in ("cloud", "cookies", "logs"):
        (DATA / folder).mkdir(exist_ok=True)
    set_up_logging()
    try:
        if dates:
            run_dates(dates[0], dates[-1])
        else:
            run_forever()
    except Exception:
        logger.exception("Stopped by an unexpected error")
        raise
