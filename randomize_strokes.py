#!/usr/bin/env python3
"""
隨機重組筆劃生成器
- 載入現有的筆劃 SVG
- 對每個筆劃應用隨機變換（旋轉、縮放）
- 重新組合成完整文字
"""

import random
import math
import re
from pathlib import Path
from typing import List, Tuple, Dict
from xml.etree import ElementTree as ET
import argparse

# 預設參數
DEFAULT_ROTATION_RANGE = 15  # 度
DEFAULT_SCALE_MIN = 0.8
DEFAULT_SCALE_MAX = 1.2
DEFAULT_VARIATIONS = 10
VIEWBOX_SIZE = 540


def transform_point(
    point: Tuple[float, float], cx: float, cy: float, scale: float, angle_deg: float
) -> Tuple[float, float]:
    """對單一點進行變換：先縮放，再旋轉"""
    x, y = point

    # 先相對於中心點進行縮放
    x = cx + (x - cx) * scale
    y = cy + (y - cy) * scale

    # 再旋轉
    angle_rad = math.radians(angle_deg)
    cos_a = math.cos(angle_rad)
    sin_a = math.sin(angle_rad)

    # 旋轉公式
    new_x = cx + (x - cx) * cos_a - (y - cy) * sin_a
    new_y = cy + (x - cx) * sin_a + (y - cy) * cos_a

    return (new_x, new_y)


def parse_svg_path(path_d: str) -> List[Tuple[str, List[float]]]:
    """解析 SVG path 成命令和座標"""
    # 使用更精確的正則表達式
    result = []
    # 分割命令和數字
    parts = re.split(r"([MLHZmlhz])", path_d)

    current_cmd = None
    current_coords = []

    for part in parts:
        part = part.strip()
        if not part:
            continue

        if part in "MLHZmlhz":
            # 保存上一個命令
            if current_cmd is not None:
                result.append((current_cmd, current_coords))
            current_cmd = part
            current_coords = []
        else:
            # 這是數字
            nums = part.split()
            for num in nums:
                try:
                    current_coords.append(float(num))
                except ValueError:
                    pass

    # 保存最後一個命令
    if current_cmd is not None:
        result.append((current_cmd, current_coords))

    return result


def rebuild_path(commands: List[Tuple[str, List[float]]]) -> str:
    """重建 SVG path"""
    result = []
    for cmd, coords in commands:
        result.append(cmd)
        # 每兩個座標一組
        for i in range(0, len(coords), 2):
            if i + 1 < len(coords):
                result.append(f"{coords[i]:.2f}")
                result.append(f"{coords[i + 1]:.2f}")
    return " ".join(result)


def transform_path(
    path_d: str,
    cx: float,
    cy: float,
    scale: float,
    angle_deg: float,
    tx: float = 0,
    ty: float = 0,
) -> str:
    """對 SVG path 進行縮放+旋轉+平移"""
    commands = parse_svg_path(path_d)

    new_commands = []
    for cmd, coords in commands:
        new_coords = []
        for i in range(0, len(coords), 2):
            if i + 1 < len(coords):
                x, y = transform_point(
                    (coords[i], coords[i + 1]), cx, cy, scale, angle_deg
                )
                x += tx
                y += ty
                new_coords.append(x)
                new_coords.append(y)
        new_commands.append((cmd, new_coords))

    return rebuild_path(new_commands)


def load_stroke_svg(svg_path: Path) -> Dict:
    """載入單一筆劃 SVG 並解析"""
    tree = ET.parse(svg_path)
    root = tree.getroot()

    # 取得 viewBox
    viewbox = root.get("viewBox", "0 0 540 540").split()
    width = int(viewbox[2])
    height = int(viewbox[3])

    # 取得路徑資料
    ns = {"svg": "http://www.w3.org/2000/svg"}
    paths = root.findall(".//{http://www.w3.org/2000/svg}path")

    stroke_data = {"width": width, "height": height, "paths": [], "color": None}

    for path in paths:
        d = path.get("d", "")
        fill = path.get("fill", "#000000")
        stroke_data["paths"].append({"d": d, "fill": fill})
        if stroke_data["color"] is None:
            stroke_data["color"] = fill

    return stroke_data


def generate_random_transform(
    center_x: float,
    center_y: float,
    rot_range: float = DEFAULT_ROTATION_RANGE,
    scale_min: float = DEFAULT_SCALE_MIN,
    scale_max: float = DEFAULT_SCALE_MAX,
) -> Tuple[float, float, float, float]:
    """生成隨機變換參數"""
    # 隨機旋轉角度
    angle = random.uniform(-rot_range, rot_range)

    # 隨機縮放
    scale = random.uniform(scale_min, scale_max)

    # 隨機微小平移 (±5 像素)
    translate_x = random.uniform(-5, 5)
    translate_y = random.uniform(-5, 5)

    return scale, angle, translate_x, translate_y


def apply_translate(path_d: str, tx: float, ty: float) -> str:
    """安全地對 path 應用平移"""
    result = []
    parts = re.split(r"([MLHZmlhz])", path_d)

    i = 0
    while i < len(parts):
        part = parts[i]
        if part.strip() in "MLHZmlhz" or part == "":
            result.append(part)
            i += 1
            continue

        nums = part.strip().split()
        new_nums = []
        for j, num in enumerate(nums):
            val = float(num)
            if j % 2 == 0:
                val += tx
            else:
                val += ty
            new_nums.append(f"{val:.2f}")

        result.append(" ".join(new_nums))
        i += 1

    return "".join(result)


def apply_transform_to_stroke(
    stroke_data: Dict, scale: float, angle_deg: float, tx: float, ty: float
) -> Dict:
    """對筆劃資料應用變換"""
    width = stroke_data["width"]
    height = stroke_data["height"]
    cx = width / 2
    cy = height / 2

    transformed = {
        "width": width,
        "height": height,
        "paths": [],
        "color": stroke_data["color"],
    }

    for path in stroke_data["paths"]:
        new_d = transform_path(path["d"], cx, cy, scale, angle_deg, tx, ty)

        transformed["paths"].append({"d": new_d, "fill": path["fill"]})

    return transformed


def combine_strokes_to_svg(strokes: List[Dict], output_path: Path):
    """將多個筆劃組合成單一 SVG"""
    width = VIEWBOX_SIZE
    height = VIEWBOX_SIZE

    svg_content = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" 
     xmlns="http://www.w3.org/2000/svg">
'''
    for stroke in strokes:
        for path in stroke["paths"]:
            svg_content += f'  <path d="{path["d"]}" fill="{path["fill"]}"/>\n'

    svg_content += "</svg>"

    output_path.write_text(svg_content, encoding="utf-8")


def detect_stroke_count(stroke_dir: Path, char: str) -> int:
    """自動偵測筆劃數量"""
    count = 0
    for i in range(1, 100):  # 假設最多 99 個筆劃
        svg_path = stroke_dir / f"{char}_stroke_{i:02d}.svg"
        if svg_path.exists():
            count += 1
        else:
            break
    return count


def load_all_strokes(stroke_dir: Path, char: str, num_strokes: int) -> List[Dict]:
    """載入所有筆劃"""
    strokes = []
    for i in range(1, num_strokes + 1):
        svg_path = stroke_dir / f"{char}_stroke_{i:02d}.svg"
        if not svg_path.exists():
            print(f"  警告: 找不到 {svg_path}")
            continue

        stroke_data = load_stroke_svg(svg_path)
        strokes.append(stroke_data)
        print(
            f"  載入筆劃 {i}: {len(stroke_data['paths'])} 個路徑, 顏色={stroke_data['color']}"
        )

    return strokes


def generate_variations(
    strokes: List[Dict],
    char: str,
    output_dir: Path,
    num_variations: int,
    rot_range: float = DEFAULT_ROTATION_RANGE,
    scale_min: float = DEFAULT_SCALE_MIN,
    scale_max: float = DEFAULT_SCALE_MAX,
):
    """生成多個隨機變化版本"""
    output_dir.mkdir(exist_ok=True)

    for v in range(1, num_variations + 1):
        print(f"\n生成變化版本 {v}/{num_variations}...")

        transformed_strokes = []

        for i, stroke in enumerate(strokes):
            scale, angle, tx, ty = generate_random_transform(
                VIEWBOX_SIZE / 2, VIEWBOX_SIZE / 2, rot_range, scale_min, scale_max
            )

            transformed = apply_transform_to_stroke(stroke, scale, angle, tx, ty)
            transformed_strokes.append(transformed)

            print(
                f"  筆劃 {i + 1}: scale={scale:.2f}, angle={angle:.1f}°, tx={tx:.1f}, ty={ty:.1f}"
            )

        output_path = output_dir / f"{char}_variation_{v:02d}.svg"
        combine_strokes_to_svg(transformed_strokes, output_path)
        print(f"  輸出: {output_path.name}")

    print(f"\n完成！共生成 {num_variations} 個變化版本")


def main():
    parser = argparse.ArgumentParser(description="隨機重組筆劃生成器")
    parser.add_argument(
        "character",
        type=str,
        help="要處理的漢字",
    )
    parser.add_argument(
        "--input",
        "-i",
        type=str,
        default="output",
        help="筆劃 SVG 檔案目錄 (預設: output)",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=str,
        default="variations",
        help="輸出目錄 (預設: variations)",
    )
    parser.add_argument(
        "--num-strokes", "-n", type=int, default=None, help="筆劃數量 (預設: 自動偵測)"
    )
    parser.add_argument(
        "--variations",
        "-v",
        type=int,
        default=DEFAULT_VARIATIONS,
        help=f"生成變化數量 (預設: {DEFAULT_VARIATIONS})",
    )
    parser.add_argument(
        "--rot-range",
        "-r",
        type=float,
        default=DEFAULT_ROTATION_RANGE,
        help=f"旋轉範圍 (度) (預設: {DEFAULT_ROTATION_RANGE})",
    )
    parser.add_argument(
        "--scale-min",
        type=float,
        default=DEFAULT_SCALE_MIN,
        help=f"最小縮放 (預設: {DEFAULT_SCALE_MIN})",
    )
    parser.add_argument(
        "--scale-max",
        type=float,
        default=DEFAULT_SCALE_MAX,
        help=f"最大縮放 (預設: {DEFAULT_SCALE_MAX})",
    )

    args = parser.parse_args()

    input_dir = Path(args.input)
    output_dir = Path(args.output)
    char = args.character

    num_strokes = args.num_strokes
    if num_strokes is None:
        num_strokes = detect_stroke_count(input_dir, char)
        if num_strokes == 0:
            print(f"錯誤: 在 {input_dir} 中找不到 {char}_stroke_*.svg 檔案")
            return
        print(f"自動偵測到 {num_strokes} 個筆劃")

    print("=" * 50)
    print("隨機重組筆劃生成器")
    print("=" * 50)
    print(f"漢字: {char}")
    print(f"輸入目錄: {input_dir}")
    print(f"輸出目錄: {output_dir}")
    print(f"筆劃數量: {num_strokes}")
    print(f"變化數量: {args.variations}")
    print(f"旋轉範圍: ±{args.rot_range}°")
    print(f"縮放範圍: {args.scale_min} - {args.scale_max}")
    print("=" * 50)

    print("\n載入筆劃...")
    strokes = load_all_strokes(input_dir, char, num_strokes)

    if not strokes:
        print("錯誤: 沒有找到任何筆劃檔案")
        return

    print(f"\n成功載入 {len(strokes)} 個筆劃")

    # 生成變化
    generate_variations(
        strokes,
        char,
        output_dir,
        args.variations,
        args.rot_range,
        args.scale_min,
        args.scale_max,
    )


if __name__ == "__main__":
    main()
