#!/usr/bin/env python3
"""
下載教育部筆順學習網的筆順資源

Usage:
    python download_stroke_order.py <字> [輸出目錄]
    python download_stroke_order.py --format <png|svg|pdf> <字> [輸出目錄]

Examples:
    python download_stroke_order.py 高
    python download_stroke_order.py 高 ./output
    python download_stroke_order.py --format svg 高
"""

import argparse
import os
import shutil
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import quote

import requests


# ============================================================================
# 常數定義
# ============================================================================

BASE_URL = "https://stroke-order.learningweb.moe.edu.tw"
DEFAULT_OUTPUT_DIR = "./output"
DEFAULT_FORMAT = "png"
SUPPORTED_FORMATS = ["png", "svg", "pdf"]


# ============================================================================
# 錯誤類別
# ============================================================================


class DownloadError(Exception):
    """下載過程中的自訂錯誤"""

    pass


class ValidationError(Exception):
    """輸入驗證錯誤"""

    pass


# ============================================================================
# 下載器類別 - 封裝所有下載邏輯，降低耦合度
# ============================================================================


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

    def _download_file(self, url: str, filepath: Path) -> bool:
        """
        通用檔案下載方法

        Args:
            url: 檔案網址
            filepath: 儲存路徑

        Returns:
            是否下載成功
        """
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()

            # 檢查是否為錯誤訊息（伺服器可能回傳文字而非檔案）
            content_type = response.headers.get("Content-Type", "")
            if content_type.startswith("text"):
                print(f"  [警告] 伺服器回傳文字而非檔案: {filepath.name}")
                return False

            # 寫入檔案
            # filepath.parent.mkdir(parents=True, exist_ok=True)
            with open(filepath, "wb") as f:
                f.write(response.content)
            return True

        except requests.RequestException as e:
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
        res = self._download_file(url, os.path.join(self.output_dir, filepath))
        if res:
            os.makedirs(os.path.join(self.output_dir, char), exist_ok=True)
            source_path = os.path.join(self.output_dir, filepath)
            destination_path = os.path.join(
                self.output_dir, char
            )  # Must include the filename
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


# ============================================================================
# 工具函數
# ============================================================================


def validate_character(char: str) -> None:
    """
    驗證輸入的字元是否有效

    Args:
        char: 待驗證的字元

    Raises:
        ValidationError: 字元無效時拋出
    """
    if not char:
        raise ValidationError("字元不能為空")

    if len(char) != 1:
        raise ValidationError(f"只能輸入單一字元，收到: {char}")

    # 檢查是否為中文基本區字元（簡單驗證）
    if not ("\u4e00" <= char <= "\u9fff"):
        print(f"  [警告] 字元 '{char}' 可能不是中文字元")


def format_file_size(size_bytes: int) -> str:
    """
    格式化檔案大小為人類可讀格式

    Args:
        size_bytes: 檔案大小（位元組）

    Returns:
        格式化後的大小字串
    """
    if size_bytes > 1024 * 1024:
        return f"{size_bytes / 1024 / 1024:.1f} MB"
    elif size_bytes > 1024:
        return f"{size_bytes / 1024:.1f} KB"
    else:
        return f"{size_bytes} B"


def list_downloaded_files(output_dir: Path) -> None:
    """
    列出已下載的檔案及其大小

    Args:
        output_dir: 要列出的目錄
    """
    print("下載的檔案:")
    for f in sorted(output_dir.iterdir()):
        if f.is_file():
            size_str = format_file_size(f.stat().st_size)
            print(f"  - {f.name} ({size_str})")


# ============================================================================
# 主程式
# ============================================================================


def main():
    """主程式進入點"""
    # 解析命令列參數
    parser = argparse.ArgumentParser(
        description="下載教育部筆順學習網的筆順資源",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
    範例:
    python download_stroke_order.py 高
    python download_stroke_order.py 高 ./output
    python download_stroke_order.py --format svg 高
        """,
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
        default=DEFAULT_OUTPUT_DIR,
        help=f"輸出目錄 (預設: {DEFAULT_OUTPUT_DIR})",
    )

    args = parser.parse_args()

    # 驗證輸入
    if not args.character:
        parser.error("請提供要下載的字元")

    char = args.character

    try:
        validate_character(char)
    except ValidationError as e:
        parser.error(str(e))

    # 建立輸出目錄
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 顯示開始訊息
    print(f"\n{'=' * 50}")
    print("開始下載筆順資源")
    print(f"字元: {char}")
    print(f"輸出目錄: {output_dir}")
    print(f"{'=' * 50}\n")

    # 建立下載器實例
    downloader = StrokeOrderDownloader(output_dir)

    # 下載筆順字卡
    print(f"\n[1/2] 下載筆順字卡 ({args.format})...")
    if downloader.download_stroke_card(char, args.format):
        print(f"  [完成] 已儲存為 {char}_stroke_card.{args.format}.zip")

    # 下載字符圖片
    print("\n[2/2] 下載字符圖片...")
    if downloader.download_char_image(char):
        print(f"  [完成] 已儲存為 {char}_image.png")

    # 顯示完成訊息
    print(f"\n{'=' * 50}")
    print("下載完成！")
    print(f"輸出目錄: {output_dir.absolute()}")
    print(f"{'=' * 50}\n")

    # 列出下載的檔案
    list_downloaded_files(output_dir)


if __name__ == "__main__":
    main()
