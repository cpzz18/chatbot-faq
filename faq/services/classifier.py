from collections import Counter, defaultdict
import math
import random
from typing import Any

from faq.services.cache import (
    PureTfidfIndex,
    get_active_faqs_cached,
    get_cache_version,
    normalize_rag_text,
)

_CLASSIFIER_MEMORY_CACHE: dict[str, Any] = {
    "version": None,
    "model": None,
    "eval_report": None,
}


class PureMultinomialNB:
    """Klasifikator Multinomial Naive Bayes (Python murni + Laplace smoothing alpha=1.0)."""

    def __init__(self, alpha: float = 1.0) -> None:
        self.alpha = alpha
        self.classes: list[str] = []
        self.class_log_priors: dict[str, float] = {}
        self.token_log_probs: dict[str, dict[str, float]] = {}
        self.unk_log_probs: dict[str, float] = {}
        self.vocab: set[str] = set()

    def fit(self, texts: list[str], labels: list[str]) -> None:
        total_docs = len(texts)
        label_counts: Counter[str] = Counter(labels)
        self.classes = sorted(label_counts.keys())

        class_token_counts: dict[str, Counter[str]] = {c: Counter() for c in self.classes}
        class_total_tokens: Counter[str] = Counter()
        self.vocab = set()

        for text, label in zip(texts, labels):
            tokens = PureTfidfIndex._tokenize(normalize_rag_text(text))
            class_token_counts[label].update(tokens)
            class_total_tokens[label] += len(tokens)
            self.vocab.update(tokens)

        vocab_size = max(1, len(self.vocab))
        for cls in self.classes:
            self.class_log_priors[cls] = math.log(label_counts[cls] / max(1, total_docs))
            denom = class_total_tokens[cls] + self.alpha * vocab_size
            self.unk_log_probs[cls] = math.log(self.alpha / denom)
            self.token_log_probs[cls] = {
                term: math.log((class_token_counts[cls][term] + self.alpha) / denom)
                for term in self.vocab
            }

    def predict_proba(self, text: str) -> dict[str, float]:
        if not self.classes:
            return {}
        tokens = PureTfidfIndex._tokenize(normalize_rag_text(text))
        log_scores: dict[str, float] = {}
        for cls in self.classes:
            score = self.class_log_priors[cls]
            probs = self.token_log_probs[cls]
            unk = self.unk_log_probs[cls]
            for token in tokens:
                score += probs.get(token, unk)
            log_scores[cls] = score

        max_log = max(log_scores.values())
        exp_scores = {cls: math.exp(val - max_log) for cls, val in log_scores.items()}
        total = sum(exp_scores.values()) or 1.0
        return {cls: val / total for cls, val in exp_scores.items()}

    def predict(self, text: str) -> tuple[str | None, float]:
        probs = self.predict_proba(text)
        if not probs:
            return None, 0.0
        best_cls = max(probs, key=lambda c: probs[c])
        return best_cls, round(probs[best_cls] * 100.0, 1)


def _faq_feature_text(item: dict) -> str:
    return (
        f"{item.get('question', '')} {item.get('question', '')} "
        f"{item.get('question_en', '')} {item.get('question_en', '')} "
        f"{item.get('keywords', '')}"
    )


def _stratified_split(
    items: list[dict], test_ratio: float = 0.2, seed: int = 42
) -> tuple[list[dict], list[dict]]:
    rng = random.Random(seed)
    by_class: dict[str, list[dict]] = defaultdict(list)
    for item in items:
        by_class[item["category"]].append(item)

    train_items: list[dict] = []
    test_items: list[dict] = []
    for cls in sorted(by_class.keys()):
        bucket = list(by_class[cls])
        rng.shuffle(bucket)
        n_test = max(1, round(len(bucket) * test_ratio))
        test_items.extend(bucket[:n_test])
        train_items.extend(bucket[n_test:])
    return train_items, test_items


def _ensure_classifier_bundle() -> tuple[PureMultinomialNB, dict] | None:
    version = get_cache_version()
    faqs = get_active_faqs_cached()
    if not faqs:
        return None

    if (
        _CLASSIFIER_MEMORY_CACHE["version"] == version
        and _CLASSIFIER_MEMORY_CACHE["model"] is not None
        and _CLASSIFIER_MEMORY_CACHE["eval_report"] is not None
    ):
        return _CLASSIFIER_MEMORY_CACHE["model"], _CLASSIFIER_MEMORY_CACHE["eval_report"]

    train_items, test_items = _stratified_split(faqs, test_ratio=0.2, seed=42)
    eval_model = PureMultinomialNB(alpha=1.0)
    eval_model.fit(
        [_faq_feature_text(item) for item in train_items],
        [item["category"] for item in train_items],
    )

    tp: Counter[str] = Counter()
    fp: Counter[str] = Counter()
    fn: Counter[str] = Counter()
    correct = 0

    for item in test_items:
        true_lbl = item["category"]
        pred_lbl, _ = eval_model.predict(_faq_feature_text(item))
        if pred_lbl == true_lbl:
            correct += 1
            tp[true_lbl] += 1
        else:
            if pred_lbl:
                fp[pred_lbl] += 1
            fn[true_lbl] += 1

    classes = sorted({item["category"] for item in faqs})
    per_class: list[dict] = []
    for cls in classes:
        c_tp = tp[cls]
        c_fp = fp[cls]
        c_fn = fn[cls]
        prec = c_tp / (c_tp + c_fp) if (c_tp + c_fp) > 0 else 0.0
        rec = c_tp / (c_tp + c_fn) if (c_tp + c_fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        per_class.append(
            {
                "category": cls,
                "precision_pct": round(prec * 100.0, 1),
                "recall_pct": round(rec * 100.0, 1),
                "f1_pct": round(f1 * 100.0, 1),
                "support": c_tp + c_fn,
            }
        )

    accuracy_pct = round((correct / len(test_items)) * 100.0, 1) if test_items else 0.0
    macro_f1_pct = (
        round(sum(row["f1_pct"] for row in per_class) / len(per_class), 1)
        if per_class
        else 0.0
    )

    eval_report = {
        "algorithm": "Multinomial Naive Bayes (Pure-Python, alpha=1.0)",
        "split_ratio": "80:20 Stratified (seed=42)",
        "train_count": len(train_items),
        "test_count": len(test_items),
        "accuracy_pct": accuracy_pct,
        "macro_f1_pct": macro_f1_pct,
        "per_class": per_class,
    }

    # Latih model akhir pada 100% korpus untuk inferensi chat real-time
    full_model = PureMultinomialNB(alpha=1.0)
    full_model.fit(
        [_faq_feature_text(item) for item in faqs],
        [item["category"] for item in faqs],
    )

    _CLASSIFIER_MEMORY_CACHE.update(
        {"version": version, "model": full_model, "eval_report": eval_report}
    )
    return full_model, eval_report


def get_classifier_evaluation() -> dict:
    bundle = _ensure_classifier_bundle()
    return bundle[1] if bundle else {}


def predict_query_category(query: str) -> tuple[str | None, float]:
    bundle = _ensure_classifier_bundle()
    if not bundle:
        return None, 0.0
    return bundle[0].predict(query)
