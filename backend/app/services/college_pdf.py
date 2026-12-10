"""PDF export service for College Research Intelligence Brief per SPEC 6.12."""

from __future__ import annotations

import html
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
    Table,
    TableStyle,
)


def build_college_report_pdf(report: dict[str, Any]) -> bytes:
    """Generate a clean, executive PDF brief for an institution research report."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=44,
        rightMargin=44,
        topMargin=44,
        bottomMargin=44,
    )

    base_styles = getSampleStyleSheet()

    # Custom typography
    title_style = ParagraphStyle(
        "BriefTitle",
        parent=base_styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#0f172a"),
        alignment=0,
        spaceAfter=4,
    )
    meta_style = ParagraphStyle(
        "BriefMeta",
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
    body_style = ParagraphStyle(
        "BodyText",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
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
    cell_style = ParagraphStyle(
        "NormCell",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#334155"),
    )
    warn_style = ParagraphStyle(
        "WarnStyle",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#991b1b"),
    )

    story: list[Any] = []

    # Title & Metadata
    inst_name = html.escape(report.get("name") or "Institution Research Brief")
    story.append(Paragraph(f"Research Intelligence Brief: {inst_name}", title_style))

    year_from = report.get("year_from", 2018)
    year_to = report.get("year_to", 2024)
    baseline_country = report.get("baseline_country", "IN")
    total_works = report.get("total_works", 0)

    inst_ids = report.get("institution_ids", [])
    aff_vars = report.get("affiliation_variants", [])
    merged_info = []
    if inst_ids:
        merged_info.append(f"Institutions: {', '.join(inst_ids)}")
    if aff_vars:
        merged_info.append(f"Variants: {', '.join(aff_vars)}")

    meta_line = (
        f"Period: {year_from}–{year_to} &bull; "
        f"Total Works: {total_works:,} &bull; "
        f"Baseline Country: {baseline_country} &bull; "
        f"Query: {' | '.join(merged_info) if merged_info else 'N/A'}"
    )
    story.append(Paragraph(meta_line, meta_style))

    # Coverage note
    coverage_note = report.get("coverage_note")
    if coverage_note:
        cov_table = Table(
            [[Paragraph(f"<b>Coverage Note:</b> {html.escape(coverage_note)}", cell_style)]],
            colWidths=[524],
        )
        cov_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ])
        )
        story.append(cov_table)
        story.append(Spacer(1, 6))

    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#cbd5e1"), spaceAfter=10))

    # Warning alert box if under 50 works
    warning = report.get("warning")

    if warning:
        warn_table = Table(
            [[Paragraph(f"<b>Notice:</b> {html.escape(warning)}", warn_style)]],
            colWidths=[524],
        )
        warn_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fef2f2")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#f87171")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ])
        )
        story.append(warn_table)
        story.append(Spacer(1, 8))

    # 1. Output Over Time
    story.append(Paragraph("1. Research Output by Year", h1_style))
    yearly = report.get("works_per_year", [])
    if yearly:
        headers = [Paragraph(f"<b>{y.get('year')}</b>", bold_cell) for y in yearly]
        values = [Paragraph(str(y.get("count", 0)), cell_style) for y in yearly]
        col_w = max(40, int(524 / max(1, len(yearly))))
        year_tbl = Table([headers, values], colWidths=[col_w] * len(yearly))
        year_tbl.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ])
        )
        story.append(year_tbl)
        story.append(Spacer(1, 8))

    # 2. Department Proxy (Top Subfields)
    story.append(Paragraph("2. Top Subfields (Department Proxy)", h1_style))
    top_sub = report.get("top_subfields", [])[:8]
    if top_sub:
        sub_rows = [[
            Paragraph("<b>Subfield</b>", bold_cell),
            Paragraph("<b>Works</b>", bold_cell),
            Paragraph("<b>Share of Total</b>", bold_cell),
        ]]
        for s in top_sub:
            sub_rows.append([
                Paragraph(html.escape(s.get("display_name", "")), cell_style),
                Paragraph(str(s.get("count", 0)), cell_style),
                Paragraph(f"{s.get('share', 0.0) * 100:.1f}%", cell_style),
            ])
        sub_tbl = Table(sub_rows, colWidths=[334, 90, 100])
        sub_tbl.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ])
        )
        story.append(sub_tbl)
        story.append(Spacer(1, 8))

    # 3. Growth: Last 3 Years vs Previous 3 Years
    story.append(Paragraph("3. Research Growth (Last 3 Years vs Previous 3 Years)", h1_style))
    growth = report.get("growth", [])[:6]
    if growth:
        g_rows = [[
            Paragraph("<b>Subfield</b>", bold_cell),
            Paragraph("<b>Recent (Last 3y)</b>", bold_cell),
            Paragraph("<b>Previous (3y)</b>", bold_cell),
            Paragraph("<b>Net Growth</b>", bold_cell),
            Paragraph("<b>Growth %</b>", bold_cell),
        ]]
        for g in growth:
            pct_str = f"{g.get('growth_pct'):+.1f}%" if g.get("growth_pct") is not None else "N/A"
            diff_str = f"{g.get('growth_abs'):+d}"
            g_rows.append([
                Paragraph(html.escape(g.get("display_name", "")), cell_style),
                Paragraph(str(g.get("recent_count", 0)), cell_style),
                Paragraph(str(g.get("prev_count", 0)), cell_style),
                Paragraph(diff_str, cell_style),
                Paragraph(pct_str, cell_style),
            ])
        g_tbl = Table(g_rows, colWidths=[244, 70, 70, 70, 70])
        g_tbl.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ])
        )
        story.append(g_tbl)
        story.append(Spacer(1, 8))

    # 4. Strategic Blind Spots
    story.append(Paragraph("4. Blind-Spot Analysis (vs National Baseline Top 30)", h1_style))
    blind_spots = [b for b in report.get("blind_spots", []) if b.get("is_blind_spot")][:8]
    if blind_spots:
        b_rows = [[
            Paragraph("<b>Subfield</b>", bold_cell),
            Paragraph("<b>Nat'l Share</b>", bold_cell),
            Paragraph("<b>Expected</b>", bold_cell),
            Paragraph("<b>Actual</b>", bold_cell),
            Paragraph("<b>Status</b>", bold_cell),
        ]]
        for b in blind_spots:
            b_rows.append([
                Paragraph(html.escape(b.get("display_name", "")), cell_style),
                Paragraph(f"{b.get('country_share', 0.0)*100:.1f}%", cell_style),
                Paragraph(str(b.get("expected_count", 0)), cell_style),
                Paragraph(str(b.get("actual_count", 0)), cell_style),
                Paragraph(html.escape(b.get("reason", "")), cell_style),
            ])
        b_tbl = Table(b_rows, colWidths=[204, 70, 70, 60, 120])
        b_tbl.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ])
        )
        story.append(b_tbl)
        story.append(Spacer(1, 8))

    # 5. Most Cited Works
    story.append(Paragraph("5. Top Cited Works", h1_style))
    top_works = report.get("most_cited_works", [])[:5]
    if top_works:
        w_rows = [[
            Paragraph("<b>Title</b>", bold_cell),
            Paragraph("<b>Year</b>", bold_cell),
            Paragraph("<b>Citations</b>", bold_cell),
        ]]
        for w in top_works:
            w_rows.append([
                Paragraph(html.escape(w.get("title", "")), cell_style),
                Paragraph(str(w.get("year", "")), cell_style),
                Paragraph(f"{w.get('cited_by_count', 0):,}", cell_style),
            ])
        w_tbl = Table(w_rows, colWidths=[404, 50, 70])
        w_tbl.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ])
        )
        story.append(w_tbl)

    # 6. Department Strategic Research Roadmaps (Future Horizons)
    roadmaps = report.get("department_roadmaps", [])[:3]
    if roadmaps:
        story.append(Spacer(1, 8))
        story.append(Paragraph("6. Department Strategic Research Roadmaps (Actionable Next Frontiers)", h1_style))
        for rm in roadmaps:
            dept_name = html.escape(rm.get("department_name", "Department"))
            frontiers = rm.get("emerging_frontiers", [])
            lead_faculty = ", ".join(rm.get("lead_faculty", [])[:3])
            grants = ", ".join(rm.get("funding_opportunities", [])[:2])
            
            rm_text = f"<b>{dept_name}</b>"
            if lead_faculty:
                rm_text += f" | Faculty: {html.escape(lead_faculty)}"
            if grants:
                rm_text += f" | Target Grants: {html.escape(grants)}"
            story.append(Paragraph(rm_text, bold_cell))

            if frontiers:
                f = frontiers[0]
                f_title = html.escape(f.get("title", ""))
                f_prob = html.escape(f.get("problem_statement", ""))
                f_tools = html.escape(f.get("tools_and_methods", ""))
                f_block = f"• <b>Frontier:</b> {f_title}<br/>• <b>Problem & Hypothesis:</b> {f_prob}<br/>• <b>Tools & Protocol:</b> {f_tools}"
                story.append(Paragraph(f_block, cell_style))
            story.append(Spacer(1, 4))

    # Footer note
    story.append(Spacer(1, 10))
    dept_note = report.get(
        "department_proxy_note",
        "OpenAlex does not index university department structures. ATLAS groups research by OpenAlex Field and Subfield as a standard academic department proxy."
    )
    story.append(Paragraph(f"<i>Department-Proxy Note: {html.escape(dept_note)}</i>", meta_style))

    doc.build(story)
    return buffer.getvalue()
