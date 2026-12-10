"""Gap report generation (markdown and PDF) for shortlisted GapItems."""

from __future__ import annotations

import io
import json
import logging
from typing import Any

from sqlalchemy.orm import Session

from app.models import GapItem, Paper

logger = logging.getLogger(__name__)


def _get_shortlisted(db: Session, dataset_id: int) -> list[GapItem]:
    return (
        db.query(GapItem)
        .filter(GapItem.dataset_id == dataset_id, GapItem.status == "shortlisted")
        .order_by(GapItem.type.asc(), GapItem.score.desc())
        .all()
    )


def _paper_ref(db: Session, paper_id: str) -> str:
    """Build a reference string from the database."""
    paper = db.get(Paper, paper_id)
    if paper is None:
        return f"[{paper_id}]"
    authors_raw = json.loads(paper.authors_json or "[]")
    first_author = authors_raw[0] if authors_raw else "Unknown"
    year = paper.year or "n.d."
    title = paper.title or paper_id
    venue = paper.venue or ""
    doi = paper.doi or paper.url or ""
    ref = f"{first_author} et al. ({year}). {title}."
    if venue:
        ref += f" {venue}."
    if doi:
        ref += f" {doi}"
    return ref


def build_gap_report_md(db: Session, dataset_id: int) -> str:
    items = _get_shortlisted(db, dataset_id)
    if not items:
        return "# Gap Report\n\nNo shortlisted gaps found.\n"

    lines = ["# Gap Report", "", f"*{len(items)} shortlisted gap(s)*", ""]

    # Collect all referenced paper IDs
    all_paper_ids: list[str] = []
    item_paper_ids: list[list[str]] = []

    for item in items:
        ev = json.loads(item.evidence_json or "{}")
        pids: list[str] = []
        _collect_paper_ids(ev, item.type, pids)
        item_paper_ids.append(pids)
        all_paper_ids.extend(pids)

    # Deduplicate while preserving order
    seen: set[str] = set()
    unique_pids: list[str] = []
    for pid in all_paper_ids:
        if pid not in seen:
            seen.add(pid)
            unique_pids.append(pid)

    # P-number mapping
    p_map: dict[str, int] = {pid: i + 1 for i, pid in enumerate(unique_pids)}

    for item, pids in zip(items, item_paper_ids):
        lines.append(f"## {item.title}")
        lines.append(f"*Type: {item.type} | Score: {item.score:.2f}*")
        lines.append("")
        lines.append(item.summary)
        lines.append("")

        ev = json.loads(item.evidence_json or "{}")
        _write_evidence_md(lines, ev, item.type)

        if pids:
            lines.append("**Supporting papers:** " + ", ".join(f"[P{p_map[pid]}]" for pid in pids if pid in p_map))
        lines.append("")
        lines.append("---")
        lines.append("")

    # Reference list
    lines.append("## References")
    lines.append("")
    for pid in unique_pids:
        lines.append(f"[P{p_map[pid]}] {_paper_ref(db, pid)}")

    return "\n".join(lines)


def _collect_paper_ids(ev: dict[str, Any], gap_type: str, out: list[str]) -> None:
    if gap_type == "combination":
        for key in ("top_papers_a", "top_papers_b", "bridge_papers"):
            for p in ev.get(key) or []:
                pid = p.get("id")
                if pid:
                    out.append(str(pid))
    elif gap_type == "emerging":
        for p in ev.get("recent_papers") or []:
            pid = p.get("id")
            if pid:
                out.append(str(pid))
    elif gap_type == "stated":
        for sp in ev.get("supporting_papers") or []:
            pid = sp.get("paper_id")
            if pid:
                out.append(str(pid))
    elif gap_type == "regional":
        for p in ev.get("top_papers") or []:
            pid = p.get("id")
            if pid:
                out.append(str(pid))


def _write_evidence_md(lines: list[str], ev: dict[str, Any], gap_type: str) -> None:
    if gap_type == "combination":
        ca = ev.get("cluster_a") or {}
        cb = ev.get("cluster_b") or {}
        lines.append(f"- **Topics:** {ca.get('label', '?')} ({ca.get('size', '?')} papers) "
                     f"× {cb.get('label', '?')} ({cb.get('size', '?')} papers)")
        lines.append(f"- **Expected overlap:** {ev.get('expected', 0):.1f}, "
                     f"**Observed:** {ev.get('observed', 0):.0f}")
        lines.append(f"- **Centroid similarity:** {ev.get('similarity', 0):.2f}")
    elif gap_type == "emerging":
        lines.append(f"- **Cluster size:** {ev.get('size', '?')} papers "
                     f"(dataset median: {ev.get('median_size', '?')})")
        lines.append(f"- **Relative slope:** {ev.get('relative_slope', 0)*100:.1f}%/yr")
    elif gap_type == "stated":
        lines.append(f"- **Supported by:** {ev.get('n_papers', 0)} papers")
        for sp in (ev.get("supporting_papers") or [])[:3]:
            lines.append(f"  - "{sp.get('statement', '')}" — {sp.get('paper_title', '')[:60]}")
    elif gap_type == "regional":
        lines.append(f"- **Country:** {ev.get('country', '?')}")
        lines.append(f"- **Country share in cluster:** {ev.get('country_share', 0)*100:.1f}%")
        lines.append(f"- **Dataset baseline:** {ev.get('baseline_share', 0)*100:.1f}%")
        lines.append(f"- **Country data coverage:** {ev.get('coverage_pct', 0):.0f}%")


def build_gap_report_pdf(db: Session, dataset_id: int) -> bytes:
    """Build a PDF gap report using reportlab."""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import cm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, HRFlowable
        from reportlab.lib import colors
    except ImportError:
        logger.warning("reportlab not installed; returning empty PDF bytes")
        return b""

    md_text = build_gap_report_md(db, dataset_id)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=2.5 * cm,
        rightMargin=2.5 * cm,
        topMargin=2.5 * cm,
        bottomMargin=2.5 * cm,
    )
    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle(
        "AtlasTitle",
        parent=styles["Title"],
        fontSize=18,
        spaceAfter=12,
        textColor=colors.HexColor("#12263A"),
    )
    h2_style = ParagraphStyle(
        "AtlasH2",
        parent=styles["Heading2"],
        fontSize=13,
        spaceBefore=16,
        spaceAfter=6,
        textColor=colors.HexColor("#1D5C7A"),
    )
    body_style = ParagraphStyle(
        "AtlasBody",
        parent=styles["Normal"],
        fontSize=10,
        spaceAfter=4,
        leading=14,
    )
    ref_style = ParagraphStyle(
        "AtlasRef",
        parent=styles["Normal"],
        fontSize=9,
        spaceAfter=3,
        leftIndent=18,
        firstLineIndent=-18,
        leading=13,
    )

    for line in md_text.split("\n"):
        if line.startswith("# "):
            story.append(Paragraph(line[2:], title_style))
        elif line.startswith("## "):
            story.append(HRFlowable(width="100%", color=colors.HexColor("#C9D4D8")))
            story.append(Paragraph(line[3:], h2_style))
        elif line.startswith("- "):
            story.append(Paragraph("• " + line[2:], body_style))
        elif line.startswith("[P"):
            story.append(Paragraph(line, ref_style))
        elif line.startswith("*") and line.endswith("*"):
            story.append(Paragraph(f"<i>{line.strip('*')}</i>", body_style))
        elif line.strip() == "---":
            story.append(Spacer(1, 8))
        elif line.strip():
            story.append(Paragraph(line, body_style))
        else:
            story.append(Spacer(1, 6))

    doc.build(story)
    return buf.getvalue()
