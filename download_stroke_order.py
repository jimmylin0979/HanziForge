#!/usr/bin/env python3
"""Download stroke order resources from the Ministry of Education."""

import argparse
import os
import shutil
from typing import Callable, Optional
from urllib.parse import quote

import requests

from logging_config import get_logger

logger = get_logger(__name__)


BASE_URL = "https://stroke-order.learningweb.moe.edu.tw"
DEFAULT_FORMAT = "png"
SUPPORTED_FORMATS = ["png", "svg", "pdf"]


class DownloadError(Exception):
    pass


class ValidationError(Exception):
    pass


class StrokeOrderDownloader:
    """
    Ministry of Education stroke order resource downloader.

    Handles all stroke order download logic, separating network requests
    from the main program for better maintainability.
    """

    def __init__(
        self,
        output_dir: str,
        progress_callback: Optional[Callable[[dict], None]] = None,
    ):
        """
        Initialize the downloader.

        Args:
            output_dir: Target directory for file output
            progress_callback: Optional callback for progress updates.
                Receives dict with: event, stage, step, total_steps, percent, message
        """
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        self.progress_callback = progress_callback

    def _download_file(self, url: str, filepath: str) -> bool:
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()

            content_type = response.headers.get("Content-Type", "")
            if content_type.startswith("text"):
                logger.warning(
                    f"Server returned text instead of file: {os.path.basename(filepath)}"
                )
                return False

            with open(filepath, "wb") as f:
                f.write(response.content)
            logger.info(f"Downloaded: {os.path.basename(filepath)}")
            return True

        except requests.RequestException as e:
            logger.error(f"Download failed: {e}")
            return False

    def download_stroke_card(self, char: str, fmt: str = "png") -> bool:
        """
        Download stroke card.

        Args:
            char: Character to download
            fmt: Output format (png, svg, pdf)

        Returns:
            True if download succeeded, False otherwise
        """
        if self.progress_callback:
            self.progress_callback(
                {
                    "event": "progress",
                    "stage": "download",
                    "step": 1,
                    "total_steps": 2,
                    "percent": 0.0,
                    "message": "Starting stroke card download...",
                }
            )

        url = f"{BASE_URL}/stroke_card.jsp?WORD={quote(char)}&TYPE={fmt}"
        filepath = f"{char}_stroke_card.{fmt}.zip"
        logger.info(f"Downloading stroke card ({fmt}): {url}")
        res = self._download_file(url, os.path.join(self.output_dir, filepath))
        if res:
            os.makedirs(os.path.join(self.output_dir, char), exist_ok=True)
            os.system(
                f"unzip -o -d {os.path.join(self.output_dir, char)} {os.path.join(self.output_dir, filepath)}"
            )

            if self.progress_callback:
                self.progress_callback(
                    {
                        "event": "progress",
                        "stage": "download",
                        "step": 1,
                        "total_steps": 2,
                        "percent": 50.0,
                        "message": "Stroke card download complete",
                    }
                )
        return res

    def download_char_image(self, char: str) -> bool:
        """
        Download character image.

        Args:
            char: Character to download

        Returns:
            True if download succeeded, False otherwise
        """
        if self.progress_callback:
            self.progress_callback(
                {
                    "event": "progress",
                    "stage": "download",
                    "step": 2,
                    "total_steps": 2,
                    "percent": 50.0,
                    "message": "Starting character image download...",
                }
            )

        unicode_hex = format(ord(char), "X")
        url = f"{BASE_URL}/words/{unicode_hex}.png"
        filepath = f"{char}_image.png"
        logger.info(f"Downloading character image: {url}")
        res = self._download_file(url, os.path.join(self.output_dir, filepath))
        if res:
            os.makedirs(os.path.join(self.output_dir, char), exist_ok=True)
            source_path = os.path.join(self.output_dir, filepath)
            destination_path = os.path.join(self.output_dir, char)
            if os.path.exists(os.path.join(destination_path, filepath)):
                os.remove(os.path.join(destination_path, filepath))
            shutil.move(source_path, destination_path)

            if self.progress_callback:
                self.progress_callback(
                    {
                        "event": "progress",
                        "stage": "download",
                        "step": 2,
                        "total_steps": 2,
                        "percent": 100.0,
                        "message": "Character image download complete",
                    }
                )
        return res


def validate_character(char: str) -> None:
    if not char:
        raise ValidationError("Character cannot be empty")

    if len(char) != 1:
        raise ValidationError(f"Single character expected, got: {char}")

    if not ("\u4e00" <= char <= "\u9fff"):
        logger.warning(f"Character '{char}' may not be a Chinese character")


def format_file_size(size_bytes: int) -> str:
    if size_bytes > 1024 * 1024:
        return f"{size_bytes / 1024 / 1024:.1f} MB"
    elif size_bytes > 1024:
        return f"{size_bytes / 1024:.1f} KB"
    else:
        return f"{size_bytes} B"


def main():
    parser = argparse.ArgumentParser(
        description="Download stroke order resources from Ministry of Education",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument("character", nargs="?", help="Character to download")
    parser.add_argument(
        "--format",
        "-f",
        choices=SUPPORTED_FORMATS,
        default=DEFAULT_FORMAT,
        help=f"Stroke card format (default: {DEFAULT_FORMAT})",
    )
    parser.add_argument(
        "output_dir",
        nargs="?",
        default="./output",
        help="Output directory (default: ./output)",
    )

    args = parser.parse_args()

    if not args.character:
        parser.error("Character to download is required")

    char = args.character

    try:
        validate_character(char)
    except ValidationError as e:
        parser.error(str(e))

    output_dir = args.output_dir
    os.makedirs(output_dir, exist_ok=True)

    logger.info("Starting stroke order resource download")
    logger.info(f"Character: {char}")
    logger.info(f"Output directory: {output_dir}")

    downloader = StrokeOrderDownloader(output_dir)

    logger.info(f"[1/2] Downloading stroke card ({args.format})...")
    if downloader.download_stroke_card(char, args.format):
        logger.info(f"  [Complete] Saved as {char}_stroke_card.{args.format}.zip")

    logger.info("[2/2] Downloading character image...")
    if downloader.download_char_image(char):
        logger.info(f"  [Complete] Saved as {char}_image.png")

    logger.info("Download complete!")
    logger.info(f"Output directory: {os.path.abspath(output_dir)}")

    logger.info("Downloaded files:")
    for f in sorted(os.listdir(output_dir)):
        filepath = os.path.join(output_dir, f)
        if os.path.isfile(filepath):
            size_str = format_file_size(os.path.getsize(filepath))
            logger.info(f"  - {f} ({size_str})")


if __name__ == "__main__":
    main()
