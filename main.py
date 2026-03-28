#!/usr/bin/env python3
"""
Unified CLI interface - integrates download, extract, and randomize
統一 CLI 介面 - 整合下載、提取、隨機化三個腳本

Usage:
    main.py <character> download [--format png|svg|pdf] [output_dir]
    main.py <character> extract [--output-dir dir] [--source api|png]
    main.py <character> randomize [--input dir] [--output dir] [-v N] [--rot-range N] [--scale-min N] [--scale-max N]
    main.py <character> --full [--format png] [--variations N] [--source api|png]
"""

import argparse
import sys
from pathlib import Path

from download_stroke_order import StrokeOrderDownloader, validate_character
from extract_strokes import extract_character_strokes
from randomize_strokes import randomize_character_strokes
from constants import (
    DEFAULT_OUTPUT_DIR,
    DEFAULT_VARIATIONS_DIR,
    DEFAULT_VARIATIONS,
    DEFAULT_ROTATION_RANGE,
    DEFAULT_SCALE_MIN,
    DEFAULT_SCALE_MAX,
)
from logging_config import setup_logging, get_logger


from services.svg_fetcher import fetch_stroke_xml, FetchError, ParseError
from services.svg_parser import parse_stroke_xml
from services.svg_exporter import export_stroke_svgs
from services.stroke_dict_exporter import export_stroke_dicts

setup_logging()
logger = get_logger(__name__)

# 預設值
DEFAULT_OUTPUT_DIR = Path("output")
DEFAULT_VARIATIONS_DIR = Path("variations")
DEFAULT_VARIATIONS = 10

EMOJI = {
    "start": "🚀",
    "download": "⬇️",
    "extract": "✂️",
    "randomize": "🎲",
    "check": "🔍",
    "success": "✅",
    "error": "❌",
    "warning": "⚠️",
    "arrow": "➜",
}


def validate_character_cli(char: str) -> None:
    if not char:
        raise ValueError("請提供要處理的字元")
    if len(char) != 1:
        raise ValueError(f"只能輸入單一字元，收到: '{char}'")
    validate_character(char)


def check_downloaded(char: str, output_dir: Path) -> bool:
    png_dir = output_dir / char
    if not png_dir.exists():
        return False
    png_files = list(png_dir.glob("*.png"))
    return len(png_files) > 0


def check_extracted(char: str, output_dir: Path) -> bool:
    svg_files = list(output_dir.glob(f"{char}_stroke_*.svg"))
    return len(svg_files) > 0


def run_download(char: str, fmt: str, output_dir: Path) -> bool:
    print(f"\n{EMOJI['download']} 步驟 1/3: 下載筆順資源")
    print(f"   {EMOJI['arrow']} 字元: {char}")
    print(f"   {EMOJI['arrow']} 格式: {fmt}")
    print(f"   {EMOJI['arrow']} 輸出: {output_dir}")
    print()

    try:
        downloader = StrokeOrderDownloader(output_dir)

        print(f"[1/2] 下載筆順字卡 ({fmt})...")
        downloader.download_stroke_card(char, fmt)
        print("[2/2] 下載字符圖片...")
        downloader.download_char_image(char)

        if check_downloaded(char, output_dir):
            print(f"\n{EMOJI['success']} 下載完成!")
            return True
        else:
            print(f"\n{EMOJI['error']} 下載可能未成功，請檢查網路連線")
            return False

    except Exception as e:
        logger.exception(f"Download failed for character: {char}")
        print(f"\n{EMOJI['error']} 下載失敗: {e}")
        return False


def run_extract(char: str, output_dir: Path, require_download: bool = True, source: str = "api") -> bool:
    """執行提取"""
    if source == "api":
        return run_extract_from_api(char, output_dir)
    else:
        return run_extract_from_png(char, output_dir, require_download)


def run_extract_from_api(char: str, output_dir: Path) -> bool:
    """從 API 直接取得向量筆劃資料"""
    print(f"\n{EMOJI['extract']} 步驟 2/3: 提取筆劃 (向量來源)")
    print(f"   {EMOJI['arrow']} 字元: {char}")
    print(f"   {EMOJI['arrow']} 來源: API (原生 SVG 向量)")
    print(f"   {EMOJI['arrow']} 輸出: {output_dir}")
    print()

    try:
        print("[1/2] 抓取筆劃資料...")
        xml_data = fetch_stroke_xml(char)
        print(f"      成功取得 XML 資料")

        print("[2/2] 解析並匯出 SVG...")
        strokes = parse_stroke_xml(xml_data)
        print(f"      找到 {len(strokes)} 個筆劃")

        output_dir.mkdir(parents=True, exist_ok=True)
        created_files = export_stroke_svgs(strokes, char, output_dir)
        print(f"      匯出 {len(created_files)} 個 SVG 檔案")

        print("[3/3] 匯出 stroke dict...")
        dict_files = export_stroke_dicts(strokes, char, output_dir)
        print(f"      匯出 {len(dict_files)} 個 JSON 檔案")

        print(f"\n{EMOJI['success']} 提取完成!")
        return len(created_files) > 0

    except FetchError as e:
        print(f"\n{EMOJI['warning']} API 抓取失敗: {e}")
        print(f"   {EMOJI['arrow']} 嘗試使用 PNG 來源...")
        return run_extract_from_png(char, output_dir, require_download=False)

    except ParseError as e:
        print(f"\n{EMOJI['error']} XML 解析失敗: {e}")
        return False

    except Exception as e:
        print(f"\n{EMOJI['error']} 提取失敗: {e}")
        import traceback

        traceback.format_exc()
        return False


def run_extract_from_png(char: str, output_dir: Path, require_download: bool = True) -> bool:
    """從 PNG 檔案提取筆劃 (舊方式)"""
    if require_download and not check_downloaded(char, output_dir):
        print(f"\n{EMOJI['error']} 找不到下載的檔案")
        print(f"   {EMOJI['arrow']} 請先執行: main.py {char} download")
        return False

    print(f"\n{EMOJI['extract']} 步驟 2/3: 提取筆劃 (PNG 來源)")
    print(f"   {EMOJI['arrow']} 字元: {char}")
    print(f"   {EMOJI['arrow']} 來源: PNG (可能產生鋸齒)")
    print(f"   {EMOJI['arrow']} 輸出: {output_dir}")
    print()

    original_argv = sys.argv
    try:
        num_strokes = extract_character_strokes(char, output_dir)
        if num_strokes > 0:
            print(f"\n{EMOJI['success']} 提取完成!")
            return True
        else:
            print(f"\n{EMOJI['error']} 提取失敗")
            return False
    except Exception as e:
        logger.exception(f"Extract failed for character: {char}")
        print(f"\n{EMOJI['error']} 提取失敗: {e}")
        return False


def run_randomize(
    char: str,
    input_dir: Path,
    output_dir: Path,
    variations: int,
    rot_range: float,
    scale_min: float,
    scale_max: float,
    require_extract: bool = True,
) -> bool:
    if require_extract and not check_extracted(char, input_dir):
        print(f"\n{EMOJI['error']} 找不到提取的筆劃 SVG")
        print(f"   {EMOJI['arrow']} 請先執行: main.py {char} extract")
        return False

    print(f"\n{EMOJI['randomize']} 步驟 3/3: 隨機重組筆劃")
    print(f"   {EMOJI['arrow']} 字元: {char}")
    print(f"   {EMOJI['arrow']} 輸入: {input_dir}")
    print(f"   {EMOJI['arrow']} 輸出: {output_dir}")
    print(f"   {EMOJI['arrow']} 變化數: {variations}")
    print()

    try:
        success = randomize_character_strokes(
            char,
            input_dir,
            output_dir,
            variations,
            rot_range,
            scale_min,
            scale_max,
        )
        if success:
            print(f"\n{EMOJI['success']} 隨機化完成!")
            return True
        else:
            print(f"\n{EMOJI['error']} 隨機化失敗")
            return False
    except Exception as e:
        logger.exception(f"Randomize failed for character: {char}")
        print(f"\n{EMOJI['error']} 隨機化失敗: {e}")
        return False


def run_full_pipeline(
    char: str,
    fmt: str,
    variations: int,
    rot_range: float,
    scale_min: float,
    scale_max: float,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    variations_dir: Path = DEFAULT_VARIATIONS_DIR,
    source: str = "api",
) -> bool:
    print(f"\n{'=' * 50}")
    print(f"{EMOJI['start']} 執行完整流程")
    print(f"{'=' * 50}")
    print(f"字元: {char}")
    print(f"格式: {fmt}")
    print(f"變化數: {variations}")
    print()

    if not run_download(char, fmt, output_dir):
        return False

    # 步驟 2: 提取
    if not run_extract(char, output_dir, require_download=False, source=source):
        return False

    if not run_randomize(
        char,
        output_dir,
        variations_dir,
        variations,
        rot_range,
        scale_min,
        scale_max,
        require_extract=False,
    ):
        return False

    print(f"\n{'=' * 50}")
    print(f"{EMOJI['success']} 完整流程執行完畢!")
    print(f"{'=' * 50}")
    print("\n輸出檔案:")
    print(f"  筆順圖片: {output_dir / char}/")
    print(f"  筆劃 SVG: {output_dir / char}_stroke_*.svg")
    print(f"  變化版本: {variations_dir / char}_variation_*.svg")
    return True


def main():
    parser = argparse.ArgumentParser(
        description="統一 CLI - 整合下載、提取、隨機化三個腳本",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "character",
        nargs="?",
        help="要處理的漢字 (單一字元)",
    )

    subparsers = parser.add_subparsers(dest="command", help="子命令")

    download_parser = subparsers.add_parser(
        "download",
        help="下載筆順資源",
    )
    download_parser.add_argument(
        "--format",
        "-f",
        choices=["png", "svg", "pdf"],
        default="png",
        help="筆順字卡格式 (預設: png)",
    )
    download_parser.add_argument(
        "output_dir",
        nargs="?",
        default=str(DEFAULT_OUTPUT_DIR),
        help=f"輸出目錄 (預設: {DEFAULT_OUTPUT_DIR})",
    )

    extract_parser = subparsers.add_parser(
        "extract",
        help="提取筆劃",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    extract_parser.add_argument(
        "--output-dir",
        default=str(DEFAULT_OUTPUT_DIR),
        help=f"輸出目錄 (預設: {DEFAULT_OUTPUT_DIR})",
    )
    extract_parser.add_argument(
        "--source",
        "-s",
        choices=["api", "png"],
        default="api",
        help="資料來源: api=從網站取得向量資料(推薦), png=從已下載的 PNG 提取",
    )

    randomize_parser = subparsers.add_parser(
        "randomize",
        help="隨機重組筆劃 (需要先 extract)",
    )
    randomize_parser.add_argument(
        "--input",
        "-i",
        default=str(DEFAULT_OUTPUT_DIR),
        help=f"筆劃 SVG 目錄 (預設: {DEFAULT_OUTPUT_DIR})",
    )
    randomize_parser.add_argument(
        "--output",
        "-o",
        default=str(DEFAULT_VARIATIONS_DIR),
        help=f"輸出目錄 (預設: {DEFAULT_VARIATIONS_DIR})",
    )
    randomize_parser.add_argument(
        "--variations",
        "-v",
        type=int,
        default=DEFAULT_VARIATIONS,
        help=f"生成變化數量 (預設: {DEFAULT_VARIATIONS})",
    )
    randomize_parser.add_argument(
        "--rot-range",
        "-r",
        type=float,
        default=DEFAULT_ROTATION_RANGE,
        help=f"旋轉範圍 (度) (預設: {DEFAULT_ROTATION_RANGE})",
    )
    randomize_parser.add_argument(
        "--scale-min",
        type=float,
        default=DEFAULT_SCALE_MIN,
        help=f"最小縮放 (預設: {DEFAULT_SCALE_MIN})",
    )
    randomize_parser.add_argument(
        "--scale-max",
        type=float,
        default=DEFAULT_SCALE_MAX,
        help=f"最大縮放 (預設: {DEFAULT_SCALE_MAX})",
    )

    full_parser = subparsers.add_parser(
        "full",
        help="執行完整流程 (下載 -> 提取 -> 隨機化)",
    )
    full_parser.add_argument(
        "--format",
        "-f",
        choices=["png", "svg", "pdf"],
        default="png",
        help="筆順字卡格式 (預設: png)",
    )
    full_parser.add_argument(
        "--variations",
        "-v",
        type=int,
        default=DEFAULT_VARIATIONS,
        help=f"生成變化數量 (預設: {DEFAULT_VARIATIONS})",
    )
    full_parser.add_argument(
        "--rot-range",
        "-r",
        type=float,
        default=DEFAULT_ROTATION_RANGE,
        help=f"旋轉範圍 (度) (預設: {DEFAULT_ROTATION_RANGE})",
    )
    full_parser.add_argument(
        "--scale-min",
        type=float,
        default=DEFAULT_SCALE_MIN,
        help=f"最小縮放 (預設: {DEFAULT_SCALE_MIN})",
    )
    full_parser.add_argument(
        "--scale-max",
        type=float,
        default=DEFAULT_SCALE_MAX,
        help=f"最大縮放 (預設: {DEFAULT_SCALE_MAX})",
    )
    full_parser.add_argument(
        "--source",
        "-s",
        choices=["api", "png"],
        default="api",
        help="筆劃來源: api=從網站取得向量資料(推薦), png=從已下載的 PNG 提取",
    )

    args = parser.parse_args()

    if len(sys.argv) == 1:
        parser.print_help()
        return

    if not args.character:
        parser.error("請提供要處理的字元")

    try:
        validate_character_cli(args.character)
    except ValueError as e:
        parser.error(str(e))

    char = args.character

    if "--full" in sys.argv:
        sys.argv[sys.argv.index("--full")] = "full"
        args = parser.parse_args()

    command = args.command

    if command == "download":
        success = run_download(char, args.format, Path(args.output_dir))

    elif command == "extract":
        source = getattr(args, "source", "api")
        success = run_extract(char, Path(args.output_dir), source=source)

    elif command == "randomize":
        success = run_randomize(
            char,
            Path(args.input),
            Path(args.output),
            args.variations,
            args.rot_range,
            args.scale_min,
            args.scale_max,
        )

    elif command == "full":
        source = getattr(args, "source", "api")
        success = run_full_pipeline(
            char,
            args.format,
            args.variations,
            args.rot_range,
            args.scale_min,
            args.scale_max,
            source=source,
        )

    else:
        parser.print_help()
        return

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
