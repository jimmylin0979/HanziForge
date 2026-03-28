#!/usr/bin/env python3
"""
將筆劃資料匯出為單一 SVG 檔案

遵循現有的 export_service.py 模式，但專門用於從 API/XML 來的向量筆劃。
"""

from pathlib import Path
from typing import List

from services.svg_parser import StrokeData


# ============================================================================
# 常數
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
# 匯出器
# ============================================================================


class StrokeSvgExporter:
    """將筆劃資料匯出為 SVG 檔案"""

    def __init__(self, canvas_size: int = CANVAS_SIZE):
        self.canvas_size = canvas_size

    def export_individual(
        self,
        strokes: List[StrokeData],
        character: str,
        output_dir: Path,
    ) -> List[Path]:
        """
        將每個筆劃匯出為獨立的 SVG 檔案

        Args:
            strokes: StrokeData 列表
            character: 字元
            output_dir: 輸出目錄

        Returns:
            產生的檔案路徑列表
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        created_files = []

        for stroke in strokes:
            color = COLORS[(stroke.index - 1) % len(COLORS)]
            svg_content = self._create_svg(stroke.path_d, color)

            filename = f"{character}_stroke_{stroke.index:02d}.svg"
            filepath = output_dir / filename
            filepath.write_text(svg_content, encoding="utf-8")
            created_files.append(filepath)

        return created_files

    def export_combined(
        self,
        strokes: List[StrokeData],
        character: str,
        output_path: Path,
    ) -> Path:
        """
        將所有筆劃匯出為一個 SVG 檔案

        Args:
            strokes: StrokeData 列表
            character: 字元
            output_path: 輸出檔案路徑

        Returns:
            產生的檔案路徑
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

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(svg_content, encoding="utf-8")
        return output_path

    def _create_svg(self, path_d: str, color: str) -> str:
        """建立單一筆劃 SVG"""
        return (
            f'<svg fill="{color}" width="{self.canvas_size}" '
            f'height="{self.canvas_size}" '
            f'viewBox="0 0 {self.canvas_size} {self.canvas_size}" '
            f'xmlns="http://www.w3.org/2000/svg">'
            f'<path d="{path_d}"/>'
            f"</svg>"
        )


# ============================================================================
# 便利函數
# ============================================================================


def export_stroke_svgs(
    strokes: List[StrokeData],
    character: str,
    output_dir: Path,
) -> List[Path]:
    """
    便利函數：匯出筆劃為獨立 SVG 檔案

    Args:
        strokes: StrokeData 列表
        character: 字元
        output_dir: 輸出目錄

    Returns:
        產生的檔案路徑列表

    Example:
        >>> from services.svg_fetcher import fetch_stroke_xml
        >>> from services.svg_parser import parse_stroke_xml
        >>> from services.svg_exporter import export_stroke_svgs
        >>> xml = fetch_stroke_xml("高")
        >>> strokes = parse_stroke_xml(xml)
        >>> export_stroke_svgs(strokes, "高", Path("output"))
        [PosixPath('output/高_stroke_01.svg'), ...]
    """
    exporter = StrokeSvgExporter()
    return exporter.export_individual(strokes, character, output_dir)
