"""PDF report generator — tries weasyprint then falls back to HTML file."""
from __future__ import annotations
from core.logging.logger import get_logger
log = get_logger(__name__)

class PDFGenerator:
    """Generate PDF reports from HTML content."""

    def generate(self, report_html: str, output_path: str) -> bool:
        """Convert HTML to PDF.

        Args:
            report_html: HTML content string.
            output_path: Path to write PDF file.

        Returns:
            True if successful.
        """
        # Try weasyprint
        try:
            from weasyprint import HTML
            HTML(string=report_html).write_pdf(output_path)
            log.info("PDF generated via weasyprint: %s", output_path)
            return True
        except ImportError:
            pass
        except Exception as e:
            log.warning("weasyprint failed: %s", e)

        # Fallback: save as HTML with .pdf extension note
        html_path = output_path.replace(".pdf", ".html")
        try:
            from pathlib import Path
            Path(html_path).write_text(report_html, encoding="utf-8")
            log.info("PDF not available — saved as HTML: %s", html_path)
            return True
        except Exception as e:
            log.error("Report save failed: %s", e)
            return False
