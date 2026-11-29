import json

from django.core.management.base import BaseCommand

from faq.services.evaluation import run_rag_evaluation


class Command(BaseCommand):
    help = "Jalankan evaluasi perbandingan TF-IDF vs BM25 vs Hybrid RAG dan ML Classifier 80:20."

    def add_arguments(self, parser):
        parser.add_argument(
            "--json",
            action="store_true",
            help="Keluarkan output evaluasi dalam format JSON.",
        )

    def handle(self, *args, **options):
        report = run_rag_evaluation()
        if options.get("json"):
            self.stdout.write(json.dumps(report, indent=2, ensure_ascii=False))
            return

        m = report["metrics"]
        ds = report["dataset"]
        ml = report["ml_classifier"]
        self.stdout.write(
            self.style.SUCCESS(
                f"=== Evaluasi Sistem Cerdas: {ds['name']} ({ds['total_faqs']} FAQ aktif) ==="
            )
        )
        self.stdout.write(f"Distribusi Kategori : {ds['category_distribution']}\n")

        self.stdout.write("--- 1. Perbandingan Metode Retrieval (18 Kasus Uji) ---")
        for comp in report["method_comparison"]:
            self.stdout.write(
                f"  {comp['label']:<42} | Top-1: {comp['top1_accuracy_pct']:5.1f}% "
                f"| Recall@3: {comp['recall_at_3_pct']:5.1f}% | OOD Tolak: {comp['ood_rejection_pct']:5.1f}%"
            )

        self.stdout.write(
            f"\n--- 2. ML Category Classifier ({ml.get('algorithm', '')} | {ml.get('split_ratio', '')}) ---"
        )
        self.stdout.write(
            f"  Train/Test: {ml.get('train_count')}/{ml.get('test_count')} | "
            f"Accuracy: {ml.get('accuracy_pct')}% | Macro-F1: {ml.get('macro_f1_pct')}%"
        )
        for cls_row in ml.get("per_class", []):
            self.stdout.write(
                f"    - {cls_row['category']:<28}: Prec={cls_row['precision_pct']:5.1f}% "
                f"Rec={cls_row['recall_pct']:5.1f}% F1={cls_row['f1_pct']:5.1f}% (n={cls_row['support']})"
            )

        self.stdout.write(
            f"\n--- 3. Tabel Kasus Uji Hybrid RAG (Top-1: {m['top1_accuracy_pct']}%, Recall@3: {m['recall_at_3_pct']}%) ---"
        )
        self.stdout.write(
            f"{'ID':<6} {'Tipe':<21} {'Hybrid':<7} {'TFIDF':<7} {'BM25':<7} {'Rank':<14} {'Status':<15} Query"
        )
        self.stdout.write("-" * 122)
        for row in report["cases"]:
            self.stdout.write(
                f"{row['id']:<6} {row['type']:<21} {row['score']:<7.4f} "
                f"{row['tfidf_score']:<7.4f} {row['bm25_score']:<7.4f} "
                f"{row['match_rank']:<14} {row['status']:<15} {row['query'][:40]}"
            )
