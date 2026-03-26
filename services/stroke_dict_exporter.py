#!/usr/bin/env python3
"""
將筆劃資料匯出為 stroke dict JSON 格式

使用方式:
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
# 匯出器
# ============================================================================


class StrokeDictExporter:
    """將筆劃資料匯出為 stroke dict JSON"""

    def __init__(self):
        self.parser = PathParser()

    def export(
        self,
        strokes: List[StrokeData],
        character: str,
        output_dir: Path,
    ) -> List[Path]:
        """
        將每個筆劃匯出為獨立的 JSON 檔案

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
            # 將 path_d 轉換為 stroke dict
            stroke_dict = self.parser.to_stroke_dict(
                path_d=stroke.path_d,
                description=f"{character} 字第 {stroke.index} 筆",
            )

            # 輸出為 JSON 檔案
            filename = f"{character}_{stroke.index}.json"
            filepath = output_dir / filename
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(stroke_dict, f, indent=2, ensure_ascii=False)

            created_files.append(filepath)

        return created_files


# ============================================================================
# 便利函數
# ============================================================================


def export_stroke_dicts(
    strokes: List[StrokeData],
    character: str,
    output_dir: Path,
) -> List[Path]:
    """
    便利函數：匯出筆劃為 stroke dict JSON 檔案

    Args:
        strokes: StrokeData 列表
        character: 字元
        output_dir: 輸出目錄

    Returns:
        產生的檔案路徑列表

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
