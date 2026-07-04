from __future__ import annotations

import subprocess
from pathlib import Path


class DiagramExporter:
    """Export Mermaid diagrams to SVG (and PNG when mermaid-cli is available)."""

    def export_svg(self, mermaid_source: str, output_path: Path) -> Path | None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        mmd = output_path.with_suffix(".mmd")
        mmd.write_text(mermaid_source, encoding="utf-8")
        try:
            subprocess.run(
                ["npx", "--yes", "@mermaid-js/mermaid-cli@10", "-i", str(mmd), "-o", str(output_path)],
                check=True,
                capture_output=True,
                timeout=60,
            )
            return output_path if output_path.exists() else None
        except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
            svg = self._simple_svg_wrapper(mermaid_source)
            output_path.write_text(svg, encoding="utf-8")
            return output_path

    @staticmethod
    def _simple_svg_wrapper(mermaid_source: str) -> str:
        escaped = (
            mermaid_source.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        return (
            '<?xml version="1.0" encoding="UTF-8"?>'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="600">'
            f'<foreignObject width="100%" height="100%">'
            f"<div xmlns=\"http://www.w3.org/1999/xhtml\">"
            f"<pre style='font-family:monospace;font-size:12px'>{escaped}</pre>"
            f"</div></foreignObject></svg>"
        )
