#!/usr/bin/env python3
"""Constants and configuration values for the character decomposition project."""

import os

CANVAS_SIZE = 540

DEFAULT_OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")
DEFAULT_VARIATIONS_DIR = os.path.join(os.path.dirname(__file__), "variations")

DEFAULT_VARIATIONS = 10
DEFAULT_ROTATION_RANGE = 15
DEFAULT_SCALE_MIN = 0.8
DEFAULT_SCALE_MAX = 1.2

COLORS = [
    "#000000",
]

API_HOST = "0.0.0.0"
API_PORT = 8080
