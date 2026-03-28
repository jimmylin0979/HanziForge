#!/usr/bin/env python3
"""
從教育部筆順學習網抓取向量筆劃資料

此模組從 HTML 頁面提取內嵌的 XML 筆劃資料，
這些資料包含原生貝茲曲線，完全避免 PNG rasterization 造成的鋸齒問題。

Usage:
    from services.svg_fetcher import fetch_stroke_xml
    xml_string = fetch_stroke_xml("高")
"""

import html as html_module
import re
from urllib.parse import quote

import requests


# ============================================================================
# 常數定義
# ============================================================================

BASE_URL = "https://stroke-order.learningweb.moe.edu.tw"
SEARCH_URL = f"{BASE_URL}/searchW.jsp"


# ============================================================================
# 錯誤類別
# ============================================================================


class FetchError(Exception):
    """抓取過程中的自訂錯誤"""

    pass


class ParseError(Exception):
    """解析過程中的自訂錯誤"""

    pass


# ============================================================================
# 抓取器類別
# ============================================================================


class StrokeXmlFetcher:
    """
    教育部筆順學習網 XML 資料抓取器

    負責從 HTML 頁面提取內嵌的向量筆劃資料。
    """

    def __init__(self, timeout: int = 30):
        """
        初始化抓取器

        Args:
            timeout: 請求超時秒數
        """
        self.timeout = timeout
        self._session = requests.Session()
        self._session.headers.update(
            {
                "Accept": "text/html",
                "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
                "User-Agent": "Mozilla/5.0 (compatible; StrokeOrderBot/1.0)",
            }
        )

    def fetch(self, char: str) -> str:
        """
        抓取指定字元的 XML 筆劃資料

        Args:
            char: 要抓取的漢字 (單一字元)

        Returns:
            XML 字串，包含所有筆劃的貝茲曲線資料

        Raises:
            FetchError: 網路請求失敗
            ParseError: 無法從 HTML 中解析 XML
        """
        unicode_hex = char.encode("utf-8").hex().upper()
        url = f"{SEARCH_URL}?WORD={quote(char)}"

        try:
            response = self._session.get(url, timeout=self.timeout)
            response.raise_for_status()
        except requests.RequestException as e:
            raise FetchError(f"無法連線到教育部網站: {e}")

        # 從 HTML 中提取 XML
        xml_data = self._extract_xml_from_html(response.text, unicode_hex)

        if not xml_data:
            raise ParseError(f"無法找到字元 '{char}' (U+{unicode_hex}) 的筆劃資料")

        return xml_data

    def _extract_xml_from_html(self, html: str, unicode_hex: str) -> str | None:
        if "<?xml version" not in html:
            return None

        start = html.find("<?xml version")
        end = len(html)
        end_markers = ['";', "';", '</Word>"']
        for marker in end_markers:
            pos = html.find(marker, start)
            if pos != -1 and pos < end:
                end = pos
                break

        xml_raw = html[start:end]
        if xml_raw.endswith('"') or xml_raw.endswith("'"):
            xml_raw = xml_raw[:-1]

        xml_content = self._clean_xml_content(xml_raw)
        if self._validate_xml(xml_content):
            return xml_content

        return None

        start = html.find("<?xml version")
        end = len(html)

        end_markers = ['";', "';", '";', "';", '" + "', '";', "';", '</Word>"']
        for marker in end_markers:
            pos = html.find(marker, start)
            if pos != -1 and pos < end:
                end = pos
                break

        xml_raw = html[start:end]
        if xml_raw.endswith('"') or xml_raw.endswith("'"):
            xml_raw = xml_raw[:-1]

        xml_content = self._clean_xml_content(xml_raw)
        if self._validate_xml(xml_content):
            return xml_content

        return None

    def _clean_xml_content(self, content: str) -> str:
        # 解碼 HTML 實體 (如 &quot; -> ")
        content = html_module.unescape(content)

        # 處理 JavaScript 轉義 (如 \" -> ")
        content = content.replace('\\"', '"')
        content = content.replace("\\'", "'")
        content = content.replace("\\\\", "\\")

        # 處理換行: 先將 \n 替換成特殊標記
        content = content.replace("\\n", "__XML_NEWLINE__")
        # 清理多餘的空白，但保留換行
        content = re.sub(r"[ \t\r]+", " ", content)
        # 恢復換行
        content = content.replace("__XML_NEWLINE__", "\n")

        return content.strip()

    def _validate_xml(self, content: str) -> bool:
        """
        驗證 XML 內容是否有效

        Args:
            content: XML 字串

        Returns:
            是否為有效的筆劃 XML
        """
        if not content:
            return False

        # 基本驗證
        if "<?xml version" not in content:
            return False
        if "<Word" not in content:
            return False
        if "<Stroke>" not in content:
            return False
        if "<Outline>" not in content:
            return False

        return True


# ============================================================================
# 便利函數
# ============================================================================


def fetch_stroke_xml(char: str, timeout: int = 30) -> str:
    """
    抓取指定字元的 XML 筆劃資料

    這是方便使用的頂層函數。

    Args:
        char: 要抓取的漢字 (單一字元)
        timeout: 請求超時秒數

    Returns:
        XML 字串

    Raises:
        FetchError: 網路請求失敗
        ParseError: 無法從 HTML 中解析 XML

    Example:
        >>> xml = fetch_stroke_xml("高")
        >>> print(xml[:100])
        <?xml version="1.0" encoding="UTF-8"...>
    """
    fetcher = StrokeXmlFetcher(timeout=timeout)
    return fetcher.fetch(char)
