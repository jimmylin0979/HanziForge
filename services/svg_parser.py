#!/usr/bin/env python3
"""
Convert Ministry of Education XML stroke data to SVG Path format.

XML Format:
- <Word unicode="X" x="1024" y="1024"> - root element, x/y are viewBox dimensions
- <Stroke> - single stroke
- <Outline> - stroke outline
- <MoveTo x=".." y=".."/> - move to
- <LineTo flexible="false|true" x=".." y=".."/> - line, flexible=true means pen lift
- <QuadTo flexible="false|true" x1=".." x2=".." y1=".." y2=".."/> - quadratic Bezier curve

SVG Path Format:
- M x y - moveto
- L x y - lineto
- Q x1 y1 x2 y2 - quadratic bezier
- Z - closepath
"""

import re
from dataclasses import dataclass
from typing import List

from xml.etree import ElementTree as ET


# ============================================================================
# Constants
# ============================================================================

SOURCE_VIEWBOX_SIZE = 1024
TARGET_VIEWBOX_SIZE = 1024


# ============================================================================
# Data Models
# ============================================================================


@dataclass
class StrokeData:
    """Single stroke data."""

    index: int
    path_d: str
    original_width: int = SOURCE_VIEWBOX_SIZE
    original_height: int = SOURCE_VIEWBOX_SIZE


# ============================================================================
# Parser
# ============================================================================


class StrokeXmlParser:
    """
    Convert Ministry of Education XML stroke data to SVG Path format.
    """

    # Scale ratio
    SCALE = TARGET_VIEWBOX_SIZE / SOURCE_VIEWBOX_SIZE

    def __init__(self):
        pass

    def parse(self, xml_string: str) -> List[StrokeData]:
        # Remove extra whitespace and newlines
        xml_string = self._preprocess_xml(xml_string)

        # Parse XML
        root = ET.fromstring(xml_string)

        # Get viewBox dimensions, auto-detect if not available
        viewbox_width = root.get("x")
        viewbox_height = root.get("y")

        if viewbox_width is None or viewbox_height is None:
            # Auto-detect actual coordinate range
            max_coord = self._detect_max_coordinate(xml_string)
            viewbox_width = max_coord
            viewbox_height = max_coord

        viewbox_width = int(viewbox_width)
        viewbox_height = int(viewbox_height)

        # Calculate scale ratio
        self._scale_x = TARGET_VIEWBOX_SIZE / viewbox_width
        self._scale_y = TARGET_VIEWBOX_SIZE / viewbox_height

        # Parse each stroke
        strokes = []
        for i, stroke_elem in enumerate(root.findall("Stroke"), start=1):
            outline_elem = stroke_elem.find("Outline")
            if outline_elem is None:
                continue

            path_d = self._parse_outline(outline_elem)
            if path_d:
                strokes.append(
                    StrokeData(
                        index=i,
                        path_d=path_d,
                        original_width=viewbox_width,
                        original_height=viewbox_height,
                    )
                )

        return strokes

    def _preprocess_xml(self, xml_string: str) -> str:
        # Remove UTF-8 BOM if present
        if xml_string.startswith("\ufeff"):
            xml_string = xml_string[1:]

        xml_string = xml_string.replace('\\"', '"')
        xml_string = xml_string.replace("\\'", "'")
        xml_string = xml_string.replace("\\\\", "\\")
        if (xml_string.startswith('"') and xml_string.endswith('"')) or (
            xml_string.startswith("'") and xml_string.endswith("'")
        ):
            xml_string = xml_string[1:-1]
        xml_string = re.sub(r"<!--.*?-->", "", xml_string, flags=re.DOTALL)
        return xml_string

    def _detect_max_coordinate(self, xml_string: str) -> int:
        numbers = re.findall(r"[\d.]+", xml_string)
        if numbers:
            max_val = max(float(n) for n in numbers if float(n) > 0)
            return int(max_val * 1.05)
        return SOURCE_VIEWBOX_SIZE

    def _parse_outline(self, outline_elem: ET.Element) -> str | None:
        """
        Parse <Outline> element to SVG path d attribute.

        Returns:
            SVG path d string, e.g., "M 100 200 Q 150 250 200 300"
            Returns None if no valid path
        """
        parts = []
        current_x, current_y = 0.0, 0.0

        for child in outline_elem:
            tag = child.tag

            if tag == "MoveTo":
                x = float(child.get("x", 0))
                y = float(child.get("y", 0))
                current_x, current_y = self._scale(x, y)
                parts.append(f"M {current_x:.2f} {current_y:.2f}")

            elif tag == "LineTo":
                flexible = child.get("flexible", "false").lower() == "true"
                if flexible:
                    # flexible=true means pen lift, don't draw line
                    continue

                x = float(child.get("x", 0))
                y = float(child.get("y", 0))
                current_x, current_y = self._scale(x, y)
                parts.append(f"L {current_x:.2f} {current_y:.2f}")

            elif tag == "QuadTo":
                flexible = child.get("flexible", "false").lower() == "true"
                if flexible:
                    # flexible=true means pen lift, skip this curve
                    continue

                x1 = float(child.get("x1", 0))
                y1 = float(child.get("y1", 0))
                x2 = float(child.get("x2", 0))
                y2 = float(child.get("y2", 0))
                ex, ey = self._scale(x2, y2)
                cx, cy = self._scale(x1, y1)
                # SVG Q command: Q control_x control_y end_x end_y
                parts.append(f"Q {cx:.2f} {cy:.2f} {ex:.2f} {ey:.2f}")
                current_x, current_y = ex, ey

        if not parts:
            return None

        return " ".join(parts)

    def _scale(self, x: float, y: float) -> tuple[float, float]:
        """Scale coordinates to target dimensions."""
        return (x * self._scale_x, y * self._scale_y)


# ============================================================================
# Convenience Functions
# ============================================================================


def parse_stroke_xml(xml_string: str) -> List[StrokeData]:
    """
    Parse XML string to stroke data.

    This is a convenient top-level function.

    Args:
        xml_string: XML stroke data string

    Returns:
        List of StrokeData

    Example:
        >>> from services.svg_fetcher import fetch_stroke_xml
        >>> from services.svg_parser import parse_stroke_xml
        >>> xml = fetch_stroke_xml("高")
        >>> strokes = parse_stroke_xml(xml)
        >>> print(f"Found {len(strokes)} strokes")
        Found 10 strokes
    """
    parser = StrokeXmlParser()
    return parser.parse(xml_string)
