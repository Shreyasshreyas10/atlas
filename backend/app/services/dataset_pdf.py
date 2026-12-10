"""Dataset landscape report PDF service using Matplotlib and ReportLab per SPEC 7."""

from __future__ import annotations

import html
import io
import json
from datetime import datetime, timezone
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    HRFlowable,
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy.orm import Session

from app.models import Cluster, Dataset, Gap, Idea


def _get_pyplot():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt


TREND_COLORS = {
    "rising": "#f97316",
    "steady": "#14b8a6",
    "fading": "#64748b",
    "insufficient": "#94a3b8",
}


def render_map_image(clusters: list[Cluster], gaps: list[Gap]) -> bytes:
    """Render topic map with cluster bubbles and dashed gap lines to PNG bytes."""
    plt = _get_pyplot()
    fig, ax = plt.subplots(figsize=(7.0, 4.8), dpi=150)
    fig.patch.set_facecolor("#0f172a")
    ax.set_facecolor("#1e293b")

    # 1. Draw dashed gap lines between clusters
    cluster_pos = {c.id: (c.x or 0.0, c.y or 0.0) for c in clusters}
    for g in gaps[:10]:
        if g.cluster_a in cluster_pos and g.cluster_b in cluster_pos:
            x0, y0 = cluster_pos[g.cluster_a]
            x1, y1 = cluster_pos[g.cluster_b]
            ax.plot([x0, x1], [y0, y1], color="#f59e0b", linestyle="--", linewidth=1.5, alpha=0.8, zorder=1)

    # 2. Draw cluster bubbles
    for c in clusters:
        x, y = c.x or 0.0, c.y or 0.0
        color = TREND_COLORS.get(c.trend_label or "steady", "#14b8a6")
        size = max(80, min(1200, (c.size or 20) * 12))
        ax.scatter([x], [y], s=size, color=color, alpha=0.75, edgecolors="#ffffff", linewidths=1.2, zorder=2)
        label_text = f"#{c.idx + 1} {c.label[:18]}"
        ax.annotate(
            label_text,
            (x, y),
            fontsize=7,
            fontweight="bold",
            color="#f8fafc",
            ha="center",
            va="center",
            zorder=3,
        )

    ax.set_title("Topic Map & Priority Research Gaps", color="#f8fafc", fontsize=11, fontweight="bold", pad=10)
    ax.tick_params(colors="#64748b", labelsize=8)
    for spine in ax.spines.values():
        spine.set_color("#334155")
    ax.grid(True, linestyle=":", color="#334155", alpha=0.5)

    buf = io.BytesIO()
    plt.tight_layout()
    fig.savefig(buf, format="png", facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close(fig)
    return buf.getvalue()


def render_trends_image(clusters: list[Cluster]) -> bytes:
    """Render yearly cluster share trends to PNG bytes."""
    plt = _get_pyplot()
    fig, ax = plt.subplots(figsize=(7.0, 3.6), dpi=150)
    fig.patch.set_facecolor("#0f172a")
    ax.set_facecolor("#1e293b")

    # Determine complete years from cluster data
    all_years: set[int] = set()
    cluster_year_maps = []
    for c in clusters[:8]:
        counts = json.loads(c.yearly_counts_json or "{}")
        y_map = {int(k): v for k, v in counts.items() if str(k).isdigit()}
        all_years.update(y_map.keys())
        cluster_year_maps.append((c, y_map))

    sorted_years = sorted(all_years)
    if sorted_years:
        for c, y_map in cluster_year_maps:
            vals = [y_map.get(y, 0) for y in sorted_years]
            tot = sum(vals)
            shares = [(v / tot * 100) if tot > 0 else 0 for v in vals]
            color = TREND_COLORS.get(c.trend_label or "steady", "#14b8a6")
            ax.plot(sorted_years, shares, label=f"#{c.idx+1} {c.label[:16]}", color=color, linewidth=1.8, marker="o", markersize=3.5)

    ax.set_title("Cluster Share of Research Over Time (%)", color="#f8fafc", fontsize=11, fontweight="bold", pad=10)
    ax.tick_params(colors="#64748b", labelsize=8)
    for spine in ax.spines.values():
        spine.set_color("#334155")
    ax.grid(True, linestyle=":", color="#334155", alpha=0.5)

    if sorted_years:
        leg = ax.legend(fontsize=7, facecolor="#0f172a", edgecolor="#334155", loc="upper left")
        for text in leg.get_texts():
            text.set_color("#f8fafc")

    buf = io.BytesIO()
    plt.tight_layout()
    fig.savefig(buf, format="png", facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close(fig)
    return buf.getvalue()


def build_dataset_report_pdf(db: Session, dataset_id: int) -> bytes:
    """Generate a comprehensive landscape report PDF with charts and evidence."""
    dataset = db.get(Dataset, dataset_id)
    if not dataset:
        raise ValueError(f"Dataset #{dataset_id} not found")

    clusters = db.query(Cluster).filter(Cluster.dataset_id == dataset_id).order_by(Cluster.idx).all()
    gaps = db.query(Gap).filter(Gap.dataset_id == dataset_id).order_by(Gap.score.desc()).all()
    ideas = db.query(Idea).filter(Idea.dataset_id == dataset_id).all()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=44,
        rightMargin=44,
        topMargin=44,
        bottomMargin=44,
    )

    base_styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "DocTitle",
        parent=base_styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#0f172a"),
        alignment=0,
        spaceAfter=4,
    )
    meta_style = ParagraphStyle(
        "DocMeta",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#64748b"),
        spaceAfter=10,
    )
    h1_style = ParagraphStyle(
        "SectionH1",
        parent=base_styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#1e293b"),
        spaceBefore=12,
        spaceAfter=4,
    )
    cell_style = ParagraphStyle(
        "Cell",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#334155"),
    )
    bold_cell = ParagraphStyle(
        "BoldCell",
        parent=base_styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#1e293b"),
    )

    story: list[Any] = []

    # Title & Metadata
    clean_title = html.escape(dataset.name or "Research Landscape Report")
    story.append(Paragraph(f"ATLAS Research Landscape Report: {clean_title}", title_style))

    meta_parts = [
        f"Query: &ldquo;{html.escape(dataset.query)}&rdquo;",
        f"Period: {dataset.year_from}–{dataset.year_to}",
        f"Total Papers: {dataset.max_papers:,}",
        f"Clusters: {len(clusters)}",
        f"Date: {datetime.now(timezone.utc).strftime('%Y-%m-%d')}",
    ]
    story.append(Paragraph(" &bull; ".join(meta_parts), meta_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#cbd5e1"), spaceAfter=10))

    # Section 1: Topic Map with Matplotlib
    story.append(Paragraph("1. Topic Map & Research Gaps", h1_style))
    map_bytes = render_map_image(clusters, gaps)
    story.append(Image(io.BytesIO(map_bytes), width=524, height=360))
    story.append(Spacer(1, 10))

    # Section 2: Trends Chart with Matplotlib & Table
    story.append(Paragraph("2. Research Trajectories & Yearly Trends", h1_style))
    trends_bytes = render_trends_image(clusters)
    story.append(Image(io.BytesIO(trends_bytes), width=524, height=270))
    story.append(Spacer(1, 8))

    # Trends Table
    cluster_rows = [[
        Paragraph("<b>Cluster</b>", bold_cell),
        Paragraph("<b>Topic Label</b>", bold_cell),
        Paragraph("<b>Papers</b>", bold_cell),
        Paragraph("<b>Trend</b>", bold_cell),
        Paragraph("<b>Rel Slope</b>", bold_cell),
    ]]
    for c in clusters[:10]:
        slope_str = f"{c.relative_slope:+.2f}" if c.relative_slope is not None else "N/A"
        cluster_rows.append([
            Paragraph(f"#{c.idx+1}", cell_style),
            Paragraph(html.escape(c.label), cell_style),
            Paragraph(str(c.size), cell_style),
            Paragraph(f"<font color='{TREND_COLORS.get(c.trend_label, '#000')}'><b>{c.trend_label}</b></font>", cell_style),
            Paragraph(slope_str, cell_style),
        ])
    tbl_clusters = Table(cluster_rows, colWidths=[50, 244, 60, 90, 80])
    tbl_clusters.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(tbl_clusters)
    story.append(Spacer(1, 10))

    # Section 3: Research Gaps
    story.append(Paragraph("3. Priority Under-Explored Research Gaps", h1_style))
    c_map = {c.id: c for c in clusters}
    gap_rows = [[
        Paragraph("<b>Topic Pair</b>", bold_cell),
        Paragraph("<b>Observed</b>", bold_cell),
        Paragraph("<b>Expected</b>", bold_cell),
        Paragraph("<b>Score</b>", bold_cell),
        Paragraph("<b>Synthesis Description</b>", bold_cell),
    ]]
    for g in gaps[:6]:
        ca = c_map.get(g.cluster_a)
        cb = c_map.get(g.cluster_b)
        pair_str = f"#{ca.idx+1 if ca else '?' } & #{cb.idx+1 if cb else '?'}"
        desc = f"Active topics ({ca.size if ca else 0} and {cb.size if cb else 0} papers). Expected {g.expected:.1f} bridge papers, but only {g.observed:.1f} exist."
        gap_rows.append([
            Paragraph(pair_str, bold_cell),
            Paragraph(f"{g.observed:.1f}", cell_style),
            Paragraph(f"{g.expected:.1f}", cell_style),
            Paragraph(f"{g.score:.2f}", bold_cell),
            Paragraph(html.escape(desc), cell_style),
        ])
    tbl_gaps = Table(gap_rows, colWidths=[70, 50, 50, 50, 304])
    tbl_gaps.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(tbl_gaps)
    story.append(Spacer(1, 6))

    # Disclaimer Note per SPEC 6.8
    disclaimer = (
        "<b>Notice:</b> Research gaps are detected via embedding vector similarity and co-membership "
        "distributions. They represent empirical starting points for inquiry, not definitive proof of novelty."
    )
    story.append(Paragraph(disclaimer, meta_style))
    story.append(Spacer(1, 10))

    # Section 4: Recommended Ideas
    if ideas:
        story.append(Paragraph("4. Grounded Research Proposals", h1_style))
        for idx, idea in enumerate(ideas[:3], 1):
            q_p = Paragraph(f"<b>Idea {idx}: {html.escape(idea.question)}</b>", bold_cell)
            m_p = Paragraph(f"<b>Method:</b> {html.escape(idea.method)}", cell_style)
            r_p = Paragraph(f"<b>Rationale:</b> {html.escape(idea.rationale)}", cell_style)
            card = Table([[q_p], [m_p], [r_p]], colWidths=[524])
            card.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#cbd5e1")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]))
            story.append(card)
            story.append(Spacer(1, 6))

    doc.build(story)
    return buffer.getvalue()
