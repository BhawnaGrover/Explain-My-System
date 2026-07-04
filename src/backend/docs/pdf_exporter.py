from __future__ import annotations

from pathlib import Path

from backend.docs.generator import GeneratedDocument


class PdfExporter:
    """Export markdown documentation to a simple PDF."""

    def export(self, document: GeneratedDocument, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.pdfgen import canvas

            c = canvas.Canvas(str(output_path), pagesize=letter)
            width, height = letter
            y = height - 50
            c.setFont("Helvetica-Bold", 14)
            c.drawString(50, y, document.title[:80])
            y -= 30
            c.setFont("Helvetica", 10)
            for line in document.content_markdown.splitlines():
                if y < 50:
                    c.showPage()
                    c.setFont("Helvetica", 10)
                    y = height - 50
                c.drawString(50, y, line[:100])
                y -= 14
            c.save()
            return output_path
        except ImportError:
            output_path.write_text(document.content_markdown, encoding="utf-8")
            return output_path.with_suffix(".md")
