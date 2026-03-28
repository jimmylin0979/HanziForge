#!/usr/bin/env python3
"""
Export stroke data to individual SVG files.

Follows the existing export_service.py pattern, but specifically designed
for vector strokes from API/XML sources.
"""

import os
from typing import List

from services.svg_parser import StrokeData


# ============================================================================
# Constants
# ============================================================================

CANVAS_SIZE = 1024
COLORS = [
    "#FF0000",
    "#FF7F00",
    "#FFFF00",
    "#00FF00",
    "#00FFFF",
    "#0000FF",
    "#8B00FF",
    "#FF00FF",
    "#FF69B4",
    "#00CED1",
]


# ============================================================================
# Exporter
# ============================================================================


class StrokeSvgExporter:
    """Export stroke data to SVG files."""

    def __init__(self, canvas_size: int = CANVAS_SIZE):
        self.canvas_size = canvas_size

    def export_individual(
        self,
        strokes: List[StrokeData],
        character: str,
        output_dir: str,
    ) -> List[str]:
        """
        Export each stroke as individual SVG files.

        Args:
            strokes: List of StrokeData
            character: Character
            output_dir: Output directory

        Returns:
            List of created file paths
        """
        os.makedirs(output_dir, exist_ok=True)
        character_dir = os.path.join(output_dir, character)
        os.makedirs(character_dir, exist_ok=True)
        created_files = []

        for stroke in strokes:
            color = COLORS[(stroke.index - 1) % len(COLORS)]
            svg_content = self._create_svg(stroke.path_d, color)

            filename = f"{character}_stroke_{stroke.index:02d}.svg"
            filepath = os.path.join(character_dir, filename)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(svg_content)
            created_files.append(filepath)

        return created_files

    def export_combined(
        self,
        strokes: List[StrokeData],
        character: str,
        output_path: str,
    ) -> str:
        """
        Export all strokes as a single SVG file.

        Args:
            strokes: List of StrokeData
            character: Character
            output_path: Output file path

        Returns:
            Path to created file
        """
        path_elements = []
        for stroke in strokes:
            color = COLORS[(stroke.index - 1) % len(COLORS)]
            path_elements.append(f'<path d="{stroke.path_d}" fill="{color}"/>')

        svg_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg width="{self.canvas_size}" height="{self.canvas_size}" 
     viewBox="0 0 {self.canvas_size} {self.canvas_size}"
     xmlns="http://www.w3.org/2000/svg">
{chr(10).join(f"  {p}" for p in path_elements)}
</svg>"""

        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(svg_content)
        return output_path

    def _create_svg(self, path_d: str, color: str) -> str:
        """Create single stroke SVG."""
        return (
            f'<svg fill="{color}" width="{self.canvas_size}" '
            f'height="{self.canvas_size}" '
            f'viewBox="0 0 {self.canvas_size} {self.canvas_size}" '
            f'xmlns="http://www.w3.org/2000/svg">'
            f'<path d="{path_d}"/>'
            f"</svg>"
        )


# ============================================================================
# Convenience Functions
# ============================================================================


def export_stroke_svgs(
    strokes: List[StrokeData],
    character: str,
    output_dir: str,
) -> List[str]:
    """
    Convenience function: Export strokes as individual SVG files.

    Args:
        strokes: List of StrokeData
        character: Character
        output_dir: Output directory

    Returns:
        List of created file paths

    Example:
        >>> from services.svg_fetcher import fetch_stroke_xml
        >>> from services.svg_parser import parse_stroke_xml
        >>> from services.svg_exporter import export_stroke_svgs
        >>> xml = fetch_stroke_xml("高")
        >>> strokes = parse_stroke_xml(xml)
        >>> export_stroke_svgs(strokes, "高", "output")
        ['output/高_stroke_01.svg', ...]
    """
    exporter = StrokeSvgExporter()
    return exporter.export_individual(strokes, character, output_dir)
