#!/usr/bin/env python3
"""Stroke service for downloading and parsing stroke order data."""

import os
import re
import xml.etree.ElementTree as ET
from typing import Callable, Optional

from download_stroke_order import StrokeOrderDownloader
from constants import COLORS
from logging_config import get_logger

logger = get_logger(__name__)


# Scale factor: SVG exporter uses 1024, but API canvas uses 540
SOURCE_CANVAS_SIZE = 1024
TARGET_CANVAS_SIZE = 540


def _scale_path_coordinates(path_data: str) -> str:
    """Scale path coordinates from 1024 to 540."""
    scale = TARGET_CANVAS_SIZE / SOURCE_CANVAS_SIZE

    def replace_number(match):
        num = float(match.group())
        return str(round(num * scale, 2))

    return re.sub(r"-?\d+\.?\d*", replace_number, path_data)


class StrokeService:
    """
    Service for managing stroke order data.

    Provides methods to download, load, and parse stroke order information
    for Chinese characters.
    """

    def __init__(self):
        """Initialize the stroke service."""
        pass

    def download_stroke_order(
        self,
        character: str,
        output_dir: str,
        progress_callback: Optional[Callable[[dict], None]] = None,
    ) -> bool:
        """
        Download stroke order resources for a character.

        Args:
            character: The Chinese character to download strokes for.
            output_dir: Directory to save downloaded files.
            progress_callback: Optional callback for progress updates.

        Returns:
            True if download succeeded, False otherwise.
        """
        downloader = StrokeOrderDownloader(output_dir, progress_callback)

        logger.info(f"Downloading stroke order for character: {character}")
        success = downloader.download_stroke_card(character, "png")

        return success

    def load_local_strokes(self, character: str, output_dir: str) -> list[dict]:
        try:
            stroke_dir = os.path.join(output_dir, character)
            svg_files = sorted(
                f for f in os.listdir(stroke_dir) if f.startswith(f"{character}_stroke_") and f.endswith(".svg")
            )

            logger.debug(f"Loading {len(svg_files)} strokes for character: {character}")

            strokes = []
            for svg_file in svg_files:
                svg_path = os.path.join(stroke_dir, svg_file)
                stroke_data = self._parse_svg_file(svg_path)
                if stroke_data:
                    strokes.append(stroke_data)
        except Exception as e:
            logger.warning(f"Failed to load local strokes for {character}: {e}")
            strokes = []

        return strokes

    def _parse_svg_file(self, svg_path: str) -> dict | None:
        """
        Parse a single SVG file to extract path data.

        Args:
            svg_path: Path to the SVG file.

        Returns:
            Stroke dictionary or None if parsing failed.
        """
        try:
            tree = ET.parse(svg_path)
            root = tree.getroot()

            filename = os.path.splitext(os.path.basename(svg_path))[0]
            parts = filename.rsplit("_", 2)
            if len(parts) >= 2:
                index_str = parts[-1]
                try:
                    index = int(index_str)
                except ValueError:
                    index = 0
            else:
                index = 0

            ns = {"svg": "http://www.w3.org/2000/svg"}

            # Find path elements
            paths = root.findall(".//svg:path", ns)
            if not paths:
                # Try without namespace (some SVGs don't use it)
                paths = root.findall(".//path")

            path_data = ""
            fill_color = COLORS[index % len(COLORS)]

            if paths:
                path_elem = paths[0]
                path_data = path_elem.get("d", "")
                path_data = _scale_path_coordinates(path_data)
                fill_color = path_elem.get("fill", fill_color)

            return {
                "index": index,
                "path": path_data,
                "color": fill_color,
                "rotation": 0,
                "translate_x": 0,
                "translate_y": 0,
                "mirror_h": False,
                "mirror_v": False,
            }

        except Exception:
            logger.warning(f"Failed to parse SVG file: {svg_path}")
            return None

    def get_stroke_order(self, character: str, output_dir: str) -> list[dict]:
        strokes = self.load_local_strokes(character, output_dir)

        if strokes:
            logger.debug(f"Found {len(strokes)} local strokes for: {character}")
            return strokes

        logger.info(f"No local strokes found, downloading for: {character}")
        if self.download_stroke_order(character, output_dir):
            strokes = self.load_local_strokes(character, output_dir)

        return strokes
