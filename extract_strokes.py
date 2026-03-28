#!/usr/bin/env python3
"""Extract strokes from PNG files using image comparison."""

import argparse
from pathlib import Path
from typing import Callable, Optional

import cv2
import numpy as np

from constants import COLORS, CANVAS_SIZE
from logging_config import get_logger

logger = get_logger(__name__)


def find_diff(prev_img: np.ndarray, curr_img: np.ndarray) -> np.ndarray:
    if len(prev_img.shape) == 3 and prev_img.shape[2] == 4:
        alpha_prev = prev_img[:, :, 3]
        alpha_curr = curr_img[:, :, 3]
    else:
        alpha_prev = (
            cv2.cvtColor(prev_img, cv2.COLOR_BGR2GRAY)
            if len(prev_img.shape) == 3
            else prev_img
        )
        alpha_curr = (
            cv2.cvtColor(curr_img, cv2.COLOR_BGR2GRAY)
            if len(curr_img.shape) == 3
            else curr_img
        )

    _, binary_prev = cv2.threshold(alpha_prev, 127, 255, cv2.THRESH_BINARY)
    _, binary_curr = cv2.threshold(alpha_curr, 127, 255, cv2.THRESH_BINARY)

    diff = cv2.absdiff(binary_curr, binary_prev)
    kernel = np.ones((3, 3), np.uint8)
    diff = cv2.morphologyEx(diff, cv2.MORPH_CLOSE, kernel)

    return diff


def create_colored_stroke(diff_mask: np.ndarray, color_hex: str, output_path: Path):
    contours, _ = cv2.findContours(
        diff_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    paths_data = []
    for contour in contours:
        if cv2.contourArea(contour) < 10:
            continue
        epsilon = 0.5
        approx = cv2.approxPolyDP(contour, epsilon, True)
        if len(approx) < 3:
            continue
        d = f"M {approx[0][0][0]} {approx[0][0][1]}"
        for point in approx[1:]:
            d += f" L {point[0][0]} {point[0][1]}"
        d += " Z"
        paths_data.append(d)

    if not paths_data:
        return 0

    svg_content = f'<svg fill="{color_hex}" width="{CANVAS_SIZE}" height="{CANVAS_SIZE}" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {CANVAS_SIZE} {CANVAS_SIZE}">'
    for path_d in paths_data:
        svg_content += f'<path d="{path_d}"/>\n'
    svg_content += "</svg>"
    output_path.write_text(svg_content, encoding="utf-8")
    return len(contours)


def extract_character_strokes(
    character: str,
    output_dir: Path,
    progress_callback: Optional[Callable[[dict], None]] = None,
) -> bool:
    """
    Extract strokes from PNG files using image differencing.

    Args:
        character: The Chinese character to extract strokes for.
        output_dir: Directory containing PNG files and where SVG output will be saved.
        progress_callback: Optional callback function for progress updates.
            Receives dict with: event, stage, step, total_steps, percent, message

    Returns:
        True if extraction succeeded, False otherwise.
    """
    char = character
    png_dir = output_dir / char
    output_dir.mkdir(exist_ok=True)

    prefix = str(char.encode("utf-16-be").hex())
    png_files = sorted(png_dir.glob(f"{prefix}_*.png"))

    if not png_files:
        logger.error(f"Cannot find {png_dir}/{prefix}_*.png")
        return False
    num_strokes = len(png_files)
    logger.info(f"Found {num_strokes} strokes for character: {character}")
    logger.info("Using converted PNG files (RGBA)...")

    pngs = []
    for i in range(1, num_strokes + 1):
        png_path = png_dir / f"{prefix}_{i:02d}.png"
        if png_path.exists():
            img = cv2.imread(str(png_path), cv2.IMREAD_UNCHANGED)
            if img is None:
                logger.error(f"Failed to read image: {png_path}")
                return 0
            pngs.append(img)
            logger.debug(f"Loaded: {png_path.name} (shape={img.shape})")
        else:
            logger.error(f"Cannot find: {png_path}")
            return False

    logger.info("Comparing differences...")
    for i in range(num_strokes):
        output_path = (
            output_dir / f"{character}" / f"{character}_stroke_{i + 1:02d}.svg"
        )

        if i == 0:
            alpha = pngs[0][:, :, 3] if len(pngs[0].shape) == 3 else pngs[0]
            _, binary = cv2.threshold(alpha, 127, 255, cv2.THRESH_BINARY)
            diff_mask = binary
        else:
            diff_mask = find_diff(pngs[i - 1], pngs[i])

        num_contours = create_colored_stroke(
            diff_mask, COLORS[i % len(COLORS)], output_path
        )
        pixel_count = cv2.countNonZero(diff_mask)
        logger.info(
            f"Extracted stroke {i + 1}: {output_path.name} (pixels: {pixel_count}, contours: {num_contours})"
        )

        if pixel_count == 0:
            logger.warning(f"Stroke {i + 1} has no difference region!")

        if progress_callback:
            progress_callback(
                {
                    "event": "progress",
                    "stage": "extract",
                    "step": i + 1,
                    "total_steps": num_strokes,
                    "percent": ((i + 1) / num_strokes) * 100.0,
                    "message": f"Stroke {i + 1}/{num_strokes}",
                }
            )

    logger.info("Extraction complete")
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Extract stroke differences using image comparison"
    )
    parser.add_argument("character", help="Chinese character to extract strokes from")
    parser.add_argument(
        "--output-dir", default="output", help="Output directory (default: output)"
    )
    args = parser.parse_args()

    extract_character_strokes(args.character, Path(args.output_dir))


if __name__ == "__main__":
    main()
