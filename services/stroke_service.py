#!/usr/bin/env python3
"""Stroke service for downloading and parsing stroke order data."""

import xml.etree.ElementTree as ET
import os
from pathlib import Path

# Reuse StrokeOrderDownloader from download_stroke_order.py
from download_stroke_order import StrokeOrderDownloader

# Colors from extract_strokes.py
COLORS = [
    "#000000",
    # "#FF7F00",
    # "#FFFF00",
    # "#00FF00",
    # "#00FFFF",
    # "#0000FF",
    # "#8B00FF",
    # "#FF00FF",
    # "#FF69B4",
    # "#00CED1",
]


class StrokeService:
    """
    Service for managing stroke order data.

    Provides methods to download, load, and parse stroke order information
    for Chinese characters.
    """

    def __init__(self):
        """Initialize the stroke service."""
        pass

    def download_stroke_order(self, character: str, output_dir: Path) -> bool:
        """
        Download stroke order resources for a character.

        Args:
            character: The Chinese character to download strokes for.
            output_dir: Directory to save downloaded files.

        Returns:
            True if download succeeded, False otherwise.
        """
        output_dir = Path(output_dir)
        downloader = StrokeOrderDownloader(output_dir)

        # Download SVG stroke card
        success = downloader.download_stroke_card(character, "png")

        # TODO: remove here or the logic in download_stroke_card
        # if success:
        #     # Unzip the downloaded stroke card
        #     import os
        #     import zipfile

        #     zip_path = output_dir / f"{character}_stroke_card.png.zip"
        #     if zip_path.exists():
        #         with zipfile.ZipFile(zip_path, "r") as zip_ref:
        #             zip_ref.extractall(output_dir)
        #         # Clean up zip file
        #         zip_path.unlink()

        return success

    def load_local_strokes(self, character: str, output_dir: Path) -> list[dict]:
        """
        Load stroke data from locally cached SVG files.

        Args:
            character: The Chinese character.
            output_dir: Directory containing stroke SVG files.

        Returns:
            List of stroke dictionaries with: index, path, color, rotation,
            translate_x, translate_y, mirror_h, mirror_v.
            Returns empty list if no SVG files found.
        """
        output_dir = Path(os.path.join(output_dir, character))
        svg_pattern = output_dir / f"{character}_stroke_*.svg"
        svg_files = sorted(output_dir.glob(f"{character}_stroke_*.svg"))

        strokes = []
        for svg_file in svg_files:
            stroke_data = self._parse_svg_file(svg_file)
            if stroke_data:
                strokes.append(stroke_data)

        return strokes

    def _parse_svg_file(self, svg_path: Path) -> dict | None:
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

            # Extract stroke index from filename (e.g., "龍_stroke_01.svg" -> 1)
            filename = svg_path.stem  # "龍_stroke_01"
            parts = filename.rsplit("_", 2)
            if len(parts) >= 2:
                index_str = parts[-1]  # "01"
                try:
                    index = int(index_str)
                except ValueError:
                    index = 0
            else:
                index = 0

            # Define SVG namespace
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
            return None

    def get_stroke_order(self, character: str, output_dir: Path) -> list[dict]:
        """
        Get stroke order for a character.

        First checks for local SVG files, then falls back to downloading.

        Args:
            character: The Chinese character.
            output_dir: Directory for stroke data.

        Returns:
            List of stroke dictionaries with: index, path, color, rotation,
            translate_x, translate_y, mirror_h, mirror_v.
        """
        output_dir = Path(output_dir)

        # Try to load from local files first
        strokes = self.load_local_strokes(character, output_dir)

        if strokes:
            return strokes

        # Fall back to downloading
        if self.download_stroke_order(character, output_dir):
            # Reload after download
            strokes = self.load_local_strokes(character, output_dir)

        return strokes
