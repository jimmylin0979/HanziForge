#!/usr/bin/env python3
"""
Fetch vector stroke data from Ministry of Education stroke order website.

This module extracts embedded XML stroke data from HTML pages.
The data contains native Bezier curves, completely avoiding the jagged
edges caused by PNG rasterization.

Usage:
    from services.svg_fetcher import fetch_stroke_xml
    xml_string = fetch_stroke_xml("高")
"""

import html as html_module
import re
from urllib.parse import quote

import requests


# ============================================================================
# Constants
# ============================================================================

BASE_URL = "https://stroke-order.learningweb.moe.edu.tw"
SEARCH_URL = f"{BASE_URL}/searchW.jsp"


# ============================================================================
# Error Classes
# ============================================================================


class FetchError(Exception):
    """Custom error during fetching."""

    pass


class ParseError(Exception):
    """Custom error during parsing."""

    pass


# ============================================================================
# Fetcher Class
# ============================================================================


class StrokeXmlFetcher:
    """
    Ministry of Education stroke order XML data fetcher.

    Extracts embedded vector stroke data from HTML pages.
    """

    def __init__(self, timeout: int = 30):
        """
        Initialize the fetcher.

        Args:
            timeout: Request timeout in seconds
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
        Fetch XML stroke data for a given character.

        Args:
            char: Chinese character to fetch (single character)

        Returns:
            XML string containing all stroke Bezier curve data

        Raises:
            FetchError: Network request failed
            ParseError: Unable to parse XML from HTML
        """
        unicode_hex = char.encode("utf-8").hex().upper()
        url = f"{SEARCH_URL}?WORD={quote(char)}"

        try:
            response = self._session.get(url, timeout=self.timeout)
            response.raise_for_status()
        except requests.RequestException as e:
            raise FetchError(f"Cannot connect to Ministry of Education website: {e}")

        # Extract XML from HTML
        xml_data = self._extract_xml_from_html(response.text, unicode_hex)

        if not xml_data:
            raise ParseError(
                f"Cannot find stroke data for character '{char}' (U+{unicode_hex})"
            )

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

    def _clean_xml_content(self, content: str) -> str:
        # Decode HTML entities (e.g., &quot; -> ")
        content = html_module.unescape(content)

        # Handle JavaScript escaping (e.g., \" -> ")
        content = content.replace('\\"', '"')
        content = content.replace("\\'", "'")
        content = content.replace("\\\\", "\\")

        # Handle newlines: replace \n with special marker first
        content = content.replace("\\n", "__XML_NEWLINE__")
        # Clean extra whitespace but preserve newlines
        content = re.sub(r"[ \t\r]+", " ", content)
        # Restore newlines
        content = content.replace("__XML_NEWLINE__", "\n")

        return content.strip()

    def _validate_xml(self, content: str) -> bool:
        """
        Validate XML content.

        Args:
            content: XML string

        Returns:
            True if valid stroke XML, False otherwise
        """
        if not content:
            return False

        # Basic validation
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
# Convenience Functions
# ============================================================================


def fetch_stroke_xml(char: str, timeout: int = 30) -> str:
    """
    Fetch XML stroke data for a given character.

    This is a convenient top-level function.

    Args:
        char: Chinese character to fetch (single character)
        timeout: Request timeout in seconds

    Returns:
        XML string

    Raises:
        FetchError: Network request failed
        ParseError: Unable to parse XML from HTML

    Example:
        >>> xml = fetch_stroke_xml("高")
        >>> print(xml[:100])
        <?xml version="1.0" encoding="UTF-8"...>
    """
    fetcher = StrokeXmlFetcher(timeout=timeout)
    return fetcher.fetch(char)
