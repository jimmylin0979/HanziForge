#!/usr/bin/env python3
"""FastAPI Stroke Editor Backend."""

import sys
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel
from typing import Optional

from services.stroke_service import StrokeService
from services.transform_engine import transform_path
from services.export_service import ExportService
from extract_strokes import main as extract_main

# Constants
CANVAS_SIZE = 540
DEFAULT_OUTPUT_DIR = Path(__file__).parent / "output"

# Initialize services
stroke_service = StrokeService()
export_service = ExportService()

# Create FastAPI app
app = FastAPI(title="Stroke Editor API")


class StrokeInput(BaseModel):
    character: str


class StrokeTransform(BaseModel):
    rotation: float = 0
    translate_x: float = 0
    translate_y: float = 0
    mirror_h: bool = False
    mirror_v: bool = False
    scale_x: float = 1.0
    scale_y: float = 1.0


class StrokeUpdate(BaseModel):
    index: int
    transform: StrokeTransform


class StrokeResponse(BaseModel):
    index: int
    path: str
    color: str
    rotation: float = 0
    translate_x: float = 0
    translate_y: float = 0
    mirror_h: bool = False
    mirror_v: bool = False
    scale_x: float = 1.0
    scale_y: float = 1.0


class ProjectState(BaseModel):
    character: str
    strokes: list[StrokeResponse]
    canvas_size: tuple[int, int] = (540, 540)


# In-memory state
project_state: Optional[ProjectState] = None


@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the main HTML page."""
    html_path = Path(__file__).parent / "static" / "index.html"
    return FileResponse(html_path)


@app.get("/api/strokes/{character}")
async def get_strokes(character: str):
    """Get strokes for a character."""
    global project_state

    strokes = stroke_service.load_local_strokes(character, DEFAULT_OUTPUT_DIR)

    if not strokes:
        # Try downloading
        stroke_service.download_stroke_order(character, DEFAULT_OUTPUT_DIR)

        # Extract strokes from downloaded PNG files
        original_argv = sys.argv
        try:
            sys.argv = [
                "extract_strokes.py",
                character,
                "--output-dir",
                str(DEFAULT_OUTPUT_DIR),
            ]
            extract_main()
        except Exception as ex:
            print(ex)
        finally:
            sys.argv = original_argv

        strokes = stroke_service.load_local_strokes(character, DEFAULT_OUTPUT_DIR)

    if not strokes:
        raise HTTPException(
            status_code=404, detail=f"No strokes found for '{character}'"
        )

    # Convert to response format
    response_strokes = [
        StrokeResponse(
            index=s.get("index", i),
            path=s.get("path", ""),
            color=s.get("color", "#FF0000"),
            rotation=0,
            translate_x=0,
            translate_y=0,
            mirror_h=False,
            mirror_v=False,
        )
        for i, s in enumerate(strokes)
    ]

    project_state = ProjectState(character=character, strokes=response_strokes)

    return {
        "character": character,
        "strokes": [s.model_dump() for s in response_strokes],
        "canvas_size": [CANVAS_SIZE, CANVAS_SIZE],
    }


@app.post("/api/transform")
async def transform_stroke(update: StrokeUpdate):
    """Apply transformation to a stroke."""
    global project_state

    if project_state is None:
        raise HTTPException(status_code=400, detail="No project loaded")

    for stroke in project_state.strokes:
        if stroke.index == update.index:
            stroke.rotation = update.transform.rotation
            stroke.translate_x = update.transform.translate_x
            stroke.translate_y = update.transform.translate_y
            stroke.mirror_h = update.transform.mirror_h
            stroke.mirror_v = update.transform.mirror_v
            break

    return {"status": "ok"}


@app.post("/api/transform/multiple")
async def transform_multiple(indexes: list[int], transform: StrokeTransform):
    """Apply transformation to multiple strokes."""
    global project_state

    if project_state is None:
        raise HTTPException(status_code=400, detail="No project loaded")

    for idx in indexes:
        for stroke in project_state.strokes:
            if stroke.index == idx:
                stroke.rotation = transform.rotation
                stroke.translate_x = transform.translate_x
                stroke.translate_y = transform.translate_y
                stroke.mirror_h = transform.mirror_h
                stroke.mirror_v = transform.mirror_v
                break

    return {"status": "ok"}


@app.get("/api/rendered")
async def get_rendered_strokes():
    """Get strokes with transformations applied."""
    global project_state

    if project_state is None:
        raise HTTPException(status_code=400, detail="No project loaded")

    center = (CANVAS_SIZE / 2, CANVAS_SIZE / 2)
    rendered = []

    for stroke in project_state.strokes:
        transformed_path = transform_path(
            stroke.path,
            center=center,
            rotation=stroke.rotation,
            translate_x=stroke.translate_x,
            translate_y=stroke.translate_y,
            mirror_h=stroke.mirror_h,
            mirror_v=stroke.mirror_v,
            scale_x=stroke.scale_x,
            scale_y=stroke.scale_y,
        )
        rendered.append(
            {
                "index": stroke.index,
                "path": transformed_path,
                "color": stroke.color,
            }
        )

    return rendered


@app.get("/api/export/svg")
async def export_svg():
    """Export current state as SVG."""
    global project_state

    if project_state is None:
        raise HTTPException(status_code=400, detail="No project loaded")

    center = (CANVAS_SIZE / 2, CANVAS_SIZE / 2)
    paths_html = []

    for stroke in project_state.strokes:
        transformed_path = transform_path(
            stroke.path,
            center=center,
            rotation=stroke.rotation,
            translate_x=stroke.translate_x,
            translate_y=stroke.translate_y,
            mirror_h=stroke.mirror_h,
            mirror_v=stroke.mirror_v,
            scale_x=stroke.scale_x,
            scale_y=stroke.scale_y,
        )
        paths_html.append(f'<path d="{transformed_path}" fill="{stroke.color}"/>')

    svg_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg width="{CANVAS_SIZE}" height="{CANVAS_SIZE}" 
     viewBox="0 0 {CANVAS_SIZE} {CANVAS_SIZE}"
     xmlns="http://www.w3.org/2000/svg">
    {"".join(paths_html)}
</svg>"""

    return HTMLResponse(content=svg_content, media_type="image/svg+xml")


@app.get("/api/export/json")
async def export_json():
    """Export current state as JSON."""
    global project_state

    if project_state is None:
        raise HTTPException(status_code=400, detail="No project loaded")

    return {
        "character": project_state.character,
        "canvas_size": list(project_state.canvas_size),
        "strokes": [
            {
                "index": s.index,
                "path": s.path,
                "color": s.color,
                "transform": {
                    "rotation": s.rotation,
                    "translate_x": s.translate_x,
                    "translate_y": s.translate_y,
                    "mirror_h": s.mirror_h,
                    "mirror_v": s.mirror_v,
                },
            }
            for s in project_state.strokes
        ],
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("api:app", host="0.0.0.0", port=8080, log_level="debug", reload=True)
