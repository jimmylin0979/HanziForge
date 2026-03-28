#!/usr/bin/env python3
"""
Export stroke data to stroke dict JSON format.

Usage:
    from services.stroke_dict_exporter import export_stroke_dicts

    strokes = parse_stroke_xml(xml)
    export_stroke_dicts(strokes, "托", Path("output"))
"""

import json
from pathlib import Path
from typing import List

from tools.stroke_generator import PathParser
from services.svg_parser import StrokeData


# ============================================================================
# Exporter
# ============================================================================


class StrokeDictExporter:
    """Export stroke data to stroke dict JSON."""

    def __init__(self):
        self.parser = PathParser()

    def export(
        self,
        strokes: List[StrokeData],
        character: str,
        output_dir: Path,
    ) -> List[Path]:
        """
        Export each stroke as individual JSON files.

        Args:
            strokes: List of StrokeData
            character: Character
            output_dir: Output directory

        Returns:
            List of created file paths
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        created_files = []

        for stroke in strokes:
            # Convert path_d to stroke dict
            stroke_dict = self.parser.to_stroke_dict(
                path_d=stroke.path_d,
                description=f"{character} stroke {stroke.index}",
            )

            # Export as JSON file
            filename = f"{character}_{stroke.index}.json"
            filepath = output_dir / filename
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(stroke_dict, f, indent=2, ensure_ascii=False)

            created_files.append(filepath)

        return created_files


# ============================================================================
# Convenience Functions
# ============================================================================


def export_stroke_dicts(
    strokes: List[StrokeData],
    character: str,
    output_dir: Path,
) -> List[Path]:
    """
    Convenience function: Export strokes as stroke dict JSON files.

    Args:
        strokes: List of StrokeData
        character: Character
        output_dir: Output directory

    Returns:
        List of created file paths

    Example:
        >>> from services.svg_fetcher import fetch_stroke_xml
        >>> from services.svg_parser import parse_stroke_xml
        >>> from services.stroke_dict_exporter import export_stroke_dicts
        >>> xml = fetch_stroke_xml("托")
        >>> strokes = parse_stroke_xml(xml)
        >>> export_stroke_dicts(strokes, "托", Path("output"))
        [PosixPath('output/托_1.json'), ...]
    """
    exporter = StrokeDictExporter()
    return exporter.export(strokes, character, output_dir)
