# from pprint import pprint
import logging
import shutil
from datetime import UTC, date, datetime
from http.cookiejar import MozillaCookieJar
from pathlib import Path

import requests

logger = logging.getLogger(__name__)

DATA = Path("/data")
CLOUD = DATA / "cloud"
COOKIES = DATA / "cookies" / "cookies.txt"

TIMEOUT = 30

puzzle_info_url_format = (
    "https://www.nytimes.com/svc/crosswords/v6/puzzle/daily/%s.json"
)
# puzzle_print_url_format = "https://www.nytimes.com/svc/crosswords/v2/puzzle/print/%s.pdf"
puzzle_url_format = "https://www.nytimes.com/svc/crosswords/v2/puzzle/%s.pdf"
cookie_renewal_url = "https://a.nytimes.com/svc/nyt/data-layer"


def download(target_date: date, cookies_path: Path = COOKIES) -> bool:
    """Return True if the puzzle is or was previously saved, otherwise False."""
    filename = target_date.strftime("%Y-%m-%d")

    # Store puzzles in monthly subfolders e.g. cloud/2026-12/2026-12-10.pdf
    month_folder = CLOUD / target_date.strftime("%Y-%m")
    dest_path = month_folder / f"{filename}.pdf"
    if dest_path.exists():
        logger.debug(f"{dest_path} already exists")
        return True

    with requests.Session() as session:
        # Initiate session
        cookies = MozillaCookieJar(cookies_path)
        cookies.load()
        session.cookies = cookies

        # Look up puzzle ID; NYT returns 404 until puzzle is published
        info = session.get(puzzle_info_url_format % filename, timeout=TIMEOUT)
        if info.status_code == 404:
            logger.info(f"Puzzle for {filename} is not available.")
            return False
        if info.status_code != 200:
            logger.info(
                f"{filename}: request error (puzzle lookup, HTTP {info.status_code})."
            )
            return False
        puzzle_id = info.json()["id"]
        logger.debug(f"{puzzle_id=}")

        # Download the puzzle file
        puzzle = session.get(puzzle_url_format % puzzle_id, timeout=TIMEOUT)
        if puzzle.status_code != 200:
            logger.info(
                f"{filename}: request error (PDF download, HTTP {puzzle.status_code})."
            )
            return False
        if not puzzle.content.startswith(b"%PDF"):
            logger.info(f"{filename}: NYT did not return a PDF.")
            return False

    month_folder.mkdir(exist_ok=True)
    dest_path.write_bytes(puzzle.content)
    logger.info(f"Downloaded to {dest_path}.")
    return True


def login_expiry(cookies: MozillaCookieJar) -> int:
    """Returns the NYT login cookie expiry as a Unix timestamp (0 if missing)."""
    return max((c.expires or 0 for c in cookies if c.name == "NYT-S"), default=0)


def renew_cookies(cookies_path: Path = COOKIES):
    """Request NYT to extend the login and save the updated cookie."""
    cookies = MozillaCookieJar(cookies_path)
    cookies.load()
    old_expiry = login_expiry(cookies)

    with requests.Session() as session:
        session.cookies = cookies  # Updates automatically with NYT's reply
        response = session.get(cookie_renewal_url, timeout=TIMEOUT)

    new_expiry = login_expiry(cookies)
    if response.status_code != 200 or new_expiry <= old_expiry:
        logger.info(f"Cookie not renewed (HTTP {response.status_code}).")
        return
    # Backup previous cookie
    shutil.copyfile(cookies_path, cookies_path.with_suffix(".bak"))
    cookies.save()
    logger.info(
        f"Cookie renewed, expires {datetime.fromtimestamp(new_expiry, UTC):%d %b %Y}."
    )
