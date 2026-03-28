#!/usr/bin/env python3
"""FastAPI Stroke Editor Backend."""

import asyncio
import os
import queue
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.sse import ServerSentEvent, EventSourceResponse
from typing import Optional

from services.stroke_service import StrokeService
from services.transform_engine import transform_path
from services.export_service import ExportService
from services.svg_fetcher import fetch_stroke_xml, FetchError, ParseError
from services.svg_parser import parse_stroke_xml
from services.svg_exporter import export_stroke_svgs
from extract_strokes import extract_character_strokes
from models.stroke import (
    ApiStrokeTransform as StrokeTransform,
    StrokeUpdate,
    StrokeResponse,
    ApiProjectState as ProjectState,
)
from constants import CANVAS_SIZE, DEFAULT_OUTPUT_DIR
from logging_config import setup_logging, get_logger


class ProgressManager:
    """
    Manages SSE progress events for character download/extract operations.

    Stores async queues per character to stream progress events to clients.
    """

    def __init__(self):
        self._async_queues: dict[str, asyncio.Queue] = {}
        self._sync_queues: dict[str, queue.Queue] = {}

    def get_sync_queue(self, character: str) -> queue.Queue:
        """Get or create a thread-safe queue for a character."""
        if character not in self._sync_queues:
            self._sync_queues[character] = queue.Queue()
        return self._sync_queues[character]

    async def emit(self, character: str, event: dict) -> None:
        """Emit a progress event for a character."""
        if character in self._async_queues:
            await self._async_queues[character].put(event)

    async def progress(
        self,
        character: str,
        stage: str,
        step: int,
        total_steps: int,
        percent: float,
        message: str,
    ) -> None:
        """Emit a progress event."""
        await self.emit(
            character,
            {
                "event": "progress",
                "stage": stage,
                "step": step,
                "total_steps": total_steps,
                "percent": percent,
                "message": message,
            },
        )

    async def complete(self, character: str) -> None:
        """Emit a complete event."""
        await self.emit(
            character,
            {
                "event": "complete",
                "stage": "",
                "step": 0,
                "total_steps": 0,
                "percent": 100.0,
                "message": "完成",
            },
        )
        await self._cleanup(character)

    async def error(self, character: str, message: str) -> None:
        """Emit an error event."""
        await self.emit(
            character,
            {
                "event": "error",
                "stage": "",
                "step": 0,
                "total_steps": 0,
                "percent": 0.0,
                "message": message,
            },
        )
        await self._cleanup(character)

    async def _cleanup(self, character: str) -> None:
        await asyncio.sleep(1)
        if character in self._async_queues:
            del self._async_queues[character]
        if character in self._sync_queues:
            del self._sync_queues[character]

    def create_callback(self, character: str):
        """Create a progress callback function for a character."""
        sync_queue = self.get_sync_queue(character)

        def callback(event: dict) -> None:
            sync_queue.put(event)
            if character in self._async_queues:
                self._async_queues[character].put_nowait(event)

        return callback

    def ensure_async_queue(self, character: str) -> asyncio.Queue:
        """Ensure async queue exists, creating from sync queue if needed."""
        if character not in self._async_queues:
            self._async_queues[character] = asyncio.Queue()
            sync_q = self._sync_queues.get(character)
            if sync_q:
                while not sync_q.empty():
                    try:
                        event = sync_q.get_nowait()
                        self._async_queues[character].put_nowait(event)
                    except queue.Empty:
                        break
        return self._async_queues[character]

    async def event_generator(self, character: str):
        """Generate SSE events for a character."""
        queue = self.ensure_async_queue(character)
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=30.0)
                yield ServerSentEvent(
                    event=event.get("event", "progress"),
                    data=str(event),
                )
                if event.get("event") in ("complete", "error"):
                    break
            except asyncio.TimeoutError:
                yield ServerSentEvent(event="ping", data="")


progress_manager = ProgressManager()

# ============================================================================
# SSE PROGRESS EVENT SCHEMA
# ============================================================================
#
# The SSE progress event schema defines the structure for real-time progress
# updates when downloading and extracting Chinese character strokes.
#
# Event types:
#   - start    : Operation has begun (download or extract)
#   - progress : Intermediate progress update
#   - stage_complete : Current stage finished
#   - complete : All operations finished successfully
#   - error    : Operation failed with error
#
# Each event is emitted as a Server-Sent Event with the following data format:
#
#   SSE_EVENT_SCHEMA = {
#       "event": str,      # Event type: "start" | "progress" | "stage_complete" | "complete" | "error"
#       "stage": str,      # Current stage: "download" | "extract"
#       "step": int,       # Current step number (0-indexed)
#       "total_steps": int,# Total number of steps in this stage
#       "percent": float,  # Overall progress percentage (0.0 - 100.0)
#       "message": str,    # Human-readable status message (e.g., "筆劃 3/11")
#   }
#
# Example events:
#   - start:    {"event": "start", "stage": "download", "step": 0, "total_steps": 2, "percent": 0.0, "message": "開始下載筆順資源..."}
#   - progress: {"event": "progress", "stage": "download", "step": 0, "total_steps": 2, "percent": 25.0, "message": "下載中: 1/2"}
#   - complete: {"event": "complete", "stage": "extract", "step": 11, "total_steps": 11, "percent": 100.0, "message": "完成"}
#   - error:    {"event": "error", "stage": "download", "step": 0, "total_steps": 2, "percent": 0.0, "message": "下載失敗: 網路錯誤"}
#
# Callback signature for progress:
#   def progress_callback(event: dict) -> None
#
# ============================================================================

setup_logging()
logger = get_logger(__name__)

stroke_service = StrokeService()
export_service = ExportService()

app = FastAPI(title="Stroke Editor API")

# Mount static files directory
static_dir = os.path.join(os.path.dirname(__file__), "static")
app.mount("/static", StaticFiles(directory=static_dir), name="static")


# In-memory state
project_state: Optional[ProjectState] = None


@app.get("/", response_class=HTMLResponse)
async def root():
    html_path = os.path.join(os.path.dirname(__file__), "static", "index.html")
    return FileResponse(html_path)


@app.get("/api/progress/{character}")
async def get_progress(character: str):
    """SSE endpoint for streaming progress events."""
    return EventSourceResponse(progress_manager.event_generator(character))


@app.get("/api/strokes/{character}")
async def get_strokes(character: str):
    global project_state

    strokes = stroke_service.load_local_strokes(character, DEFAULT_OUTPUT_DIR)

    if not strokes:
        # Emit start event
        progress_manager.ensure_async_queue(character)
        await progress_manager.emit(
            character,
            {
                "event": "start",
                "stage": "download",
                "step": 0,
                "total_steps": 2,
                "percent": 0.0,
                "message": "開始下載筆順資源...",
            },
        )

        def progress_callback(event: dict) -> None:
            progress_manager.create_callback(character)(event)

        try:
            await asyncio.to_thread(
                stroke_service.download_stroke_order,
                character,
                DEFAULT_OUTPUT_DIR,
                progress_callback=progress_callback,
            )
        except Exception as ex:
            await progress_manager.error(character, f"下載失敗: {ex}")
            raise HTTPException(status_code=500, detail=str(ex))

        # Emit extract start
        await progress_manager.emit(
            character,
            {
                "event": "progress",
                "stage": "extract",
                "step": 0,
                "total_steps": 1,
                "percent": 50.0,
                "message": "開始提取筆劃...",
            },
        )
        await progress_manager.emit(
            character,
            {
                "event": "progress",
                "stage": "extract",
                "step": 0,
                "total_steps": 1,
                "percent": 50.0,
                "message": "開始提取筆劃...",
            },
        )

        try:
            await progress_manager.emit(
                character,
                {
                    "event": "progress",
                    "stage": "extract",
                    "step": 0,
                    "total_steps": 2,
                    "percent": 50.0,
                    "message": "從 API 獲取筆劃資料...",
                },
            )
            xml_data = fetch_stroke_xml(character)
            await progress_manager.emit(
                character,
                {
                    "event": "progress",
                    "stage": "extract",
                    "step": 1,
                    "total_steps": 2,
                    "percent": 75.0,
                    "message": "解析筆劃資料...",
                },
            )
            strokes = parse_stroke_xml(xml_data)
            await progress_manager.emit(
                character,
                {
                    "event": "progress",
                    "stage": "extract",
                    "step": 2,
                    "total_steps": 2,
                    "percent": 90.0,
                    "message": "匯出 SVG 檔案...",
                },
            )
            export_stroke_svgs(strokes, character, DEFAULT_OUTPUT_DIR)
        except (FetchError, ParseError) as ex:
            logger.warning(f"API fetch failed: {ex}, trying PNG fallback...")
            await progress_manager.emit(
                character,
                {
                    "event": "progress",
                    "stage": "extract",
                    "step": 0,
                    "total_steps": 1,
                    "percent": 50.0,
                    "message": "API 失敗，改用 PNG 提取...",
                },
            )
            try:
                await asyncio.to_thread(
                    extract_character_strokes,
                    character,
                    DEFAULT_OUTPUT_DIR,
                    progress_callback=progress_callback,
                )
            except Exception as ex:
                await progress_manager.error(character, f"Extraction failed: {ex}")
                logger.error(f"Extraction failed for character {character}: {ex}")

        # Emit complete
        await progress_manager.complete(character)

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
