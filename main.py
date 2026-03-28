#!/usr/bin/env python3
"""
Unified CLI interface for character decomposition.

Integrates download, extract, and randomize operations into a single CLI.

Usage:
    main.py <character> download [--format png|svg|pdf] [output_dir]
    main.py <character> extract [--output-dir dir] [--source api|png]
    main.py <character> randomize [--input dir] [--output dir] [-v N] [--rot-range N] [--scale-min N] [--scale-max N]
    main.py <character> --full [--format png] [--variations N] [--source api|png]
"""

import argparse
import os
import sys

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


def validate_character_cli(char: str) -> None:
    if not char:
        raise ValueError("Character is required")
    if len(char) != 1:
        raise ValueError(f"Single character expected, got: '{char}'")
    validate_character(char)


def check_downloaded(char: str, output_dir: str) -> bool:
    png_dir = os.path.join(output_dir, char)
    if not os.path.exists(png_dir):
        return False
    png_files = [f for f in os.listdir(png_dir) if f.endswith(".png")]
    return len(png_files) > 0


def check_extracted(char: str, output_dir: str) -> bool:
    svg_files = [f for f in os.listdir(output_dir) if f.startswith(f"{char}_stroke_") and f.endswith(".svg")]
    return len(svg_files) > 0


def run_download(char: str, fmt: str, output_dir: str) -> bool:
    logger.info("Step 1/3: Download stroke resources")
    logger.info(f"   Character: {char}")
    logger.info(f"   Format: {fmt}")
    logger.info(f"   Output: {output_dir}")

    try:
        downloader = StrokeOrderDownloader(output_dir)

        logger.info(f"[1/2] Downloading stroke card ({fmt})...")
        downloader.download_stroke_card(char, fmt)
        logger.info("[2/2] Downloading character image...")
        downloader.download_char_image(char)

        if check_downloaded(char, output_dir):
            logger.info("Download complete!")
            return True
        else:
            logger.warning("Download may have failed, please check network connection")
            return False

    except Exception as e:
        logger.exception(f"Download failed for character: {char}")
        logger.error(f"Download failed: {e}")
        return False


def run_extract(char: str, output_dir: str, require_download: bool = True, source: str = "api") -> bool:
    """Execute stroke extraction."""
    if source == "api":
        return run_extract_from_api(char, output_dir)
    else:
        return run_extract_from_png(char, output_dir, require_download)


def run_extract_from_api(char: str, output_dir: str) -> bool:
    """Extract vector stroke data directly from API."""
    logger.info("Step 2/3: Extract strokes (vector source)")
    logger.info(f"   Character: {char}")
    logger.info("   Source: API (native SVG vector)")
    logger.info(f"   Output: {output_dir}")

    try:
        logger.info("[1/2] Fetching stroke data...")
        xml_data = fetch_stroke_xml(char)
        logger.info("      Successfully retrieved XML data")

        logger.info("[2/2] Parsing and exporting SVG...")
        strokes = parse_stroke_xml(xml_data)
        logger.info(f"      Found {len(strokes)} strokes")

        os.makedirs(output_dir, exist_ok=True)
        created_files = export_stroke_svgs(strokes, char, output_dir)
        logger.info(f"      Exported {len(created_files)} SVG files")

        logger.info("[3/3] Exporting stroke dict...")
        dict_files = export_stroke_dicts(strokes, char, output_dir)
        logger.info(f"      Exported {len(dict_files)} JSON files")

        logger.info("Extraction complete!")
        return len(created_files) > 0

    except FetchError as e:
        logger.warning(f"API fetch failed: {e}, trying PNG source...")
        return run_extract_from_png(char, output_dir, require_download=False)

    except ParseError as e:
        logger.error(f"XML parsing failed: {e}")
        return False

    except Exception:
        logger.exception(f"Extraction failed for character: {char}")
        return False


def run_extract_from_png(char: str, output_dir: str, require_download: bool = True) -> bool:
    """Extract strokes from PNG files (legacy method)."""
    if require_download and not check_downloaded(char, output_dir):
        logger.error("Downloaded files not found")
        logger.info(f"Please run first: main.py {char} download")
        return False

    logger.info("Step 2/3: Extract strokes (PNG source)")
    logger.info(f"   Character: {char}")
    logger.info("   Source: PNG (may produce jagged edges)")
    logger.info(f"   Output: {output_dir}")

    try:
        num_strokes = extract_character_strokes(char, output_dir)
        if num_strokes > 0:
            logger.info("Extraction complete!")
            return True
        else:
            logger.error("Extraction failed")
            return False
    except Exception:
        logger.exception(f"Extract failed for character: {char}")
        return False


def run_randomize(
    char: str,
    input_dir: str,
    output_dir: str,
    variations: int,
    rot_range: float,
    scale_min: float,
    scale_max: float,
    require_extract: bool = True,
) -> bool:
    if require_extract and not check_extracted(char, input_dir):
        logger.error("Extracted stroke SVG not found")
        logger.info(f"Please run first: main.py {char} extract")
        return False

    logger.info("Step 3/3: Randomize strokes")
    logger.info(f"   Character: {char}")
    logger.info(f"   Input: {input_dir}")
    logger.info(f"   Output: {output_dir}")
    logger.info(f"   Variations: {variations}")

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
            logger.info("Randomization complete!")
            return True
        else:
            logger.error("Randomization failed")
            return False
    except Exception:
        logger.exception(f"Randomize failed for character: {char}")
        return False


def run_full_pipeline(
    char: str,
    fmt: str,
    variations: int,
    rot_range: float,
    scale_min: float,
    scale_max: float,
    output_dir: str = DEFAULT_OUTPUT_DIR,
    variations_dir: str = DEFAULT_VARIATIONS_DIR,
    source: str = "api",
) -> bool:
    logger.info("Running full pipeline")
    logger.info(f"Character: {char}")
    logger.info(f"Format: {fmt}")
    logger.info(f"Variations: {variations}")

    if not run_download(char, fmt, output_dir):
        return False

    # Step 2: Extract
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

    logger.info("Full pipeline complete!")
    logger.info("Output files:")
    logger.info(f"  Stroke images: {output_dir / char}/")
    logger.info(f"  Stroke SVGs: {output_dir / char}_stroke_*.svg")
    logger.info(f"  Variations: {variations_dir / char}_variation_*.svg")
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Unified CLI - integrates download, extract, and randomize scripts",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "character",
        nargs="?",
        help="Chinese character to process (single character)",
    )

    subparsers = parser.add_subparsers(dest="command", help="subcommands")

    download_parser = subparsers.add_parser(
        "download",
        help="Download stroke order resources",
    )
    download_parser.add_argument(
        "--format",
        "-f",
        choices=["png", "svg", "pdf"],
        default="png",
        help="Stroke card format (default: png)",
    )
    download_parser.add_argument(
        "output_dir",
        nargs="?",
        default=str(DEFAULT_OUTPUT_DIR),
        help=f"Output directory (default: {DEFAULT_OUTPUT_DIR})",
    )

    extract_parser = subparsers.add_parser(
        "extract",
        help="Extract strokes",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    extract_parser.add_argument(
        "--output-dir",
        default=str(DEFAULT_OUTPUT_DIR),
        help=f"Output directory (default: {DEFAULT_OUTPUT_DIR})",
    )
    extract_parser.add_argument(
        "--source",
        "-s",
        choices=["api", "png"],
        default="api",
        help="Data source: api=vector from website (recommended), png=from downloaded PNG",
    )

    randomize_parser = subparsers.add_parser(
        "randomize",
        help="Randomize strokes (requires extract first)",
    )
    randomize_parser.add_argument(
        "--input",
        "-i",
        default=str(DEFAULT_OUTPUT_DIR),
        help=f"Stroke SVG directory (default: {DEFAULT_OUTPUT_DIR})",
    )
    randomize_parser.add_argument(
        "--output",
        "-o",
        default=str(DEFAULT_VARIATIONS_DIR),
        help=f"Output directory (default: {DEFAULT_VARIATIONS_DIR})",
    )
    randomize_parser.add_argument(
        "--variations",
        "-v",
        type=int,
        default=DEFAULT_VARIATIONS,
        help=f"Number of variations to generate (default: {DEFAULT_VARIATIONS})",
    )
    randomize_parser.add_argument(
        "--rot-range",
        "-r",
        type=float,
        default=DEFAULT_ROTATION_RANGE,
        help=f"Rotation range in degrees (default: {DEFAULT_ROTATION_RANGE})",
    )
    randomize_parser.add_argument(
        "--scale-min",
        type=float,
        default=DEFAULT_SCALE_MIN,
        help=f"Minimum scale (default: {DEFAULT_SCALE_MIN})",
    )
    randomize_parser.add_argument(
        "--scale-max",
        type=float,
        default=DEFAULT_SCALE_MAX,
        help=f"Maximum scale (default: {DEFAULT_SCALE_MAX})",
    )

    full_parser = subparsers.add_parser(
        "full",
        help="Run full pipeline (download -> extract -> randomize)",
    )
    full_parser.add_argument(
        "--format",
        "-f",
        choices=["png", "svg", "pdf"],
        default="png",
        help="Stroke card format (default: png)",
    )
    full_parser.add_argument(
        "--variations",
        "-v",
        type=int,
        default=DEFAULT_VARIATIONS,
        help=f"Number of variations to generate (default: {DEFAULT_VARIATIONS})",
    )
    full_parser.add_argument(
        "--rot-range",
        "-r",
        type=float,
        default=DEFAULT_ROTATION_RANGE,
        help=f"Rotation range in degrees (default: {DEFAULT_ROTATION_RANGE})",
    )
    full_parser.add_argument(
        "--scale-min",
        type=float,
        default=DEFAULT_SCALE_MIN,
        help=f"Minimum scale (default: {DEFAULT_SCALE_MIN})",
    )
    full_parser.add_argument(
        "--scale-max",
        type=float,
        default=DEFAULT_SCALE_MAX,
        help=f"Maximum scale (default: {DEFAULT_SCALE_MAX})",
    )
    full_parser.add_argument(
        "--source",
        "-s",
        choices=["api", "png"],
        default="api",
        help="Stroke source: api=vector from website (recommended), png=from downloaded PNG",
    )

    args = parser.parse_args()

    if len(sys.argv) == 1:
        parser.print_help()
        return

    if not args.character:
        parser.error("Character is required")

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
        success = run_download(char, args.format, args.output_dir)

    elif command == "extract":
        source = getattr(args, "source", "api")
        success = run_extract(char, args.output_dir, source=source)

    elif command == "randomize":
        success = run_randomize(
            char,
            args.input,
            args.output,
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
