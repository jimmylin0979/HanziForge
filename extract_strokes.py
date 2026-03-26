#!/usr/bin/env python3
"""用图像比对方式提取笔画差异部分"""

import argparse
import numpy as np
import cv2
from pathlib import Path
from typing import Callable, Optional

COLORS = [
    "#000000",
]


def find_diff(prev_img: np.ndarray, curr_img: np.ndarray) -> np.ndarray:
    # 假設是 RGBA 圖片，使用 alpha 通道
    if len(prev_img.shape) == 3 and prev_img.shape[2] == 4:
        alpha_prev = prev_img[:, :, 3]
        alpha_curr = curr_img[:, :, 3]
    else:
        alpha_prev = (
            cv2.cvtColor(prev_img, cv2.COLOR_BGR2GRAY)
            if len(prev_img.shape) == 3
            else prev_img
        )
        alpha_curr = (
            cv2.cvtColor(curr_img, cv2.COLOR_BGR2GRAY)
            if len(curr_img.shape) == 3
            else curr_img
        )

    # 二值化
    _, binary_prev = cv2.threshold(alpha_prev, 127, 255, cv2.THRESH_BINARY)
    _, binary_curr = cv2.threshold(alpha_curr, 127, 255, cv2.THRESH_BINARY)

    diff = cv2.absdiff(binary_curr, binary_prev)
    kernel = np.ones((3, 3), np.uint8)
    diff = cv2.morphologyEx(diff, cv2.MORPH_CLOSE, kernel)

    return diff


def create_colored_stroke(diff_mask: np.ndarray, color_hex: str, output_path: Path):
    contours, _ = cv2.findContours(
        diff_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    paths_data = []
    for contour in contours:
        if cv2.contourArea(contour) < 10:
            continue
        epsilon = 0.5
        approx = cv2.approxPolyDP(contour, epsilon, True)
        if len(approx) < 3:
            continue
        d = f"M {approx[0][0][0]} {approx[0][0][1]}"
        for point in approx[1:]:
            d += f" L {point[0][0]} {point[0][1]}"
        d += " Z"
        paths_data.append(d)

    if not paths_data:
        return 0

    svg_content = f"""<svg fill="{color_hex}" width="540" height="540" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 540 540">"""
    for path_d in paths_data:
        svg_content += f'<path d="{path_d}"/>\n'
    svg_content += "</svg>"
    output_path.write_text(svg_content, encoding="utf-8")
    return len(contours)


def extract_strokes(
    character: str,
    output_dir: Path,
    progress_callback: Optional[Callable[[dict], None]] = None,
) -> bool:
    """
    Extract strokes from PNG files using image differencing.

    Args:
        character: The Chinese character to extract strokes for.
        output_dir: Directory containing PNG files and where SVG output will be saved.
        progress_callback: Optional callback function for progress updates.
            Receives dict with: event, stage, step, total_steps, percent, message

    Returns:
        True if extraction succeeded, False otherwise.
    """
    char = character
    png_dir = output_dir / char
    output_dir.mkdir(exist_ok=True)

    prefix = str(char.encode("utf-16-be").hex())
    png_files = sorted(png_dir.glob(f"{prefix}_*.png"))
    if not png_files:
        print(f"錯誤: 找不到 {png_dir}/{prefix}_*.png")
        return False
    num_strokes = len(png_files)
    print(f"找到 {num_strokes} 笔画...")
    print("使用已轉換的 PNG 檔案 (RGBA)...")

    pngs = []
    for i in range(1, num_strokes + 1):
        png_path = png_dir / f"{prefix}_{i:02d}.png"
        if png_path.exists():
            img = cv2.imread(str(png_path), cv2.IMREAD_UNCHANGED)
            pngs.append(img)
            print(f"  找到: {png_path.name} (shape={img.shape})")
        else:
            print(f"  錯誤: 找不到 {png_path}")
            return False

    print("\n比對差異...")
    for i in range(num_strokes):
        output_path = output_dir / f"{char}" / f"{char}_stroke_{i + 1:02d}.svg"

        if i == 0:
            alpha = pngs[0][:, :, 3] if len(pngs[0].shape) == 3 else pngs[0]
            _, binary = cv2.threshold(alpha, 127, 255, cv2.THRESH_BINARY)
            diff_mask = binary
        else:
            diff_mask = find_diff(pngs[i - 1], pngs[i])

        num_contours = create_colored_stroke(
            diff_mask, COLORS[i % len(COLORS)], output_path
        )
        pixel_count = cv2.countNonZero(diff_mask)
        print(
            f"  產生: {output_path.name} (筆劃{i + 1}, 像素差異: {pixel_count}, 輪廓數: {num_contours})"
        )

        if pixel_count == 0:
            print(f"    ⚠️ 警告: 筆劃 {i + 1} 沒有差異區域!")

        if progress_callback:
            progress_callback(
                {
                    "event": "progress",
                    "stage": "extract",
                    "step": i + 1,
                    "total_steps": num_strokes,
                    "percent": ((i + 1) / num_strokes) * 100.0,
                    "message": f"筆劃 {i + 1}/{num_strokes}",
                }
            )

    print("\n完成！")
    return True


def main():
    parser = argparse.ArgumentParser(description="用图像比对方式提取笔画差异部分")
    parser.add_argument("character", help="要提取笔画的汉字")
    parser.add_argument(
        "--output-dir", default="output", help="输出目录 (默认: output)"
    )
    args = parser.parse_args()

    extract_strokes(args.character, Path(args.output_dir))


if __name__ == "__main__":
    main()
