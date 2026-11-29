import json
from collections import Counter
from pathlib import Path

from faq.services.cache import get_active_faqs_cached
from faq.services.classifier import get_classifier_evaluation
from faq.services.rag import retrieve_faqs

DATASET_METADATA = {
    "name": "Mental Health FAQ for Chatbot",
    "author": "Narendra Prasath",
    "source_url": "https://www.kaggle.com/datasets/narendrapasath/mental-health-faq-for-chatbot",
    "file_name": "Mental_Health_FAQ.csv",
    "license": "Open / Compiled from public mental health resources (MHA, The Kim Foundation, HeretoHelp)",
    "preprocessing": [
        "Perbaikan encoding mojibake UTF-8 pada 70/98 baris (â€™ -> ', smart quotes & dashes -> ASCII)",
        "Lokalisasi 98 judul pertanyaan ke Bahasa Indonesia (questions_id.json) & pemetaan 4 kategori topik",
        "Ekstraksi kata kunci & ekspansi sinonim lintas bahasa (Indonesia <-> Inggris)",
        "Hybrid Indexing: Pure-Python TF-IDF (unigram+bigram) + Okapi BM25 (k1=1.5, b=0.75) + Naive Bayes Classifier",
    ],
}


def load_eval_cases() -> list[dict]:
    path = Path(__file__).resolve().parents[1] / "data" / "eval_cases.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _evaluate_method(cases: list[dict], method: str, top_k: int, min_score: float) -> dict:
    in_domain_total = 0
    top1_hits = 0
    topk_hits = 0
    ood_total = 0
    ood_rejected = 0
    relevant_scores: list[float] = []
    rows: list[dict] = []

    for case in cases:
        query = case["query"]
        expected_q = case.get("expected_question")
        expect_no_context = bool(case.get("expect_no_context"))

        hits = retrieve_faqs(query, top_k=top_k, min_score=min_score, method=method)
        top1_q = (hits[0].get("question_en") or hits[0]["question"]) if hits else None
        top1_score = hits[0]["score"] if hits else 0.0
        top1_tfidf = hits[0].get("tfidf_score", top1_score) if hits else 0.0
        top1_bm25 = hits[0].get("bm25_score", 0.0) if hits else 0.0
        matched_questions = [(h.get("question_en") or h["question"]) for h in hits]

        if expect_no_context:
            ood_total += 1
            passed = len(hits) == 0
            if passed:
                ood_rejected += 1
            status = "PASS (Ditolak)" if passed else "FAIL (Lolos)"
            match_rank = "no_context" if len(hits) == 0 else f"FALSE POSITIF ({top1_score:.2f})"
        else:
            in_domain_total += 1
            is_top1 = top1_q == expected_q
            is_topk = expected_q in matched_questions
            if is_top1:
                top1_hits += 1
            if is_topk:
                topk_hits += 1
            if hits:
                relevant_scores.append(top1_score)
            passed = is_topk
            if is_top1:
                match_rank = "Top-1"
            elif is_topk:
                rank_num = matched_questions.index(expected_q) + 1
                match_rank = f"Top-{rank_num}"
            else:
                match_rank = "Miss"
            status = "PASS" if passed else "FAIL"

        rows.append(
            {
                "id": case["id"],
                "type": case["type"],
                "query": query if query else "(string kosong)",
                "expected": expected_q or "Penolakan no_context",
                "predicted": top1_q or "no_context (tidak ada konteks)",
                "score": round(top1_score, 4),
                "tfidf_score": round(top1_tfidf, 4),
                "bm25_score": round(top1_bm25, 4),
                "match_rank": match_rank,
                "passed": passed,
                "status": status,
            }
        )

    total_cases = len(cases)
    total_passed = sum(1 for r in rows if r["passed"])
    return {
        "metrics": {
            "method": method,
            "total_cases": total_cases,
            "in_domain_cases": in_domain_total,
            "ood_cases": ood_total,
            "top1_accuracy_pct": round((top1_hits / in_domain_total) * 100, 1) if in_domain_total else 0.0,
            "recall_at_3_pct": round((topk_hits / in_domain_total) * 100, 1) if in_domain_total else 0.0,
            "ood_rejection_pct": round((ood_rejected / ood_total) * 100, 1) if ood_total else 0.0,
            "overall_pass_pct": round((total_passed / total_cases) * 100, 1) if total_cases else 0.0,
            "avg_relevant_cosine_score": round(sum(relevant_scores) / len(relevant_scores), 4) if relevant_scores else 0.0,
            "min_score_threshold": min_score,
        },
        "cases": rows,
    }


def run_rag_evaluation(top_k: int = 3, min_score: float = 0.15) -> dict:
    """Jalankan perbandingan TF-IDF vs BM25 vs Hybrid serta evaluasi ML Classifier 80:20."""
    cases = load_eval_cases()
    active_faqs = get_active_faqs_cached()
    category_counts = dict(Counter(item["category"] for item in active_faqs))

    tfidf_res = _evaluate_method(cases, method="tfidf", top_k=top_k, min_score=min_score)
    bm25_res = _evaluate_method(cases, method="bm25", top_k=top_k, min_score=min_score)
    hybrid_res = _evaluate_method(cases, method="hybrid", top_k=top_k, min_score=min_score)

    method_comparison = [
        {
            "key": "tfidf",
            "label": "TF-IDF Cosine (Dasar)",
            "top1_accuracy_pct": tfidf_res["metrics"]["top1_accuracy_pct"],
            "recall_at_3_pct": tfidf_res["metrics"]["recall_at_3_pct"],
            "ood_rejection_pct": tfidf_res["metrics"]["ood_rejection_pct"],
            "avg_score": tfidf_res["metrics"]["avg_relevant_cosine_score"],
        },
        {
            "key": "bm25",
            "label": "Okapi BM25 (k1=1.5, b=0.75)",
            "top1_accuracy_pct": bm25_res["metrics"]["top1_accuracy_pct"],
            "recall_at_3_pct": bm25_res["metrics"]["recall_at_3_pct"],
            "ood_rejection_pct": bm25_res["metrics"]["ood_rejection_pct"],
            "avg_score": bm25_res["metrics"]["avg_relevant_cosine_score"],
        },
        {
            "key": "hybrid",
            "label": "Hybrid Fusion (0.55 TF-IDF + 0.45 BM25)",
            "top1_accuracy_pct": hybrid_res["metrics"]["top1_accuracy_pct"],
            "recall_at_3_pct": hybrid_res["metrics"]["recall_at_3_pct"],
            "ood_rejection_pct": hybrid_res["metrics"]["ood_rejection_pct"],
            "avg_score": hybrid_res["metrics"]["avg_relevant_cosine_score"],
        },
    ]

    return {
        "dataset": {
            **DATASET_METADATA,
            "total_faqs": len(active_faqs),
            "category_distribution": category_counts,
        },
        "metrics": hybrid_res["metrics"],
        "method_comparison": method_comparison,
        "ml_classifier": get_classifier_evaluation(),
        "cases": hybrid_res["cases"],
    }
