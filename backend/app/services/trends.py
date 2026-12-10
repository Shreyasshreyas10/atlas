"""Trend analysis for research topic clusters per SPEC 6.7."""

from __future__ import annotations

import datetime
import json
import logging
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Cluster, DatasetPaper, Paper

logger = logging.getLogger(__name__)


def get_current_year() -> int:
    """Return the current year."""
    return datetime.date.today().year


def get_complete_years(current_year: int | None = None, num_years: int = 10) -> list[int]:
    """Return the last `num_years` complete years, excluding the current partial year."""
    cur = current_year if current_year is not None else get_current_year()
    return [cur - num_years + i for i in range(num_years)]


def compute_series_trend(
    shares: list[float | None],
    rising_threshold: float = 0.10,
    fading_threshold: float = -0.10,
) -> tuple[float | None, str]:
    """Compute relative slope and trend label for a series of yearly shares.

    Rules per SPEC 6.7:
    - relative_slope = (linear regression slope of share over the last 5 complete years) / (mean share over those years)
    - 'rising' if relative_slope >= rising_threshold (default 0.10)
    - 'fading' if relative_slope <= fading_threshold (default -0.10)
    - 'steady' otherwise
    - 'insufficient' if fewer than 3 years have data (or mean share is 0)
    """
    valid_points: list[tuple[int, float]] = []
    for idx, val in enumerate(shares):
        if val is not None:
            valid_points.append((idx, float(val)))

    if len(valid_points) < 3:
        return None, "insufficient"

    y_vals = [p[1] for p in valid_points]
    mean_y = sum(y_vals) / len(y_vals)
    if mean_y <= 0:
        return None, "insufficient"

    x_vals = [float(p[0]) for p in valid_points]
    mean_x = sum(x_vals) / len(x_vals)

    cov_xy = sum((x - mean_x) * (y - mean_y) for x, y in zip(x_vals, y_vals))
    var_x = sum((x - mean_x) ** 2 for x in x_vals)

    if var_x == 0:
        slope = 0.0
    else:
        slope = cov_xy / var_x

    relative_slope = slope / mean_y
    rel_slope = round(float(relative_slope), 4)

    if rel_slope >= rising_threshold:
        label = "rising"
    elif rel_slope <= fading_threshold:
        label = "fading"
    else:
        label = "steady"

    return rel_slope, label


def compute_dataset_trends(
    papers: list[dict[str, Any]],
    cluster_ids: list[int],
    current_year: int | None = None,
    rising_threshold: float | None = None,
    fading_threshold: float | None = None,
) -> dict[str, Any]:
    """Calculate yearly counts, shares, and trend classifications for clusters.

    papers: list of dicts with {"year": int | None, "cluster_id": int | None}
    cluster_ids: list of cluster database IDs to evaluate
    """
    settings = get_settings()
    cur_year = current_year if current_year is not None else get_current_year()
    r_thresh = rising_threshold if rising_threshold is not None else settings.trend_rising_threshold
    f_thresh = fading_threshold if fading_threshold is not None else settings.trend_fading_threshold

    years = get_complete_years(cur_year, 10)
    eval_years = years[-5:]

    # Filter out current partial year and future years
    filtered_papers = [
        p for p in papers if p.get("year") is not None and p["year"] < cur_year
    ]

    # Compute yearly totals across all dataset papers
    yearly_totals: dict[str, int] = {str(y): 0 for y in years}
    for p in filtered_papers:
        yr_str = str(p["year"])
        if yr_str in yearly_totals:
            yearly_totals[yr_str] += 1

    # Compute yearly counts per cluster
    cluster_trends: dict[int, dict[str, Any]] = {}
    for cid in cluster_ids:
        c_papers = [p for p in filtered_papers if p.get("cluster_id") == cid]
        c_counts: dict[str, int] = {str(y): 0 for y in years}
        for p in c_papers:
            yr_str = str(p["year"])
            if yr_str in c_counts:
                c_counts[yr_str] += 1

        c_shares: dict[str, float] = {}
        for y in years:
            yr_str = str(y)
            tot = yearly_totals[yr_str]
            c_shares[yr_str] = round(c_counts[yr_str] / tot, 4) if tot > 0 else 0.0

        # Evaluate last 5 complete years
        eval_shares: list[float | None] = []
        for y in eval_years:
            yr_str = str(y)
            if yearly_totals[yr_str] > 0:
                eval_shares.append(c_shares[yr_str])
            else:
                eval_shares.append(None)

        rel_slope, trend_label = compute_series_trend(
            eval_shares, rising_threshold=r_thresh, fading_threshold=f_thresh
        )

        cluster_trends[cid] = {
            "yearly_counts": c_counts,
            "yearly_shares": c_shares,
            "relative_slope": rel_slope,
            "trend_label": trend_label,
        }

    return {
        "current_year_excluded": cur_year,
        "years": years,
        "yearly_totals": yearly_totals,
        "cluster_trends": cluster_trends,
    }


def compute_and_save_trends(
    db: Session,
    dataset_id: int,
    current_year: int | None = None,
) -> dict[str, Any]:
    """Compute and save trends in the database for all clusters of a dataset."""
    clusters = (
        db.query(Cluster)
        .filter(Cluster.dataset_id == dataset_id)
        .order_by(Cluster.idx.asc())
        .all()
    )
    if not clusters:
        return {
            "current_year_excluded": current_year or get_current_year(),
            "years": get_complete_years(current_year, 10),
            "yearly_totals": {},
            "clusters": [],
        }

    cluster_ids = [c.id for c in clusters]

    paper_rows = (
        db.query(Paper.year, DatasetPaper.cluster_id)
        .join(DatasetPaper, DatasetPaper.paper_id == Paper.id)
        .filter(DatasetPaper.dataset_id == dataset_id)
        .all()
    )
    papers = [{"year": row[0], "cluster_id": row[1]} for row in paper_rows]

    trends_data = compute_dataset_trends(
        papers, cluster_ids=cluster_ids, current_year=current_year
    )
    cluster_trends = trends_data["cluster_trends"]

    for c in clusters:
        info = cluster_trends.get(c.id)
        if info:
            c.yearly_counts_json = json.dumps(info["yearly_counts"])
            c.trend_label = info["trend_label"]
            c.relative_slope = info["relative_slope"]

    db.commit()

    return trends_data
