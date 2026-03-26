"""Data models for stroke editor."""

from dataclasses import dataclass, field
from typing import List

from pydantic import BaseModel


@dataclass
class StrokeTransform:
    """Transform parameters for a stroke.

    Represents the geometric transformation applied to a stroke
    including rotation, translation, and mirroring.
    """

    rotation: float = 0.0  # degrees
    translate_x: float = 0.0
    translate_y: float = 0.0
    mirror_h: bool = False  # horizontal mirror
    mirror_v: bool = False  # vertical mirror

    def __post_init__(self) -> None:
        """Validate transform parameters."""
        if not isinstance(self.rotation, (int, float)):
            raise TypeError("rotation must be a number")
        if not isinstance(self.translate_x, (int, float)):
            raise TypeError("translate_x must be a number")
        if not isinstance(self.translate_y, (int, float)):
            raise TypeError("translate_y must be a number")
        if not isinstance(self.mirror_h, bool):
            raise TypeError("mirror_h must be a boolean")
        if not isinstance(self.mirror_v, bool):
            raise TypeError("mirror_v must be a boolean")


@dataclass
class EditableStroke:
    """Represents an editable stroke in a character.

    Attributes:
        index: Zero-based index of the stroke in the character.
        path: SVG path data string (e.g., "M x y L x y ... Z").
        color: Hex color string for the stroke.
        rotation: Rotation angle in degrees (default: 0.0).
        translate_x: Horizontal translation offset (default: 0.0).
        translate_y: Vertical translation offset (default: 0.0).
        mirror_h: Whether to mirror horizontally (default: False).
        mirror_v: Whether to mirror vertically (default: False).
    """

    index: int
    path: str
    color: str
    rotation: float = 0.0
    translate_x: float = 0.0
    translate_y: float = 0.0
    mirror_h: bool = False
    mirror_v: bool = False

    def __post_init__(self) -> None:
        """Validate stroke data."""
        if not isinstance(self.index, int) or self.index < 0:
            raise ValueError("index must be a non-negative integer")
        if not isinstance(self.path, str):
            raise TypeError("path must be a string")
        if not isinstance(self.color, str):
            raise TypeError("color must be a string")
        if not isinstance(self.rotation, (int, float)):
            raise TypeError("rotation must be a number")
        if not isinstance(self.translate_x, (int, float)):
            raise TypeError("translate_x must be a number")
        if not isinstance(self.translate_y, (int, float)):
            raise TypeError("translate_y must be a number")
        if not isinstance(self.mirror_h, bool):
            raise TypeError("mirror_h must be a boolean")
        if not isinstance(self.mirror_v, bool):
            raise TypeError("mirror_v must be a boolean")

    @property
    def transform(self) -> StrokeTransform:
        """Get transform as StrokeTransform instance."""
        return StrokeTransform(
            rotation=self.rotation,
            translate_x=self.translate_x,
            translate_y=self.translate_y,
            mirror_h=self.mirror_h,
            mirror_v=self.mirror_v,
        )


@dataclass
class CharacterProject:
    """Represents a character decomposition project.

    Contains a character and its component strokes with
    canvas configuration.

    Attributes:
        character: The character string (e.g., "高").
        strokes: List of EditableStroke objects.
        canvas_size: Tuple of (width, height) for the canvas.
    """

    character: str
    strokes: List[EditableStroke] = field(default_factory=list)
    canvas_size: tuple[int, int] = (540, 540)

    def __post_init__(self) -> None:
        """Validate project data."""
        if not isinstance(self.character, str) or len(self.character) != 1:
            raise ValueError("character must be a single character string")
        if not isinstance(self.strokes, list):
            raise TypeError("strokes must be a list")
        for i, stroke in enumerate(self.strokes):
            if not isinstance(stroke, EditableStroke):
                raise TypeError(f"strokes[{i}] must be an EditableStroke")
        if not isinstance(self.canvas_size, tuple) or len(self.canvas_size) != 2:
            raise TypeError("canvas_size must be a tuple of (width, height)")
        width, height = self.canvas_size
        if not isinstance(width, int) or width <= 0:
            raise ValueError("canvas width must be a positive integer")
        if not isinstance(height, int) or height <= 0:
            raise ValueError("canvas height must be a positive integer")

    def add_stroke(self, stroke: EditableStroke) -> None:
        """Add a stroke to the project.

        Args:
            stroke: EditableStroke to add.
        """
        if not isinstance(stroke, EditableStroke):
            raise TypeError("stroke must be an EditableStroke")
        self.strokes.append(stroke)

    def get_stroke(self, index: int) -> EditableStroke | None:
        for stroke in self.strokes:
            if stroke.index == index:
                return stroke
        return None


class StrokeInput(BaseModel):
    character: str


class ApiStrokeTransform(BaseModel):
    rotation: float = 0
    translate_x: float = 0
    translate_y: float = 0
    mirror_h: bool = False
    mirror_v: bool = False
    scale_x: float = 1.0
    scale_y: float = 1.0


class StrokeUpdate(BaseModel):
    index: int
    transform: ApiStrokeTransform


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


class ApiProjectState(BaseModel):
    character: str
    strokes: list[StrokeResponse]
    canvas_size: tuple[int, int] = (540, 540)


StrokeTransform = ApiStrokeTransform
ProjectState = ApiProjectState
