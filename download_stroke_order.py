#!/usr/bin/env python3
"""Download stroke order resources from the Ministry of Education."""

import argparse
import os
import shutil
from pathlib import Path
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
    教育部筆順學習網資源下載器

    負責處理所有與筆順資源下載相關的邏輯，
    將網路請求與主程式分離，提高可維護性。
    """

    def __init__(
        self,
        output_dir: Path,
        progress_callback: Optional[Callable[[dict], None]] = None,
    ):
        """
        初始化下載器

        Args:
            output_dir: 檔案輸出的目標目錄
            progress_callback: Optional callback for progress updates.
                Receives dict with: event, stage, step, total_steps, percent, message
        """
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.progress_callback = progress_callback

    def _download_file(self, url: str, filepath: str | Path) -> bool:
        filepath = Path(filepath)
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()

            content_type = response.headers.get("Content-Type", "")
            if content_type.startswith("text"):
                logger.warning(f"Server returned text instead of file: {filepath.name}")
                print(f"  [警告] 伺服器回傳文字而非檔案: {filepath.name}")
                return False

            with open(filepath, "wb") as f:
                f.write(response.content)
            logger.info(f"Downloaded: {filepath.name}")
            return True

        except requests.RequestException as e:
            logger.error(f"Download failed: {e}")
            print(f"  [錯誤] 下載失敗: {e}")
            return False

    def download_stroke_card(self, char: str, fmt: str = "png") -> bool:
        """
        下載筆順字卡

        Args:
            char: 要下載的字元
            fmt: 輸出格式 (png, svg, pdf)

        Returns:
            是否下載成功
        """
        if self.progress_callback:
            self.progress_callback(
                {
                    "event": "progress",
                    "stage": "download",
                    "step": 1,
                    "total_steps": 2,
                    "percent": 0.0,
                    "message": "開始下載筆順字卡...",
                }
            )

        url = f"{BASE_URL}/stroke_card.jsp?WORD={quote(char)}&TYPE={fmt}"
        filepath = f"{char}_stroke_card.{fmt}.zip"
        print(f"下載筆順字卡 ({fmt}): {url}")
        res = self._download_file(url, Path(self.output_dir) / filepath)
        if res:
            os.makedirs(os.path.join(self.output_dir, char), exist_ok=True)
            os.system(f"unzip -o -d {os.path.join(self.output_dir, char)} {os.path.join(self.output_dir, filepath)}")

            if self.progress_callback:
                self.progress_callback(
                    {
                        "event": "progress",
                        "stage": "download",
                        "step": 1,
                        "total_steps": 2,
                        "percent": 50.0,
                        "message": "筆順字卡下載完成",
                    }
                )
        return res

    def download_char_image(self, char: str) -> bool:
        """
        下載字符圖片

        Args:
            char: 要下載的字元

        Returns:
            是否下載成功
        """
        if self.progress_callback:
            self.progress_callback(
                {
                    "event": "progress",
                    "stage": "download",
                    "step": 2,
                    "total_steps": 2,
                    "percent": 50.0,
                    "message": "開始下載字符圖片...",
                }
            )

        unicode_hex = format(ord(char), "X")
        url = f"{BASE_URL}/words/{unicode_hex}.png"
        filepath = f"{char}_image.png"
        print(f"下載字符圖片: {url}")
        res = self._download_file(url, Path(self.output_dir) / filepath)
        if res:
            os.makedirs(os.path.join(self.output_dir, char), exist_ok=True)
            source_path = os.path.join(self.output_dir, filepath)
            destination_path = os.path.join(self.output_dir, char)  # Must include the filename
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
                        "message": "字符圖片下載完成",
                    }
                )
        return res


def validate_character(char: str) -> None:
    if not char:
        raise ValidationError("字元不能為空")

    if len(char) != 1:
        raise ValidationError(f"只能輸入單一字元，收到: {char}")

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
        description="下載教育部筆順學習網的筆順資源",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument("character", nargs="?", help="要下載的字元")
    parser.add_argument(
        "--format",
        "-f",
        choices=SUPPORTED_FORMATS,
        default=DEFAULT_FORMAT,
        help=f"筆順字卡格式 (預設: {DEFAULT_FORMAT})",
    )
    parser.add_argument(
        "output_dir",
        nargs="?",
        default="./output",
        help="輸出目錄 (預設: ./output)",
    )

    args = parser.parse_args()

    if not args.character:
        parser.error("請提供要下載的字元")

    char = args.character

    try:
        validate_character(char)
    except ValidationError as e:
        parser.error(str(e))

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n{'=' * 50}")
    print("開始下載筆順資源")
    print(f"字元: {char}")
    print(f"輸出目錄: {output_dir}")
    print(f"{'=' * 50}\n")

    downloader = StrokeOrderDownloader(output_dir)

    print(f"\n[1/2] 下載筆順字卡 ({args.format})...")
    if downloader.download_stroke_card(char, args.format):
        print(f"  [完成] 已儲存為 {char}_stroke_card.{args.format}.zip")

    print("\n[2/2] 下載字符圖片...")
    if downloader.download_char_image(char):
        print(f"  [完成] 已儲存為 {char}_image.png")

    print(f"\n{'=' * 50}")
    print("下載完成！")
    print(f"輸出目錄: {output_dir.absolute()}")
    print(f"{'=' * 50}\n")

    print("下載的檔案:")
    for f in sorted(output_dir.iterdir()):
        if f.is_file():
            size_str = format_file_size(f.stat().st_size)
            print(f"  - {f.name} ({size_str})")


if __name__ == "__main__":
    main()
