#!/usr/bin/env python3
"""Minimal test for NiceGUI WebSocket connection."""

from nicegui import ui


@ui.page("/")
def main_page():
    ui.label("Hello NiceGUI!")
    ui.button("Click me", on_click=lambda: ui.notify("Hello!"))


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(
        title="Test App",
        port=8080,
        reload=False,
    )
