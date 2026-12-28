# from pprint import pprint
import logging
from datetime import date
from http.cookiejar import MozillaCookieJar
from pathlib import Path

import requests

logger = logging.getLogger(__name__)

DOCKER_CLOUD = "/nyt/cloud"
DOCKER_OUTPUT_ROOT_FOLDER = "/nyt/output"

DEBUG = False
TIMEOUT = 30

if DEBUG:
    logging.basicConfig(level=logging.DEBUG)


puzzle_info_url_format = (
    "https://www.nytimes.com/svc/crosswords/v6/puzzle/daily/%s.json"
)
# puzzle_print_url_format = "https://www.nytimes.com/svc/crosswords/v2/puzzle/print/%s.pdf"
puzzle_url_format = "https://www.nytimes.com/svc/crosswords/v2/puzzle/%s.pdf"


def download(
    target_date: date | None = None, cookies_path: str = "cookies/cookies.txt"
):
    # params = {}
    # out_dir = f"{date.today().year}/{date.today().month}"
    Path(DOCKER_OUTPUT_ROOT_FOLDER).mkdir(parents=True, exist_ok=True)

    with requests.Session() as session:
        # Initiate session
        cookies = MozillaCookieJar(cookies_path)
        cookies.load()
        session.cookies = cookies

        # Set target date
        target_date = target_date or date.today()
        filename = target_date.strftime("%Y-%m-%d")
        logger.debug(f"{filename=}")

        # Look up puzzle ID; NYT returns 404 until puzzle is published
        info = session.get(puzzle_info_url_format % filename, timeout=TIMEOUT)
        if info.status_code == 404:
            print(f"Puzzle for {filename} is not available. Check again later.")
            return
        if info.status_code != 200:
            print(f"Request error (puzzle lookup, HTTP {info.status_code}).")
            return
        puzzle_id = info.json()["id"]
        logger.debug(f"{puzzle_id=}")

        # Set target file URL
        source_filename = puzzle_url_format % puzzle_id
        logger.debug(f"{source_filename=}")

        # Set destination path and check for existing
        dest_path = f"{DOCKER_OUTPUT_ROOT_FOLDER}/{filename}.pdf"
        if Path(dest_path).exists():
            print(f"{dest_path} already downloaded.")
            return
        elif Path(f"{DOCKER_CLOUD}/{filename}.pdf").exists():
            print("Already in cloud.")
        elif Path(
            f"{DOCKER_CLOUD}/{target_date.strftime('%Y-%m')}/{filename}.pdf"
        ).exists():
            print("Already in cloud and sorted.")
            return

        # Download the puzzle file
        puzzle = session.get(source_filename, timeout=TIMEOUT)
        if puzzle.status_code != 200:
            print(f"Request error (PDF download, HTTP {puzzle.status_code}).")
        else:
            # print(dest_path)
            Path(dest_path).write_bytes(puzzle.content)
            print(f"Downloaded to {dest_path}.")
