#!/usr/bin/env python3
"""
SVG Path Stroke Generator / Parser

Features:
1. Parse SVG path strings, analyzing each number's meaning
2. Generate SVG paths from structured data
3. Provide CLI interface for user to input path data

Usage:
    python tools/stroke_generator.py
    # Input path data to parse and display structure
    # Or use --generate to create from structured data
"""

import re
from dataclasses import dataclass, field
from typing import List, Tuple, Optional


import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

logger = logging.getLogger(__name__)


# ============================================================================
# Data Models
# ============================================================================


@dataclass
class Point:
    """2D 座標點"""

    x: float
    y: float

    def __str__(self) -> str:
        return f"({self.x:.6f}, {self.y:.6f})"


@dataclass
class MoveTo:
    """移動到 (M 指令)"""

    point: Point

    def __str__(self) -> str:
        return f"M {self.point.x:.6f} {self.point.y:.6f}"


@dataclass
class LineTo:
    """直線連接 (L 指令)"""

    point: Point

    def __str__(self) -> str:
        return f"L {self.point.x:.6f} {self.point.y:.6f}"


@dataclass
class QuadTo:
    """二次貝塞爾曲線 (Q 指令)"""

    control_point: Point  # 控制點 (cx, cy)
    end_point: Point  # 終點 (ex, ey)

    def __str__(self) -> str:
        return f"Q {self.control_point.x:.6f} {self.control_point.y:.6f} {self.end_point.x:.6f} {self.end_point.y:.6f}"


@dataclass
class ClosePath:
    """封閉路徑 (z 指令)"""

    def __str__(self) -> str:
        return "z"


# 聯合類型和指令列表
PathCommand = MoveTo | LineTo | QuadTo | ClosePath


@dataclass
class Stroke:
    """完整筆劃"""

    commands: List[PathCommand] = field(default_factory=list)

    # 額外屬性 (從原始 SVG path 提取)
    fill: str = "#ffffff"
    fill_opacity: float = 1.0
    stroke: str = "#ffffff"
    stroke_width: float = 0.0
    stroke_linejoin: str = "round"
    stroke_opacity: float = 0.0

    def to_svg_path(self) -> str:
        """將 Stroke 轉換為 SVG path d 字串"""
        return "".join(str(cmd) for cmd in self.commands)

    def to_svg_element(self, **attrs) -> str:
        """轉換為完整的 SVG path 元素"""
        d = self.to_svg_path()
        attr_parts = [f'd="{d}"']
        for key, value in attrs.items():
            if value is not None:
                attr_parts.append(f'{key}="{value}"')
        return f"<path {' '.join(attr_parts)}/>"

    def to_svg_file(
        self,
        output_path: str,
        width: int = 540,
        height: int = 540,
        fill: str = "#000000",
    ) -> None:
        """輸出為 SVG 檔案"""
        svg = f'<svg fill="{fill}" width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">{self.to_svg_element()}</svg>'
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(svg)

    def summary(self) -> str:
        """取得筆劃摘要"""
        move_count = sum(1 for c in self.commands if isinstance(c, MoveTo))
        line_count = sum(1 for c in self.commands if isinstance(c, LineTo))
        quad_count = sum(1 for c in self.commands if isinstance(c, QuadTo))
        close_count = sum(1 for c in self.commands if isinstance(c, ClosePath))

        return (
            f"筆劃包含: {move_count} M, {line_count} L, {quad_count} Q, {close_count} z"
        )


# ============================================================================
# 解析器
# ============================================================================


class PathParser:
    """SVG Path 字串解析器"""

    # 正則表達式匹配指令和數字
    COMMAND_PATTERN = re.compile(r"[MLQmlqz]")
    NUMBER_PATTERN = re.compile(r"-?\d+\.?\d*(?:[eE][+-]?\d+)?")

    def parse(self, path_d: str) -> Stroke:
        """
        解析 SVG path 字串為 Stroke 結構

        Args:
            path_d: SVG path d 属性值，如 "M 100 200 L 150 250 Q 200 300 250 350"

        Returns:
            Stroke 物件

        Example:
            >>> parser = PathParser()
            >>> stroke = parser.parse("M 10 20 L 30 40 Q 50 60 70 80")
            >>> print(stroke.summary())
            筆劃包含: 1 M, 1 L, 1 Q, 0 z
        """
        # 清理輸入
        path_d = path_d.strip()

        # 提取所有指令和數字
        commands = self.COMMAND_PATTERN.findall(path_d.lower())
        numbers = [float(n) for n in self.NUMBER_PATTERN.findall(path_d)]

        # 解析
        return self._parse_commands(commands, numbers)

    def _parse_commands(self, commands: List[str], numbers: List[float]) -> Stroke:
        """根據指令序列解析數字"""
        stroke = Stroke()
        num_idx = 0

        i = 0
        while i < len(commands):
            cmd = commands[i]

            if cmd == "m":  # relative moveto (視為 absolute for simplicity)
                if num_idx + 1 < len(numbers):
                    stroke.commands.append(
                        MoveTo(Point(numbers[num_idx], numbers[num_idx + 1]))
                    )
                    num_idx += 2

            elif cmd == "M":
                if num_idx + 1 < len(numbers):
                    stroke.commands.append(
                        MoveTo(Point(numbers[num_idx], numbers[num_idx + 1]))
                    )
                    num_idx += 2

            elif cmd == "l":  # relative lineto
                if num_idx + 1 < len(numbers):
                    stroke.commands.append(
                        LineTo(Point(numbers[num_idx], numbers[num_idx + 1]))
                    )
                    num_idx += 2

            elif cmd == "L":
                if num_idx + 1 < len(numbers):
                    stroke.commands.append(
                        LineTo(Point(numbers[num_idx], numbers[num_idx + 1]))
                    )
                    num_idx += 2

            elif cmd == "q":  # relative quadto
                if num_idx + 3 < len(numbers):
                    stroke.commands.append(
                        QuadTo(
                            control_point=Point(numbers[num_idx], numbers[num_idx + 1]),
                            end_point=Point(numbers[num_idx + 2], numbers[num_idx + 3]),
                        )
                    )
                    num_idx += 4

            elif cmd == "Q":
                if num_idx + 3 < len(numbers):
                    stroke.commands.append(
                        QuadTo(
                            control_point=Point(numbers[num_idx], numbers[num_idx + 1]),
                            end_point=Point(numbers[num_idx + 2], numbers[num_idx + 3]),
                        )
                    )
                    num_idx += 4

            elif cmd == "z":
                stroke.commands.append(ClosePath())

            i += 1

        return stroke

    def analyze(self, path_d: str) -> dict:
        """
        詳細分析 path data，返回各指令的意義解釋

        Returns:
            包含分析結果的字典
        """
        stroke = self.parse(path_d)

        analysis = {
            "total_commands": len(stroke.commands),
            "commands_detail": [],
            "bounds": self._calculate_bounds(stroke),
            "svg_output": stroke.to_svg_path(),
        }

        for i, cmd in enumerate(stroke.commands):
            if isinstance(cmd, MoveTo):
                analysis["commands_detail"].append(
                    {
                        "index": i,
                        "type": "M (MoveTo)",
                        "description": f"移動到起點 ({cmd.point.x:.4f}, {cmd.point.y:.4f})",
                        "meaning": "定義筆劃的起始位置",
                    }
                )
            elif isinstance(cmd, LineTo):
                analysis["commands_detail"].append(
                    {
                        "index": i,
                        "type": "L (LineTo)",
                        "description": f"直線連接到 ({cmd.point.x:.4f}, {cmd.point.y:.4f})",
                        "meaning": "以直線從上一點畫到目標點",
                    }
                )
            elif isinstance(cmd, QuadTo):
                analysis["commands_detail"].append(
                    {
                        "index": i,
                        "type": "Q (QuadTo)",
                        "description": f"曲線: 控制點({cmd.control_point.x:.4f}, {cmd.control_point.y:.4f}) → 終點({cmd.end_point.x:.4f}, {cmd.end_point.y:.4f})",
                        "meaning": "二次貝塞爾曲線，控制點決定彎曲程度，終點是曲線結束位置",
                    }
                )
            elif isinstance(cmd, ClosePath):
                analysis["commands_detail"].append(
                    {
                        "index": i,
                        "type": "z (ClosePath)",
                        "description": "封閉路徑",
                        "meaning": "從終點回到起點，完成輪廓",
                    }
                )

        return analysis

    def _calculate_bounds(self, stroke: Stroke) -> dict:
        """計算路徑邊界"""
        points = []
        for cmd in stroke.commands:
            if isinstance(cmd, MoveTo):
                points.append(cmd.point)
            elif isinstance(cmd, LineTo):
                points.append(cmd.point)
            elif isinstance(cmd, QuadTo):
                points.append(cmd.control_point)
                points.append(cmd.end_point)

        if not points:
            return {"min_x": 0, "max_x": 0, "min_y": 0, "max_y": 0}

        xs = [p.x for p in points]
        ys = [p.y for p in points]

        return {
            "min_x": min(xs),
            "max_x": max(xs),
            "min_y": min(ys),
            "max_y": max(ys),
            "width": max(xs) - min(xs),
            "height": max(ys) - min(ys),
        }

    def to_stroke_dict(self, path_d: str, description: str = "") -> dict:
        """
        將 SVG path 字串轉換為 stroke dict 格式

        Args:
            path_d: SVG path d 字串
            description: 筆劃描述（可選）

        Returns:
            dict: 包含 "description", "start", "line_tos", "curves" 的字典

        Example:
            >>> parser = PathParser()
            >>> d = parser.to_stroke_dict("M10 10L20 20Q30 30 40 40")
            >>> print(d)
            {'description': '', 'start': (10.0, 10.0), 'line_tos': [(20.0, 20.0)], 'curves': [((30.0, 30.0), (40.0, 40.0))]}
        """
        stroke = self.parse(path_d)

        result = {
            "description": description,
            "start": None,
            "line_tos": [],
            "curves": [],
        }

        for cmd in stroke.commands:
            if isinstance(cmd, MoveTo):
                result["start"] = (cmd.point.x, cmd.point.y)
            elif isinstance(cmd, LineTo):
                result["line_tos"].append((cmd.point.x, cmd.point.y))
            elif isinstance(cmd, QuadTo):
                result["curves"].append(
                    (
                        (cmd.control_point.x, cmd.control_point.y),
                        (cmd.end_point.x, cmd.end_point.y),
                    )
                )
            elif isinstance(cmd, ClosePath):
                pass  # 忽略 z 指令

        return result


# ============================================================================
# 生成器
# ============================================================================


class StrokeGenerator:
    """
    從結構化資料生成 SVG Path

    使用方式:
        generator = StrokeGenerator()

        # 方法1: 直接給定座標序列
        path_d = generator.from_points([
            (110.012, 170.447),  # M 起始點
            (85.224, 174.135),  # L
            ((73.751, 175.978), (67.605, 176.388)),  # Q: (控制點, 終點)
            # ... 更多點
        ])

        # 方法2: 使用 Stroke 結構
        stroke = Stroke(commands=[
            MoveTo(Point(110, 170)),
            LineTo(Point(85, 174)),
            QuadTo(Point(73, 175), Point(67, 176)),
            # ...
            ClosePath()
        ])
        path_d = stroke.to_svg_path()
    """

    def from_points(self, points: List) -> str:
        """
        從點序列生成 path d 字串

        Args:
            points: 點列表，可以是:
                - (x, y) 元組 → 視為 L 指令
                - ((cx, cy), (ex, ey)) 元組 → 視為 Q 指令
                - {'type': 'M', 'x': x, 'y': y} → 指定為 M 指令

        Returns:
            SVG path d 字串

        Example:
            >>> gen = StrokeGenerator()
            >>> d = gen.from_points([
            ...     (110.012, 170.447),
            ...     (85.224, 174.135),
            ...     ((73.751, 175.978), (67.605, 176.388)),
            ...     (50.806, 162.867),
            ... ])
            >>> print(d)
            M110.012170.447L85.224174.135Q73.751175.97867.605176.388L50.806162.867
        """
        if not points:
            return ""

        parts = []

        for i, p in enumerate(points):
            if isinstance(p, tuple):
                # 判斷是 L 還是 Q
                if len(p) == 2 and all(isinstance(x, (int, float)) for x in p):
                    # (x, y) - LineTo
                    parts.append(f"L{p[0]:.6f}{p[1]:.6f}")
                elif len(p) == 2 and all(isinstance(x, tuple) for x in p):
                    # ((cx, cy), (ex, ey)) - QuadTo
                    ctrl, end = p
                    parts.append(f"Q{ctrl[0]:.6f}{ctrl[1]:.6f}{end[0]:.6f}{end[1]:.6f}")
            elif isinstance(p, dict):
                if p.get("type") == "M":
                    parts.append(f"M{p['x']:.6f}{p['y']:.6f}")
                elif p.get("type") == "L":
                    parts.append(f"L{p['x']:.6f}{p['y']:.6f}")
                elif p.get("type") == "Q":
                    parts.append(
                        f"Q{p['cx']:.6f}{p['cy']:.6f}{p['ex']:.6f}{p['ey']:.6f}"
                    )

        return "".join(parts)

    def from_stroke_data(
        self,
        start: Tuple[float, float],
        line_tos: Optional[List[Tuple[float, float]]] = None,
        curves: Optional[List[Tuple[Tuple[float, float], Tuple[float, float]]]] = None,
    ) -> str:
        """
        從結構化資料生成 path d

        這是對應教育部 XML 格式的便利函數

        Args:
            start: 起始點 (x, y)
            line_tos: L 指令目標點列表 [(x1,y1), (x2,y2), ...]
            curves: Q 指令列表 [((cx,cy), (ex,ey)), ...]

        Returns:
            SVG path d 字串

        Example:
            >>> gen = StrokeGenerator()
            >>> d = gen.from_stroke_data(
            ...     start=(110.012, 170.447),
            ...     line_tos=[(85.224, 174.135), (50.806, 162.867)],
            ...     curves=[
            ...         ((73.751, 175.978), (67.605, 176.388)),
            ...         ((61.459, 176.798), (56.133, 176.081)),
            ...     ]
            ... )
        """
        parts = [f"M {start[0]:.6f} {start[1]:.6f}"]

        # 添加直線段
        if line_tos:
            for pt in line_tos:
                parts.append(f"L {pt[0]:.6f} {pt[1]:.6f}")

        # 添加曲線段
        if curves:
            for ctrl, end in curves:
                parts.append(f"Q {ctrl[0]:.6f} {ctrl[1]:.6f} {end[0]:.6f} {end[1]:.6f}")

        parts.append("z")

        return " ".join(parts)


# ============================================================================
# 完整範例資料 (對應 "托" 字第一筆劃)
# ============================================================================

# 這是從教育部 XML 解析出來的實際資料結構
STROKE_TUO_FIRST = {
    "description": "托字第一筆劃 - 橫撇",
    "start": (110.0121064453125, 170.44706250000002),
    "line_tos": [
        (85.22353125000001, 174.134619140625),
        (50.8063359375, 162.86708496093752),
        (63.303055664062505, 161.2281708984375),
        (110.4218349609375, 152.2141435546875),
        (131.93258203125, 146.8876728515625),
        (130.703396484375, 166.9643701171875),
    ],
    "curves": [
        # Q (控制點, 終點)
        ((73.7511328125, 175.97839746093752), (67.605205078125, 176.3881259765625)),
        ((61.45927734375, 176.7978544921875), (56.132806640625, 176.08082958984374)),
        ((50.8063359375, 175.3638046875), (47.630939941406254, 174.134619140625)),
        (
            (44.4555439453125, 172.90543359375002),
            (41.89474072265625, 170.95922314453125),
        ),
        (
            (39.333937500000005, 169.0130126953125),
            (39.5388017578125, 166.86193798828126),
        ),
        ((39.743666015625, 164.71086328125), (43.021494140625, 164.0962705078125)),
        ((72.93167578125001, 159.9989853515625), (90.550001953125, 156.3114287109375)),
        ((141.76606640625, 143.40498046875), (146.4779443359375, 142.27822705078125)),
        ((151.189822265625, 141.1514736328125), (154.6725146484375, 140.946609375)),
        ((158.564935546875, 140.946609375), (164.19870263671876, 141.86849853515625)),
        (
            (169.8324697265625, 142.79038769531252),
            (173.315162109375, 145.96578369140624),
        ),
        ((176.7978544921875, 149.1411796875), (176.7978544921875, 151.189822265625)),
        ((176.592990234375, 153.648193359375), (171.26651953125, 156.3114287109375)),
        ((165.94004882812501, 158.9746640625), (158.25763916015626, 160.8184423828125)),
        ((150.5752294921875, 162.662220703125), (143.40498046875, 164.0962705078125)),
    ],
}

STROKE_TUO_SECOND = {
    "description": "\u6258\u5b57\u7b2c\u4e8c\u7b46\u5283",
    "start": [134.2236328125, 185.0244140625],
    "line_tos": [
        [134.47265625, 139.951171875],
        [124.51171875, 64.248046875],
        [164.6044921875, 129.4921875],
        [160.37109375, 178.5498046875],
        [158.876953125, 202.9541015625],
        [157.1337890625, 267.2021484375],
        [156.38671875, 284.384765625],
        [156.884765625, 337.4267578125],
        [115.7958984375, 446.0009765625],
        [80.68359375, 411.1376953125],
        [104.58984375, 409.1455078125],
        [131.484375, 304.8046875],
        [131.7333984375, 281.6455078125],
        [133.7255859375, 207.1875],
        [134.2236328125, 185.0244140625],
    ],
    "curves": [
        [[134.47265625, 115.048828125], [132.60498046875, 100.60546875]],
        [[130.7373046875, 86.162109375], [128.49609375, 77.4462890625]],
        [[123.017578125, 59.765625], [122.51953125, 55.90576171875]],
        [[122.021484375, 52.0458984375], [123.64013671875, 49.8046875]],
        [[125.2587890625, 47.5634765625], [130.48828125, 46.81640625]],
        [[136.46484375, 46.318359375], [144.80712890625, 49.68017578125]],
        [[153.1494140625, 53.0419921875], [162.6123046875, 58.14697265625]],
        [[172.0751953125, 63.251953125], [175.18798828125, 68.60595703125]],
        [[178.30078125, 73.9599609375], [178.0517578125, 77.9443359375]],
        [[177.5537109375, 80.9326171875], [175.0634765625, 85.6640625]],
        [[172.5732421875, 90.3955078125], [170.830078125, 94.50439453125]],
        [[169.0869140625, 98.61328125], [167.5927734375, 107.080078125]],
        [[161.3671875, 151.6552734375], [161.3671875, 154.6435546875]],
        [[156.884765625, 350.625], [158.00537109375, 373.53515625]],
        [[159.1259765625, 396.4453125], [159.25048828125, 404.4140625]],
        [[159.375, 412.3828125], [158.6279296875, 418.359375]],
        [[157.3828125, 428.0712890625], [153.77197265625, 437.783203125]],
        [[150.1611328125, 447.4951171875], [145.30517578125, 453.9697265625]],
        [[140.44921875, 460.4443359375], [136.2158203125, 462.685546875]],
        [[131.982421875, 464.9267578125], [129.7412109375, 463.9306640625]],
        [[127.998046875, 463.4326171875], [125.7568359375, 460.1953125]],
        [[110.068359375, 438.28125], [104.71435546875, 432.802734375]],
        [[99.3603515625, 427.32421875], [96.8701171875, 425.20751953125]],
        [[94.3798828125, 423.0908203125], [87.65625, 417.1142578125]],
        [[77.9443359375, 409.1455078125], [78.69140625, 406.6552734375]],
        [[79.4384765625, 404.1650390625], [82.9248046875, 404.6630859375]],
        [[112.3095703125, 410.888671875], [116.91650390625, 411.01318359375]],
        [[121.5234375, 411.1376953125], [124.2626953125, 409.1455078125]],
        [[127.2509765625, 406.904296875], [127.62451171875, 399.55810546875]],
        [[127.998046875, 392.2119140625], [128.7451171875, 373.7841796875]],
    ],
}

# ============================================================================
# 測試與範例
# ============================================================================


def main():
    """CLI 主程式"""
    import argparse

    parser = argparse.ArgumentParser(
        description="SVG Path 筆劃生成器 / 解析器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
範例:
  # 解析現有 path
  python tools/stroke_generator.py --parse "M110 170L85 174Q73 175 67 176z"
  
  # 生成新 path
  python tools/stroke_generator.py --generate
  
  # 顯示托字第一筆劃範例
  python tools/stroke_generator.py --example
        """,
    )

    parser.add_argument("--parse", "-p", type=str, help="解析 SVG path 字串")
    parser.add_argument(
        "--generate", "-g", action="store_true", help="互動式生成新筆劃"
    )
    parser.add_argument(
        "--example", "-e", action="store_true", help="顯示托字第一筆劃範例"
    )
    parser.add_argument(
        "--interactive",
        "-i",
        action="store_true",
        help="互動模式: 輸入 path data 進行分析",
    )
    parser.add_argument(
        "--output", "-o", type=str, default=None, help="輸出 SVG 檔案路徑"
    )
    parser.add_argument(
        "--width", type=int, default=540, help="SVG width (default: 540)"
    )
    parser.add_argument(
        "--height", type=int, default=540, help="SVG height (default: 540)"
    )
    parser.add_argument(
        "--to-dict", "-d", type=str, default=None, help="將 path 轉換為 dict 格式"
    )
    parser.add_argument(
        "--description", type=str, default="", help="筆劃描述 (用於 --to-dict)"
    )

    args = parser.parse_args()

    path_parser = PathParser()
    generator = StrokeGenerator()

    if args.parse:
        logger.info(f"Input: {args.parse}")
        logger.info("-" * 50)

        analysis = path_parser.analyze(args.parse)

        logger.info(f"Total commands: {analysis['total_commands']}")
        logger.info(
            f"Bounds: X[{analysis['bounds']['min_x']:.2f} - {analysis['bounds']['max_x']:.2f}], "
            f"Y[{analysis['bounds']['min_y']:.2f} - {analysis['bounds']['max_y']:.2f}]"
        )
        logger.info(
            f"Size: {analysis['bounds']['width']:.2f} x {analysis['bounds']['height']:.2f}"
        )
        logger.info("")

        logger.info("Command details:")
        for cmd in analysis["commands_detail"]:
            logger.info(f"  [{cmd['index']:2d}] {cmd['type']}")
            logger.info(f"       {cmd['description']}")
            logger.info(f"       Meaning: {cmd['meaning']}")
            logger.info("")

        logger.info(f"Reconstructed output: {analysis['svg_output']}")

        if args.output:
            stroke = path_parser.parse(args.parse)
            stroke.to_svg_file(args.output, args.width, args.height)
            logger.info(f"SVG output to: {args.output}")

    elif args.example:
        logger.info("=" * 60)
        logger.info("Tuoz first stroke example data")
        logger.info("=" * 60)

        data = STROKE_TUO_FIRST
        data = STROKE_TUO_SECOND
        logger.info(f"Description: {data['description']}")
        logger.info(f"Start point: {data['start']}")
        logger.info(f"L command count: {len(data['line_tos'])}")
        logger.info(f"Q command count: {len(data['curves'])}")
        logger.info("")

        path_d = generator.from_stroke_data(
            start=data["start"], line_tos=data["line_tos"], curves=data["curves"]
        )

        logger.info("Generated SVG Path:")
        logger.info(path_d)
        logger.info("")

        stroke = path_parser.parse(path_d)
        logger.info(f"Parse verification: {stroke.summary()}")

        if args.output:
            stroke.to_svg_file(args.output, args.width, args.height)
            logger.info(f"SVG output to: {args.output}")

    elif args.interactive:
        logger.info("SVG Path Stroke Analyzer")
        logger.info("=" * 40)
        logger.info("Please enter SVG path data (d attribute):")
        logger.info("(Just paste it, e.g.: M110 170 L85 174 Q73 175 67 176 z)")
        logger.info("")

        import sys

        user_input = sys.stdin.read().strip()

        if user_input:
            logger.info("\nAnalysis results:")
            logger.info("-" * 40)
            analysis = path_parser.analyze(user_input)

            logger.info(f"Command count: {analysis['total_commands']}")
            logger.info(f"Bounds: {analysis['bounds']}")
            logger.info("")

            for cmd in analysis["commands_detail"][:5]:
                logger.info(f"  {cmd['type']}: {cmd['description']}")

            if analysis["total_commands"] > 5:
                logger.info(f"  ... ({analysis['total_commands'] - 5} more commands)")

            logger.info("")
            logger.info(f"SVG Path: {analysis['svg_output']}")

    elif args.to_dict:
        result = path_parser.to_stroke_dict(args.to_dict, args.description)
        import json

        logger.info(json.dumps(result, indent=2, ensure_ascii=False))
        with open("data.json", "w") as file:
            json.dump(result, file, indent=4, sort_keys=True)
        logger.info("Output to data.json")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
