"""Cluster labeling using c-TF-IDF keywords and LLM (or keyword fallback)."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np

from app.config import get_settings
from app.services import llm

logger = logging.getLogger(__name__)


def compute_ctfidf_keywords(
    cluster_texts: list[str],
    top_k: int = 10,
) -> list[list[str]]:
    """Compute top_k c-TF-IDF keywords for each cluster text.

    cluster_texts: list where each item is the concatenated text of all papers in that cluster.
    """
    n_clusters = len(cluster_texts)
    if n_clusters == 0:
        return []

    from sklearn.feature_extraction.text import CountVectorizer

    try:
        vectorizer = CountVectorizer(stop_words="english", max_features=10000)
        X = vectorizer.fit_transform(cluster_texts).toarray().astype(np.float64)
        words = vectorizer.get_feature_names_out()
    except ValueError:
        # e.g., empty vocabulary
        return [[] for _ in range(n_clusters)]

    # c-TF-IDF formula:
    # tf = count / sum_of_words_in_cluster
    # idf = log(1 + average_words_per_cluster / sum_of_word_across_clusters)
    cluster_word_sums = X.sum(axis=1, keepdims=True)
    cluster_word_sums[cluster_word_sums == 0] = 1.0
    tf = X / cluster_word_sums

    total_words = X.sum()
    avg_words = total_words / max(n_clusters, 1)
    word_freq_across_clusters = X.sum(axis=0, keepdims=True)
    idf = np.log(1.0 + (avg_words / np.maximum(word_freq_across_clusters, 1.0)))

    ctfidf = tf * idf

    result: list[list[str]] = []
    for i in range(n_clusters):
        scores = ctfidf[i]
        top_indices = np.argsort(scores)[::-1][:top_k]
        top_words = [words[idx] for idx in top_indices if scores[idx] > 0]
        result.append(top_words)

    return result


def label_cluster(
    cluster_idx: int,
    keywords: list[str],
    top_papers: list[dict[str, Any]],
    cluster_size: int,
) -> tuple[str, str]:
    """Generate a label (max 5 words) and summary (max 30 words).

    Uses LLM if configured; otherwise falls back to keywords joined by ' / '.
    """
    settings = get_settings()

    # Fallback default
    fallback_label = " / ".join(keywords[:3]) if keywords else f"Cluster {cluster_idx + 1}"
    fallback_summary = (
        f"Cluster of {cluster_size} papers focused on {', '.join(keywords[:5])}."
        if keywords
        else f"Cluster of {cluster_size} research papers."
    )

    if settings.llm_provider == "none" or not settings.llm_provider:
        return fallback_label, fallback_summary

    # Prepare LLM context
    system = (
        "You are an expert research navigator. Analyze the top papers and keywords for a cluster "
        "of scholarly papers and output a concise label and summary strictly matching JSON schema."
    )

    papers_preview = []
    for p in top_papers[:12]:
        title = (p.get("title") or "").strip()
        abstract = (p.get("abstract") or "").strip()[:200]
        papers_preview.append(f"- {title}: {abstract}")

    user = (
        f"Cluster Keywords: {', '.join(keywords)}\n\n"
        f"Top Representative Papers:\n" + "\n".join(papers_preview) + "\n\n"
        "Provide JSON with:\n"
        "- label: concise cluster title, MAXIMUM 5 WORDS\n"
        "- summary: concise description of the cluster, MAXIMUM 30 WORDS"
    )

    schema_hint = '{"label": "string (max 5 words)", "summary": "string (max 30 words)"}'

    try:
        data = llm.complete_json(system, user, schema_hint)
        label = str(data.get("label") or fallback_label).strip()
        summary = str(data.get("summary") or fallback_summary).strip()

        # Enforce word limits per SPEC 6.6
        label_words = label.split()
        if len(label_words) > 5:
            label = " ".join(label_words[:5])

        summary_words = summary.split()
        if len(summary_words) > 30:
            summary = " ".join(summary_words[:30])

        return label, summary
    except Exception as exc:  # noqa: BLE001
        logger.warning("LLM labeling failed for cluster %s: %s; using fallback", cluster_idx, exc)
        return fallback_label, fallback_summary
