"""PDF export service using ReportLab per SPEC 6.11."""

from __future__ import annotations

import html
import re
from io import BytesIO
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)


def _clean_markdown_to_xml(text: str) -> str:
    """Escape XML characters while converting markdown bold/italics to ReportLab tags."""
    # First escape HTML/XML characters
    escaped = html.escape(text.strip())

    # Convert **bold** or __bold__ to <b>bold</b>
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)
    escaped = re.sub(r"__(.+?)__", r"<b>\1</b>", escaped)

    # Convert *italic* or _italic_ to <i>italic</i>
    escaped = re.sub(r"\*(.+?)\*", r"<i>\1</i>", escaped)
    escaped = re.sub(r"_(.+?)_", r"<i>\1</i>", escaped)

    # Highlight inline citations like [P1] or [P12]
    escaped = re.sub(
        r"\[(P\d+)\]",
        r'<font color="#4338ca"><b>[\1]</b></font>',
        escaped,
    )
    return escaped


def build_review_pdf(
    title: str,
    markdown_content: str,
    references: list[dict[str, Any]],
    metadata: dict[str, Any] | None = None,
) -> bytes:
    """Generate a clean, publication-ready PDF document for a literature review."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=54,
    )

    base_styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        "DocTitle",
        parent=base_styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#0f172a"),
        alignment=0,
        spaceAfter=6,
    )
    meta_style = ParagraphStyle(
        "DocMeta",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#64748b"),
        spaceAfter=12,
    )
    h1_style = ParagraphStyle(
        "SectionH1",
        parent=base_styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=14,
        leading=18,
        textColor=colors.HexColor("#1e293b"),
        spaceBefore=14,
        spaceAfter=6,
        keepWithNext=True,
    )
    h2_style = ParagraphStyle(
        "SectionH2",
        parent=base_styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#334155"),
        spaceBefore=10,
        spaceAfter=4,
        keepWithNext=True,
    )
    body_style = ParagraphStyle(
        "BodyDark",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=14.5,
        textColor=colors.HexColor("#1e293b"),
        spaceAfter=8,
    )
    bullet_style = ParagraphStyle(
        "BulletItem",
        parent=body_style,
        leftIndent=16,
        firstLineIndent=-10,
        spaceAfter=4,
    )
    ref_style = ParagraphStyle(
        "RefEntry",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12.5,
        textColor=colors.HexColor("#334155"),
        leftIndent=24,
        firstLineIndent=-24,
        spaceAfter=5,
    )

    story: list[Any] = []

    # Title & Metadata
    clean_title = html.escape(title.strip() or "Literature Review")
    story.append(Paragraph(clean_title, title_style))

    meta_parts: list[str] = []
    if metadata:
        if metadata.get("created_at"):
            meta_parts.append(f"Generated: {metadata['created_at'][:10]}")
        if metadata.get("scope"):
            meta_parts.append(f"Scope: {html.escape(str(metadata['scope']))}")
        if metadata.get("focus"):
            meta_parts.append(f"Focus: {html.escape(str(metadata['focus']))}")
        if metadata.get("papers_count"):
            meta_parts.append(f"Citations: {metadata['papers_count']} papers")

    if meta_parts:
        story.append(Paragraph(" &bull; ".join(meta_parts), meta_style))

    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0"), spaceAfter=14))

    # Parse body lines from markdown (skip any duplicate ## References section if present in markdown text)
    lines = markdown_content.split("\n")
    in_references_block = False

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue

        # Check if entering references block
        if re.match(r"^#{1,3}\s+References", line, re.IGNORECASE):
            in_references_block = True
            break

        if in_references_block:
            continue

        if line.startswith("# "):
            heading_text = _clean_markdown_to_xml(line[2:])
            story.append(Paragraph(heading_text, h1_style))
        elif line.startswith("## "):
            heading_text = _clean_markdown_to_xml(line[3:])
            story.append(Paragraph(heading_text, h1_style))
        elif line.startswith("### "):
            heading_text = _clean_markdown_to_xml(line[4:])
            story.append(Paragraph(heading_text, h2_style))
        elif line.startswith("- ") or line.startswith("* "):
            bullet_text = "&bull; " + _clean_markdown_to_xml(line[2:])
            story.append(Paragraph(bullet_text, bullet_style))
        else:
            # Body paragraph
            para_text = _clean_markdown_to_xml(line)
            story.append(Paragraph(para_text, body_style))

    # Code-built References section
    if references:
        story.append(Spacer(1, 12))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0"), spaceAfter=10))
        story.append(Paragraph("References", h1_style))
        story.append(Spacer(1, 4))

        for ref in references:
            tag = ref.get("tag") or "P"
            formatted = ref.get("formatted")
            if not formatted:
                authors = ", ".join(ref.get("authors") or []) or "Unknown Authors"
                year = ref.get("year") or "n.d."
                p_title = ref.get("title") or "Untitled"
                venue = f" <i>{ref['venue']}</i>." if ref.get("venue") else ""
                url = f" {ref['doi'] or ref.get('url') or ''}"
                formatted = f"[{tag}] {authors} ({year}). {p_title}.{venue}{url}"

            if "<i>" in formatted and "</i>" in formatted:
                parts = re.split(r"(<i>.*?</i>)", formatted)
                escaped_parts = []
                for part in parts:
                    if part.startswith("<i>") and part.endswith("</i>"):
                        escaped_parts.append(f"<i>{html.escape(part[3:-4])}</i>")
                    else:
                        escaped_parts.append(html.escape(part))
                escaped_ref = "".join(escaped_parts)
            else:
                escaped_ref = html.escape(formatted)

            # Re-format tag prefix with bold color
            escaped_ref = re.sub(
                r"^\[(P\d+)\]",
                r'<font color="#4338ca"><b>[\1]</b></font>',
                escaped_ref,
            )
            story.append(Paragraph(escaped_ref, ref_style))

    doc.build(story)
    return buffer.getvalue()
