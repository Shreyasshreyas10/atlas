"""Tests for c-TF-IDF keyword extraction and cluster labeling."""

from app.config import get_settings
from app.services import labeling, llm


def test_compute_ctfidf_keywords() -> None:
    # 3 clusters with clearly separated vocabulary
    texts = [
        "federated learning privacy differential aggregation client server " * 10,
        "quantum computing qubit entanglement superposition circuit algorithms " * 10,
        "cancer genomics oncology sequencing tumor biology mutation " * 10,
    ]
    keywords = labeling.compute_ctfidf_keywords(texts, top_k=5)
    assert len(keywords) == 3

    # Cluster 0 should contain federated/privacy terms
    assert any(w in keywords[0] for w in ["federated", "learning", "privacy", "differential"])
    # Cluster 1 should contain quantum/qubit terms
    assert any(w in keywords[1] for w in ["quantum", "qubit", "entanglement", "superposition"])
    # Cluster 2 should contain cancer/genomics terms
    assert any(w in keywords[2] for w in ["cancer", "genomics", "oncology", "tumor"])


def test_label_cluster_fallback_when_llm_none(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_provider", "none")

    keywords = ["federated", "privacy", "aggregation", "security", "decentralized"]
    label, summary = labeling.label_cluster(
        cluster_idx=0,
        keywords=keywords,
        top_papers=[{"title": "Paper 1", "abstract": "Test abstract"}],
        cluster_size=42,
    )

    # SPEC 6.6: "Fallback without an LLM: keywords joined by ' / '."
    assert label == "federated / privacy / aggregation"
    assert "42 papers" in summary
    assert len(label.split()) <= 5


def test_label_cluster_with_llm_word_limits(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_provider", "openai")

    # Mock LLM returning long label and summary
    long_label = "Federated Learning Privacy Preserving Architecture Optimization For Scale"
    long_summary = (
        "This is a very comprehensive cluster overview detailing twenty different papers that "
        "explore diverse methods of privacy preserving decentralized machine learning across "
        "multiple institutional clients with differential privacy and secure aggregation guarantees."
    )
    monkeypatch.setattr(
        llm,
        "complete_json",
        lambda sys, usr, hint=None: {"label": long_label, "summary": long_summary},
    )

    label, summary = labeling.label_cluster(
        cluster_idx=1,
        keywords=["fl", "privacy"],
        top_papers=[],
        cluster_size=25,
    )

    # SPEC 6.6: label max 5 words, summary max 30 words
    assert len(label.split()) <= 5
    assert len(summary.split()) <= 30
