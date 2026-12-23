"""Tests for the RAG retrieval feature: chunking, TF-IDF ranking, the
evaluation metrics, and the /rag/query API endpoint (incl. ownership)."""

import json
from pathlib import Path

from app.rag.chunking import chunk_text
from app.rag.evaluate import compute_metrics, run_evaluation
from app.rag.index import TfidfIndex, tokenize

EVAL_SET = Path(__file__).resolve().parents[1] / "eval" / "eval_set.json"


# ---------- chunking ----------

def test_chunk_short_text_single_chunk():
    assert chunk_text("hello world") == ["hello world"]


def test_chunk_empty_text():
    assert chunk_text("   \n ") == []


def test_chunk_long_text_overlaps_and_covers():
    text = " ".join(f"word{i}" for i in range(200))
    chunks = chunk_text(text, max_chars=100, overlap=20)
    assert len(chunks) > 1
    assert all(len(c) <= 100 for c in chunks)
    assert chunks[0].startswith("word0")
    # overlap: end of one chunk reappears at the start region of the next
    assert chunks[0][-10:] in chunks[1] or chunks[1][:10] in chunks[0]


def test_chunk_rejects_bad_overlap():
    import pytest

    with pytest.raises(ValueError):
        chunk_text("some text", max_chars=50, overlap=50)


# ---------- tokenize / index ----------

def test_tokenize_drops_stopwords_and_punct():
    assert tokenize("The Quick, brown FOX!") == ["quick", "brown", "fox"]


def _small_index() -> TfidfIndex:
    idx = TfidfIndex()
    idx.add_document("ml", "machine learning models training data pipelines python")
    idx.add_document("web", "react typescript frontend dashboard components css")
    idx.add_document("db", "postgres sql queries indexes transactions database")
    idx.build()
    return idx


def test_search_ranks_relevant_doc_first():
    hits = _small_index().search("python machine learning training", k=3)
    assert hits[0].doc_id == "ml"
    assert hits[0].score > 0


def test_search_no_overlap_returns_empty():
    assert _small_index().search("underwater basket weaving") == []


def test_search_empty_index():
    idx = TfidfIndex()
    idx.build()
    assert idx.search("anything") == []


# ---------- evaluation metrics ----------

def test_compute_metrics_perfect_and_missing():
    ranked = [["a", "b"], ["c"], ["d", "e"]]
    expected = ["a", "c", "missing"]
    m = compute_metrics(ranked, expected)
    assert m["questions"] == 3
    assert m["hit_rate_at_1"] == round(2 / 3, 4)
    assert m["hit_rate_at_3"] == round(2 / 3, 4)
    assert m["mrr"] == round((1 + 1 + 0) / 3, 4)


def test_shipped_eval_set_scores_well():
    """The committed eval set must clear a real quality bar, not just run."""
    results = run_evaluation(json.loads(EVAL_SET.read_text(encoding="utf-8")))
    m = results["metrics"]
    assert m["questions"] == 20
    assert m["hit_rate_at_3"] >= 0.9
    assert m["mrr"] >= 0.8


# ---------- API ----------

def _create_app(client, headers, **kwargs):
    payload = {"company": "ExampleCo", "role": "SWE Intern", "status": "applied"}
    payload.update(kwargs)
    resp = client.post("/applications", json=payload, headers=headers)
    assert resp.status_code == 201
    return resp.json()


def test_rag_query_finds_matching_application(client, auth_headers):
    _create_app(
        client, auth_headers, company="VisionWorks", role="Computer Vision Intern",
        notes="Train object detection models with PyTorch on lidar data for robots",
    )
    _create_app(
        client, auth_headers, company="Webify", role="Frontend Intern",
        notes="React TypeScript dashboard components and design systems",
    )
    resp = client.post(
        "/rag/query",
        json={"query": "which application involves PyTorch object detection and lidar?"},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["found"] is True
    assert body["hits"][0]["company"] == "VisionWorks"
    assert body["hits"][0]["score"] > 0


def test_rag_query_no_match(client, auth_headers):
    _create_app(client, auth_headers, notes="backend java services")
    resp = client.post(
        "/rag/query",
        json={"query": "quantum cryptography research fellowship"},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["found"] is False
    assert resp.json()["hits"] == []


def test_rag_query_requires_auth(client):
    assert client.post("/rag/query", json={"query": "anything"}).status_code == 401


def test_rag_query_never_leaks_other_users_applications(client, auth_headers):
    _create_app(
        client, auth_headers, company="SecretCorp", role="ML Intern",
        notes="proprietary neural network training programme zephyr",
    )
    # second user
    client.post("/auth/register", json={"email": "other@example.com", "password": "password123"})
    token = client.post(
        "/auth/login", data={"username": "other@example.com", "password": "password123"}
    ).json()["access_token"]
    resp = client.post(
        "/rag/query",
        json={"query": "proprietary neural network training zephyr"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["found"] is False
