"""Export service for outputting strokes to various formats."""

import json
import os


class ExportService:
    """Service for exporting stroke data to SVG and JSON formats."""

    @staticmethod
    def _apply_transform(stroke: dict, transform_func: callable) -> dict:
        """Apply transform function to stroke without modifying original.

        Args:
            stroke: Original stroke dictionary
            transform_func: Function to transform the path

        Returns:
            Transformed stroke dictionary (new dict, not modifying original)
        """
        transformed = stroke.copy()
        transformed["path"] = transform_func(stroke["path"])
        return transformed

    @staticmethod
    def _stroke_to_svg_element(stroke: dict) -> str:
        """Convert a stroke dict to an SVG path element string.

        Args:
            stroke: Stroke dictionary with path and color

        Returns:
            SVG path element string
        """
        path = stroke["path"]
        color = stroke.get("color", "#000000")
        return f'<path d="{path}" fill="{color}"/>'

    def export_individual_svgs(
        self,
        strokes: list[dict],
        character: str,
        output_dir: str,
        transform_func: callable,
    ) -> list[str]:
        """Export each stroke as an individual SVG file.

        Args:
            strokes: List of stroke dictionaries
            character: Character string for filename
            output_dir: Directory to write SVG files
            transform_func: Function to transform paths before export

        Returns:
            List of created file paths
        """
        os.makedirs(output_dir, exist_ok=True)
        created_files = []

        for stroke in strokes:
            # Apply transform without modifying original
            transformed_stroke = self._apply_transform(stroke, transform_func)

            # Generate SVG content
            path_element = self._stroke_to_svg_element(transformed_stroke)
            svg_content = f'<svg fill="{transformed_stroke.get("color", "#000000")}" width="540" height="540" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 540 540">{path_element}</svg>'

            # Write file
            index = stroke["index"]
            filename = f"{character}_stroke_{index:02d}.svg"
            filepath = os.path.join(output_dir, filename)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(svg_content)
            created_files.append(filepath)

        return created_files

    def export_combined_svg(
        self,
        strokes: list[dict],
        character: str,
        output_path: str,
        canvas_size: tuple,
        transform_func: callable,
    ) -> str:
        """Export all strokes as a single combined SVG file.

        Args:
            strokes: List of stroke dictionaries
            character: Character string (for reference)
            output_path: Path for the output SVG file
            canvas_size: Tuple of (width, height) for the SVG
            transform_func: Function to transform paths before export

        Returns:
            Path to the created file
        """
        width, height = canvas_size

        # Apply transforms and generate path elements
        path_elements = []
        for stroke in strokes:
            transformed_stroke = self._apply_transform(stroke, transform_func)
            path_elements.append(self._stroke_to_svg_element(transformed_stroke))

        # Combine all paths in single SVG
        svg_content = f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">{"".join(path_elements)}</svg>'

        # Ensure parent directory exists
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(svg_content)

        return output_path

    def export_json(
        self, strokes: list[dict], character: str, output_path: str, canvas_size: tuple
    ) -> str:
        """Export strokes as JSON file without transforms.

        Args:
            strokes: List of stroke dictionaries
            character: Character string
            output_path: Path for the output JSON file
            canvas_size: Tuple of (width, height)

        Returns:
            Path to the created file
        """
        width, height = canvas_size

        # Create export data without modifying original strokes
        export_data = {
            "character": character,
            "canvas_size": [width, height],
            "strokes": strokes,  # Original stroke data
        }

        # Ensure parent directory exists
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(json.dumps(export_data, indent=2, ensure_ascii=False))

        return output_path
