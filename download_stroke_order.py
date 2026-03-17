#!/usr/bin/env python3
"""
下載教育部筆順學習網的筆順資源

Usage:
    python download_stroke_order.py <字> [輸出目錄]
    python download_stroke_order.py --id <ID> [輸出目錄]

Examples:
    python download_stroke_order.py 高
    python download_stroke_order.py 高 ./output
    python download_stroke_order.py --id 39640
"""

import argparse
import os
import requests
from urllib.parse import quote
from pathlib import Path
import sys
from typing import Optional

BASE_URL = "https://stroke-order.learningweb.moe.edu.tw"

# 常用字 ID 對照表 (部分)
CHAR_TO_ID = {
    "高": 39640,
    "一": 44877,
    "二": 44878,
    "三": 44879,
    "大": 47784,
    "小": 23567,
    "中": 20013,
    "水": 27700,
    "火": 28779,
    "木": 26408,
    "土": 22303,
    "金": 37329,
    "人": 20154,
    "口": 21475,
    "日": 26085,
    "月": 26376,
    "山": 23665,
    "石": 30707,
    "田": 30000,
    "目": 30446,
}


def get_char_id(char: str) -> Optional[int]:
    """取得字的 ID"""
    if char in CHAR_TO_ID:
        return CHAR_TO_ID[char]
    # 如果不在對照表，回傳一個預設值（通常會從網頁取得）
    # 這裡我們先嘗試從 API 取得
    return None


def download_file(url: str, filepath: Path) -> bool:
    """下載檔案"""
    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()

        # 檢查是否為錯誤訊息
        if response.headers.get("Content-Type", "").startswith("text"):
            print(f"  [警告] 伺服器回傳文字而非檔案: {filepath.name}")
            return False

        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, "wb") as f:
            f.write(response.content)
        return True
    except Exception as e:
        print(f"  [錯誤] 下載失敗: {e}")
        return False


def download_stroke_card(char: str, output_dir: Path, fmt: str = "png") -> bool:
    """下載筆順字卡 (支援 png, svg, pdf)"""
    url = f"{BASE_URL}/stroke_card.jsp?WORD={quote(char)}&TYPE={fmt}"
    ext = fmt
    filepath = output_dir / f"{char}_stroke_card.{ext}.zip"
    print(f"下載筆順字卡 ({fmt}): {url}")
    return download_file(url, filepath)


def download_char_image(char: str, output_dir: Path) -> bool:
    """下載字符圖片"""
    # 取得 Unicode hex
    unicode_hex = format(ord(char), "X")
    url = f"{BASE_URL}/words/{unicode_hex}.png"
    filepath = output_dir / f"{char}_image.png"
    print(f"下載字符圖片: {url}")
    return download_file(url, filepath)


def download_stroke_xml(char: str, output_dir: Path) -> bool:
    """下載筆順 XML 資料"""
    unicode_hex = format(ord(char), "X")
    url = f"{BASE_URL}/provideStrokeInfo.do?ucs={unicode_hex}&useAlt=0"
    filepath = output_dir / f"{char}_stroke.xml"
    print(f"下載筆順XML: {url}")
    return download_file(url, filepath)


def download_pronunciation(char: str, output_dir: Path) -> bool:
    """下載發音音檔"""
    # 嘗試下載發音 MP3
    # 注意：這需要知道正確的 ID，這裡嘗試從 HTML 取得
    # 目前先略過，因為 ID 不容易取得
    print(f"  [資訊] 發音下載需要從網頁解析 ID，略過")
    return False


def main():
    parser = argparse.ArgumentParser(description="下載教育部筆順學習網的筆順資源")
    parser.add_argument("character", nargs="?", help="要下載的字元")
    parser.add_argument("--id", type=int, help="直接指定 ID")
    parser.add_argument(
        "--format",
        "-f",
        choices=["png", "svg", "pdf"],
        default="png",
        help="筆順字卡格式 (預設: png)",
    )
    parser.add_argument(
        "output_dir",
        nargs="?",
        default="./stroke_order_output",
        help="輸出目錄 (預設: ./stroke_order_output)",
    )

    args = parser.parse_args()

    # 驗證輸入
    if not args.character and not args.id:
        parser.error("請提供要下載的字元或 ID")

    char = args.character
    word_id = args.id

    # 處理目錄
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n{'=' * 50}")
    print(f"開始下載筆順資源")
    print(f"字元: {char if char else 'ID=' + str(word_id)}")
    print(f"輸出目錄: {output_dir}")
    print(f"{'=' * 50}\n")

    # 如果有字元，先嘗試取得 ID
    if char:
        if word_id is None:
            if char in CHAR_TO_ID:
                word_id = CHAR_TO_ID[char]
                print(f"從對照表找到 ID: {word_id}")
            else:
                print(f"  [警告] 字元 '{char}' 不在已知對照表中")

        # 下載各項資源
        print(f"\n[1/3] 下載筆順字卡 ({args.format})...")
        if download_stroke_card(char, output_dir, args.format):
            print(f"  [完成] 已儲存為 {char}_stroke_card.{args.format}")

        print(f"\n[2/3] 下載字符圖片...")
        if download_char_image(char, output_dir):
            print(f"  [完成] 已儲存為 {char}_image.png")

        print(f"\n[3/3] 下載筆順 XML...")
        if download_stroke_xml(char, output_dir):
            print(f"  [完成] 已儲存為 {char}_stroke.xml")
    elif word_id:
        # 只有 ID 的情況
        print(f"[資訊] 只有 ID，無法下載部分資源（需要字元）")
        print(f"  建議使用: python {sys.argv[0]} <字>")

    print(f"\n{'=' * 50}")
    print(f"下載完成！")
    print(f"輸出目錄: {output_dir.absolute()}")
    print(f"{'=' * 50}\n")

    # 列出下載的檔案
    print("下載的檔案:")
    for f in sorted(output_dir.iterdir()):
        size = f.stat().st_size
        if size > 1024 * 1024:
            size_str = f"{size / 1024 / 1024:.1f} MB"
        elif size > 1024:
            size_str = f"{size / 1024:.1f} KB"
        else:
            size_str = f"{size} B"
        print(f"  - {f.name} ({size_str})")


if __name__ == "__main__":
    main()
