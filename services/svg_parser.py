#!/usr/bin/env python3
"""
將教育部 XML 筆劃資料轉換為 SVG Path 格式

XML 格式:
- <Word unicode="X" x="1024" y="1024"> - 根元素，x/y 是 viewBox 尺寸
- <Stroke> - 單一筆劃
- <Outline> - 筆劃輪廓
- <MoveTo x=".." y=".."/> - 移動到
- <LineTo flexible="false|true" x=".." y=".."/> - 直線，flexible=true 表示提筆
- <QuadTo flexible="false|true" x1=".." x2=".." y1=".." y2=".."/> - 二次貝茲曲線

SVG Path 格式:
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
# 常數
# ============================================================================

SOURCE_VIEWBOX_SIZE = 1024
TARGET_VIEWBOX_SIZE = 1024


# ============================================================================
# 資料模型
# ============================================================================


@dataclass
class StrokeData:
    """單一筆劃資料"""

    index: int
    path_d: str
    original_width: int = SOURCE_VIEWBOX_SIZE
    original_height: int = SOURCE_VIEWBOX_SIZE


# ============================================================================
# 解析器
# ============================================================================


class StrokeXmlParser:
    """
    將教育部 XML 筆劃資料轉換為 SVG Path 格式
    """

    # 縮放比例
    SCALE = TARGET_VIEWBOX_SIZE / SOURCE_VIEWBOX_SIZE

    def __init__(self):
        pass

    def parse(self, xml_string: str) -> List[StrokeData]:
        # 移除多餘的空白和換行
        xml_string = self._preprocess_xml(xml_string)

        # 解析 XML
        root = ET.fromstring(xml_string)

        # 取得 viewBox 尺寸，如果沒有則自動偵測
        viewbox_width = root.get("x")
        viewbox_height = root.get("y")

        if viewbox_width is None or viewbox_height is None:
            # 自動偵測實際座標範圍
            max_coord = self._detect_max_coordinate(xml_string)
            viewbox_width = max_coord
            viewbox_height = max_coord

        viewbox_width = int(viewbox_width)
        viewbox_height = int(viewbox_height)

        # 計算縮放比例
        self._scale_x = TARGET_VIEWBOX_SIZE / viewbox_width
        self._scale_y = TARGET_VIEWBOX_SIZE / viewbox_height

        # 解析每個筆劃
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
        # 移除 UTF-8 BOM (如果存在)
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
        解析 <Outline> 元素為 SVG path d 屬性

        Returns:
            SVG path d 字串，如 "M 100 200 Q 150 250 200 300"
            如果沒有有效的路徑則返回 None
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
                    # flexible=true 表示提筆移動，不畫線
                    continue

                x = float(child.get("x", 0))
                y = float(child.get("y", 0))
                current_x, current_y = self._scale(x, y)
                parts.append(f"L {current_x:.2f} {current_y:.2f}")

            elif tag == "QuadTo":
                flexible = child.get("flexible", "false").lower() == "true"
                if flexible:
                    # flexible=true 表示提筆移動，跳過這個曲線
                    continue

                x1 = float(child.get("x1", 0))
                y1 = float(child.get("y1", 0))
                x2 = float(child.get("x2", 0))
                y2 = float(child.get("y2", 0))
                sx, sy = current_x, current_y
                ex, ey = self._scale(x2, y2)
                cx, cy = self._scale(x1, y1)
                # SVG Q 命令: Q control_x control_y end_x end_y
                parts.append(f"Q {cx:.2f} {cy:.2f} {ex:.2f} {ey:.2f}")
                current_x, current_y = ex, ey

        if not parts:
            return None

        return " ".join(parts)

    def _scale(self, x: float, y: float) -> tuple[float, float]:
        """縮放座標到目標尺寸"""
        return (x * self._scale_x, y * self._scale_y)


# ============================================================================
# 便利函數
# ============================================================================


def parse_stroke_xml(xml_string: str) -> List[StrokeData]:
    """
    解析 XML 字串為筆劃資料

    這是方便使用的頂層函數。

    Args:
        xml_string: XML 筆劃資料字串

    Returns:
        StrokeData 列表

    Example:
        >>> from services.svg_fetcher import fetch_stroke_xml
        >>> from services.svg_parser import parse_stroke_xml
        >>> xml = fetch_stroke_xml("高")
        >>> strokes = parse_stroke_xml(xml)
        >>> print(f"找到 {len(strokes)} 個筆劃")
        找到 10 個筆劃
    """
    parser = StrokeXmlParser()
    return parser.parse(xml_string)
