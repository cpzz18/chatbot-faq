from faq.services.cache import (
    PureTfidfIndex,
    get_retrieval_bundle,
    normalize_rag_text,
)


def retrieve_faqs(
    query: str,
    top_k: int = 3,
    min_score: float = 0.15,
    method: str = "hybrid",
) -> list[dict]:
    """Cari top-k entri FAQ relevan memakai Hybrid Fusion (TF-IDF + Okapi BM25), TF-IDF, atau BM25."""
    cleaned_query = normalize_rag_text(query)
    if not cleaned_query:
        return []

    bundle = get_retrieval_bundle()
    if bundle is None:
        return []

    faqs, vectorizer, doc_matrix, bm25 = bundle

    query_vector = vectorizer.transform_one(cleaned_query)
    if not query_vector:
        return []

    tfidf_scores = PureTfidfIndex.cosine_scores(query_vector, doc_matrix)
    bm25_scores = bm25.score_all(cleaned_query)

    # Gate leksikal TF-IDF menjaga kueri out-of-domain agar tidak lolos oleh 1 token kebetulan
    max_tfidf = max(tfidf_scores) if tfidf_scores else 0.0
    if max_tfidf < min_score:
        return []

    if method == "tfidf":
        combined_scores = tfidf_scores
    elif method == "bm25":
        combined_scores = bm25_scores
    else:
        combined_scores = [
            (0.55 * float(tf)) + (0.45 * float(bm))
            for tf, bm in zip(tfidf_scores, bm25_scores)
        ]

    ranked_indices = sorted(
        range(len(combined_scores)), key=lambda i: combined_scores[i], reverse=True
    )[:top_k]

    results = []
    for idx in ranked_indices:
        tfidf_val = float(tfidf_scores[idx])
        bm25_val = float(bm25_scores[idx])
        final_score = float(combined_scores[idx])
        if tfidf_val < min_score and final_score < min_score:
            continue
        faq = faqs[idx]
        results.append(
            {
                "id": faq["id"],
                "category": faq["category"],
                "question": faq["question"],
                "question_en": faq.get("question_en", ""),
                "answer": faq["answer"],
                "source": faq["source"],
                "score": round(final_score, 4),
                "tfidf_score": round(tfidf_val, 4),
                "bm25_score": round(bm25_val, 4),
                "retrieval_method": method,
            }
        )

    return results
