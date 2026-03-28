#!/usr/bin/env python3
"""Randomized stroke generator - load SVG strokes and apply random transformations."""

import argparse
import os
import random
from typing import List, Tuple, Dict

import numpy as np
from xml.etree import ElementTree as ET

from constants import (
    DEFAULT_VARIATIONS,
    DEFAULT_ROTATION_RANGE,
    DEFAULT_SCALE_MIN,
    DEFAULT_SCALE_MAX,
    CANVAS_SIZE,
)
from logging_config import get_logger

logger = get_logger(__name__)


def load_stroke_svg(svg_path: str) -> Dict:
    tree = ET.parse(svg_path)
    root = tree.getroot()

    viewbox = root.get("viewBox", f"0 0 {CANVAS_SIZE} {CANVAS_SIZE}").split()
    width = int(viewbox[2])
    height = int(viewbox[3])

    paths = root.findall(".//{http://www.w3.org/2000/svg}path")

    stroke_data = {"width": width, "height": height, "paths": [], "color": None}

    for path in paths:
        d = path.get("d", "")
        fill = path.get("fill", "#000000")
        stroke_data["paths"].append({"d": d, "fill": fill})
        if stroke_data["color"] is None:
            stroke_data["color"] = fill

    return stroke_data


def generate_random_transform(
    center_x: float,
    center_y: float,
    rot_range: float = DEFAULT_ROTATION_RANGE,
    scale_min: float = DEFAULT_SCALE_MIN,
    scale_max: float = DEFAULT_SCALE_MAX,
) -> Tuple[float, float, float, float]:
    angle = random.uniform(-rot_range, rot_range)
    scale = random.uniform(scale_min, scale_max)
    translate_x = random.uniform(-5, 5)
    translate_y = random.uniform(-5, 5)

    return scale, angle, translate_x, translate_y


def apply_transform_to_stroke(
    stroke_data: Dict, scale: float, angle_deg: float, tx: float, ty: float
) -> Dict:
    width = stroke_data["width"]
    height = stroke_data["height"]
    cx = width / 2
    cy = height / 2

    transformed = {
        "width": width,
        "height": height,
        "paths": [],
        "color": stroke_data["color"],
    }

    for path in stroke_data["paths"]:
        new_d = _transform_path_simple(path["d"], cx, cy, scale, angle_deg, tx, ty)
        transformed["paths"].append({"d": new_d, "fill": path["fill"]})

    return transformed


def _transform_point(
    x: float, y: float, cx: float, cy: float, scale: float, angle_deg: float
) -> Tuple[float, float]:
    x = cx + (x - cx) * scale
    y = cy + (y - cy) * scale

    angle_rad = np.radians(angle_deg)
    cos_a = np.cos(angle_rad)
    sin_a = np.sin(angle_rad)

    new_x = cx + (x - cx) * cos_a - (y - cy) * sin_a
    new_y = cy + (x - cx) * sin_a + (y - cy) * cos_a

    return new_x, new_y


def _transform_path_simple(
    path_d: str,
    cx: float,
    cy: float,
    scale: float,
    angle_deg: float,
    tx: float,
    ty: float,
) -> str:
    import re

    result_parts = []
    current_x = 0.0
    current_y = 0.0

    pattern = r"([MLZmlz])\s*([\d\s.-]*)"
    matches = re.findall(pattern, path_d)

    for cmd, coords_str in matches:
        if cmd in "Zz":
            result_parts.append("Z")
            continue

        nums = coords_str.split()
        for i in range(0, len(nums), 2):
            if i + 1 < len(nums):
                x = float(nums[i])
                y = float(nums[i + 1])

                if cmd == "m":
                    x += current_x
                    y += current_y
                elif cmd == "l":
                    x += current_x
                    y += current_y

                new_x, new_y = _transform_point(x, y, cx, cy, scale, angle_deg)
                new_x += tx
                new_y += ty

                cmd_str = "M" if cmd in "Mm" else "L"
                result_parts.append(f"{cmd_str} {new_x:.2f} {new_y:.2f}")
                current_x, current_y = new_x, new_y

    return " ".join(result_parts)


def combine_strokes_to_svg(strokes: List[Dict], output_path: str):
    width = CANVAS_SIZE
    height = CANVAS_SIZE

    svg_content = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" 
     xmlns="http://www.w3.org/2000/svg">
'''
    for stroke in strokes:
        for path in stroke["paths"]:
            svg_content += f'  <path d="{path["d"]}" fill="{path["fill"]}"/>\n'

    svg_content += "</svg>"

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(svg_content)


def detect_stroke_count(stroke_dir: str, char: str) -> int:
    count = 0
    for i in range(1, 100):
        svg_path = os.path.join(stroke_dir, f"{char}_stroke_{i:02d}.svg")
        if os.path.exists(svg_path):
            count += 1
        else:
            break
    return count


def load_all_strokes(stroke_dir: str, char: str, num_strokes: int) -> List[Dict]:
    strokes = []
    for i in range(1, num_strokes + 1):
        svg_path = os.path.join(stroke_dir, f"{char}_stroke_{i:02d}.svg")
        if not os.path.exists(svg_path):
            logger.warning(f"Cannot find: {svg_path}")
            continue

        stroke_data = load_stroke_svg(svg_path)
        strokes.append(stroke_data)
        logger.info(
            f"Loaded stroke {i}: {len(stroke_data['paths'])} paths, color={stroke_data['color']}"
        )

    return strokes


def generate_variations(
    strokes: List[Dict],
    char: str,
    output_dir: str,
    num_variations: int,
    rot_range: float = DEFAULT_ROTATION_RANGE,
    scale_min: float = DEFAULT_SCALE_MIN,
    scale_max: float = DEFAULT_SCALE_MAX,
):
    os.makedirs(output_dir, exist_ok=True)

    for v in range(1, num_variations + 1):
        logger.info(f"Generating variation {v}/{num_variations}")

        transformed_strokes = []

        for i, stroke in enumerate(strokes):
            scale, angle, tx, ty = generate_random_transform(
                CANVAS_SIZE / 2, CANVAS_SIZE / 2, rot_range, scale_min, scale_max
            )

            transformed = apply_transform_to_stroke(stroke, scale, angle, tx, ty)
            transformed_strokes.append(transformed)

            logger.debug(
                f"Stroke {i + 1}: scale={scale:.2f}, angle={angle:.1f}°, tx={tx:.1f}, ty={ty:.1f}"
            )

        output_path = os.path.join(output_dir, f"{char}_variation_{v:02d}.svg")
        combine_strokes_to_svg(transformed_strokes, output_path)
        logger.info(f"Generated variation {v}: {os.path.basename(output_path)}")

    logger.info(f"Complete! Generated {num_variations} variations")


def randomize_character_strokes(
    character: str,
    input_dir: str,
    output_dir: str,
    num_variations: int = DEFAULT_VARIATIONS,
    rot_range: float = DEFAULT_ROTATION_RANGE,
    scale_min: float = DEFAULT_SCALE_MIN,
    scale_max: float = DEFAULT_SCALE_MAX,
) -> bool:
    num_strokes = detect_stroke_count(input_dir, character)
    if num_strokes == 0:
        logger.error(f"No stroke files found for character: {character}")
        return False

    logger.info(f"Detected {num_strokes} strokes for character: {character}")

    logger.info("Loading strokes...")
    strokes = load_all_strokes(input_dir, character, num_strokes)

    if not strokes:
        logger.error("No stroke files loaded")
        return False

    logger.info(f"Successfully loaded {len(strokes)} strokes")

    generate_variations(
        strokes,
        character,
        output_dir,
        num_variations,
        rot_range,
        scale_min,
        scale_max,
    )

    return True


def main():
    parser = argparse.ArgumentParser(description="Randomized stroke generator")
    parser.add_argument(
        "character",
        type=str,
        help="Chinese character to process",
    )
    parser.add_argument(
        "--input",
        "-i",
        type=str,
        default="output",
        help="Stroke SVG file directory (default: output)",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=str,
        default="variations",
        help="Output directory (default: variations)",
    )
    parser.add_argument(
        "--num-strokes",
        "-n",
        type=int,
        default=None,
        help="Number of strokes (default: auto-detect)",
    )
    parser.add_argument(
        "--variations",
        "-v",
        type=int,
        default=DEFAULT_VARIATIONS,
        help=f"Number of variations to generate (default: {DEFAULT_VARIATIONS})",
    )
    parser.add_argument(
        "--rot-range",
        "-r",
        type=float,
        default=DEFAULT_ROTATION_RANGE,
        help=f"Rotation range in degrees (default: {DEFAULT_ROTATION_RANGE})",
    )
    parser.add_argument(
        "--scale-min",
        type=float,
        default=DEFAULT_SCALE_MIN,
        help=f"Minimum scale (default: {DEFAULT_SCALE_MIN})",
    )
    parser.add_argument(
        "--scale-max",
        type=float,
        default=DEFAULT_SCALE_MAX,
        help=f"Maximum scale (default: {DEFAULT_SCALE_MAX})",
    )

    args = parser.parse_args()

    input_dir = args.input
    output_dir = args.output
    char = args.character

    num_strokes = args.num_strokes
    if num_strokes is None:
        num_strokes = detect_stroke_count(input_dir, char)
        if num_strokes == 0:
            logger.error(f"Cannot find {char}_stroke_*.svg in {input_dir}")
            return

    logger.info("=" * 50)
    logger.info("Randomized stroke generator")
    logger.info("=" * 50)
    logger.info(f"Character: {char}")
    logger.info(f"Input directory: {input_dir}")
    logger.info(f"Output directory: {output_dir}")
    logger.info(f"Number of strokes: {num_strokes}")
    logger.info(f"Number of variations: {args.variations}")
    logger.info(f"Rotation range: ±{args.rot_range}°")
    logger.info(f"Scale range: {args.scale_min} - {args.scale_max}")
    logger.info("=" * 50)

    logger.info("\nLoading strokes...")
    strokes = load_all_strokes(input_dir, char, num_strokes)

    if not strokes:
        logger.error("No stroke files found")
        return

    logger.info(f"\nSuccessfully loaded {len(strokes)} strokes")

    generate_variations(
        strokes,
        char,
        output_dir,
        args.variations,
        args.rot_range,
        args.scale_min,
        args.scale_max,
    )


if __name__ == "__main__":
    main()
