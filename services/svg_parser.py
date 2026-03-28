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

        # Get viewBox dimensions from XML
        declared_viewbox_width = root.get("x")
        declared_viewbox_height = root.get("y")

        # Always detect actual coordinate range - the declared viewBox may not match
        # actual data (e.g., Ministry of Education declares 1024x1024 but coordinates
        # can go up to 1723x1882)
        actual_min, actual_max = self._detect_coordinate_range(xml_string)

        if declared_viewbox_width is None or declared_viewbox_height is None:
            # Fallback: use detected range as viewBox
            viewbox_width = actual_max
            viewbox_height = actual_max
        else:
            # Use the larger of declared viewBox or actual coordinate range
            # to ensure all strokes fit within the target viewBox
            declared_width = int(declared_viewbox_width)
            declared_height = int(declared_viewbox_height)
            viewbox_width = max(declared_width, actual_max)
            viewbox_height = max(declared_height, actual_max)

        # Calculate scale ratio to fit within target viewBox with 2% margin
        margin = 0.02
        target_with_margin = TARGET_VIEWBOX_SIZE * (1 - margin)
        self._scale_x = target_with_margin / viewbox_width
        self._scale_y = target_with_margin / viewbox_height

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
                        original_width=int(viewbox_width),
                        original_height=int(viewbox_height),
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

    def _detect_coordinate_range(self, xml_string: str) -> tuple[float, float]:
        # Find all coordinate values (x and y attributes)
        numbers = re.findall(r'(?:x|y)="([0-9.]+)"', xml_string)
        if numbers:
            coords = [float(n) for n in numbers if float(n) > 0]
            if coords:
                return (min(coords), max(coords))
        return (0.0, SOURCE_VIEWBOX_SIZE)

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
