#!/usr/bin/env python3
"""
Transform engine for stroke editor.
Provides geometric transformation functions for SVG paths and stroke points.
"""

import math
import re
from typing import List, Tuple


def calculate_bounding_box(
    points: List[Tuple[float, float]],
) -> Tuple[float, float, float, float]:
    """
    Calculate bounding box for a list of points.

    Args:
        points: List of (x, y) coordinate tuples

    Returns:
        Tuple of (min_x, min_y, max_x, max_y)
    """
    if not points:
        return (0.0, 0.0, 0.0, 0.0)

    xs = [p[0] for p in points]
    ys = [p[1] for p in points]

    return (min(xs), min(ys), max(xs), max(ys))


def get_stroke_center(points: List[Tuple[float, float]]) -> Tuple[float, float]:
    """
    Calculate center point (centroid) of a single stroke.

    Args:
        points: List of (x, y) coordinate tuples

    Returns:
        Tuple of (cx, cy) representing the center
    """
    if not points:
        return (0.0, 0.0)

    xs = [p[0] for p in points]
    ys = [p[1] for p in points]

    cx = sum(xs) / len(xs)
    cy = sum(ys) / len(ys)

    return (cx, cy)


def get_multi_stroke_center(strokes: List[dict]) -> Tuple[float, float]:
    """
    Calculate overall center of multiple strokes.

    Args:
        strokes: List of stroke dicts, each containing 'points' key with list of (x, y) tuples

    Returns:
        Tuple of (cx, cy) representing the overall center of all strokes
    """
    all_points = []
    for stroke in strokes:
        points = stroke.get("points", [])
        all_points.extend(points)

    return get_stroke_center(all_points)


def parse_svg_path(path_d: str) -> List[Tuple[float, float]]:
    """
    Parse SVG path data string to list of (x, y) coordinate tuples.
    Handles M (moveto), L (lineto), and Z (closepath) commands.

    Args:
        path_d: SVG path 'd' attribute string, e.g., "M 227 39 L 227 45 L 238 61 L 239 64 Z"

    Returns:
        List of (x, y) tuples extracted from the path
    """
    # Split by command letters
    parts = re.split(r"([MLZmlz])", path_d)

    points = []
    current_x = 0.0
    current_y = 0.0

    for part in parts:
        part = part.strip()
        if not part:
            continue

        if part[0] in "Zz":
            # Z command - closepath, no coordinates
            continue

        if part[0] in "Mm":
            # M/m command - moveto
            coords_str = part[1:].strip()
            nums = coords_str.split()
            for i in range(0, len(nums), 2):
                if i + 1 < len(nums):
                    x = float(nums[i])
                    y = float(nums[i + 1])
                    # Relative M: add to current position
                    if part[0] == "m":
                        x += current_x
                        y += current_y
                    points.append((x, y))
                    current_x, current_y = x, y

        elif part[0] in "Ll":
            # L/l command - lineto
            coords_str = part[1:].strip()
            nums = coords_str.split()
            for i in range(0, len(nums), 2):
                if i + 1 < len(nums):
                    x = float(nums[i])
                    y = float(nums[i + 1])
                    # Relative L: add to current position
                    if part[0] == "l":
                        x += current_x
                        y += current_y
                    points.append((x, y))
                    current_x, current_y = x, y

    return points


def _transform_point(
    x: float,
    y: float,
    center: Tuple[float, float],
    rotation: float,
    translate_x: float,
    translate_y: float,
    mirror_h: bool,
    mirror_v: bool,
    scale_x: float = 1.0,
    scale_y: float = 1.0,
) -> Tuple[float, float]:
    """
    Apply transformations to a single point.
    Order: translate-rel -> scale -> mirror -> rotate -> translate-back

    Args:
        x, y: Original point coordinates
        center: (cx, cy) center point for rotation
        rotation: Rotation angle in degrees
        translate_x: Translation along x-axis
        translate_y: Translation along y-axis
        mirror_h: Horizontal mirror (reflect over y-axis through center)
        mirror_v: Vertical mirror (reflect over x-axis through center)
        scale_x: Scale factor for x-axis (default 1.0)
        scale_y: Scale factor for y-axis (default 1.0)

    Returns:
        Transformed (x, y) tuple
    """
    cx, cy = center

    # Step 1: Translate relative to center
    rel_x = x - cx
    rel_y = y - cy

    # Step 2: Apply scale (x and y independently)
    rel_x *= scale_x
    rel_y *= scale_y

    # Step 3: Apply mirror transformations
    if mirror_h:
        rel_x = -rel_x
    if mirror_v:
        rel_y = -rel_y

    # Step 4: Apply rotation around center
    if rotation != 0.0:
        angle_rad = math.radians(rotation)
        cos_a = math.cos(angle_rad)
        sin_a = math.sin(angle_rad)

        new_rel_x = rel_x * cos_a - rel_y * sin_a
        new_rel_y = rel_x * sin_a + rel_y * cos_a
        rel_x, rel_y = new_rel_x, new_rel_y

    # Step 5: Translate back from center and apply translation offset
    new_x = rel_x + cx + translate_x
    new_y = rel_y + cy + translate_y

    return (new_x, new_y)


def transform_path(
    path_d: str,
    center: Tuple[float, float],
    rotation: float,
    translate_x: float,
    translate_y: float,
    mirror_h: bool = False,
    mirror_v: bool = False,
    scale_x: float = 1.0,
    scale_y: float = 1.0,
) -> str:
    result_parts = []
    current_x = 0.0
    current_y = 0.0

    # Match M, L, Q, C, Z commands with their coordinates
    # Q: quadratic bezier (x1 y1 x2 y2) - control point + endpoint
    # C: cubic bezier (x1 y1 x2 y2 x3 y3) - two control points + endpoint
    pattern = r"([MLQCmlqc])\s*([\d\s.-]+)"
    matches = re.findall(pattern, path_d)

    for cmd, coords_str in matches:
        cmd_upper = cmd.upper()

        if cmd_upper == "Z":
            result_parts.append("Z")
            continue

        nums = coords_str.split()

        if cmd_upper == "M":
            # Moveto: single point
            if len(nums) >= 2:
                x = float(nums[0])
                y = float(nums[1])
                if cmd.islower():
                    x += current_x
                    y += current_y
                new_x, new_y = _transform_point(
                    x,
                    y,
                    center,
                    rotation,
                    translate_x,
                    translate_y,
                    mirror_h,
                    mirror_v,
                    scale_x,
                    scale_y,
                )
                result_parts.append(f"M {new_x:.2f} {new_y:.2f}")
                current_x, current_y = new_x, new_y

        elif cmd_upper == "L":
            # Lineto: single point
            if len(nums) >= 2:
                x = float(nums[0])
                y = float(nums[1])
                if cmd.islower():
                    x += current_x
                    y += current_y
                new_x, new_y = _transform_point(
                    x,
                    y,
                    center,
                    rotation,
                    translate_x,
                    translate_y,
                    mirror_h,
                    mirror_v,
                    scale_x,
                    scale_y,
                )
                result_parts.append(f"L {new_x:.2f} {new_y:.2f}")
                current_x, current_y = new_x, new_y

        elif cmd_upper == "Q":
            # Quadratic bezier: control point + endpoint
            if len(nums) >= 4:
                x1 = float(nums[0])
                y1 = float(nums[1])
                x2 = float(nums[2])
                y2 = float(nums[3])
                if cmd.islower():
                    x1 += current_x
                    y1 += current_y
                    x2 += current_x
                    y2 += current_y
                new_x1, new_y1 = _transform_point(
                    x1,
                    y1,
                    center,
                    rotation,
                    translate_x,
                    translate_y,
                    mirror_h,
                    mirror_v,
                    scale_x,
                    scale_y,
                )
                new_x2, new_y2 = _transform_point(
                    x2,
                    y2,
                    center,
                    rotation,
                    translate_x,
                    translate_y,
                    mirror_h,
                    mirror_v,
                    scale_x,
                    scale_y,
                )
                result_parts.append(
                    f"Q {new_x1:.2f} {new_y1:.2f} {new_x2:.2f} {new_y2:.2f}"
                )
                current_x, current_y = new_x2, new_y2

        elif cmd_upper == "C":
            # Cubic bezier: two control points + endpoint
            if len(nums) >= 6:
                x1 = float(nums[0])
                y1 = float(nums[1])
                x2 = float(nums[2])
                y2 = float(nums[3])
                x3 = float(nums[4])
                y3 = float(nums[5])
                if cmd.islower():
                    x1 += current_x
                    y1 += current_y
                    x2 += current_x
                    y2 += current_y
                    x3 += current_x
                    y3 += current_y
                new_x1, new_y1 = _transform_point(
                    x1,
                    y1,
                    center,
                    rotation,
                    translate_x,
                    translate_y,
                    mirror_h,
                    mirror_v,
                    scale_x,
                    scale_y,
                )
                new_x2, new_y2 = _transform_point(
                    x2,
                    y2,
                    center,
                    rotation,
                    translate_x,
                    translate_y,
                    mirror_h,
                    mirror_v,
                    scale_x,
                    scale_y,
                )
                new_x3, new_y3 = _transform_point(
                    x3,
                    y3,
                    center,
                    rotation,
                    translate_x,
                    translate_y,
                    mirror_h,
                    mirror_v,
                    scale_x,
                    scale_y,
                )
                result_parts.append(
                    f"C {new_x1:.2f} {new_y1:.2f} {new_x2:.2f} {new_y2:.2f} {new_x3:.2f} {new_y3:.2f}"
                )
                current_x, current_y = new_x3, new_y3

    return " ".join(result_parts)


def generate_svg_path(points: List[Tuple[float, float]]) -> str:
    """
    Convert a list of points to an SVG path string.

    Args:
        points: List of (x, y) coordinate tuples

    Returns:
        SVG path string in format "M x y L x y L x y Z"
    """
    if not points:
        return ""

    parts = []
    for i, (x, y) in enumerate(points):
        if i == 0:
            # Moveto command for first point
            parts.append(f"M {x:.2f} {y:.2f}")
        else:
            # Lineto command for subsequent points
            parts.append(f"L {x:.2f} {y:.2f}")

    # Close the path
    parts.append("Z")

    return " ".join(parts)
