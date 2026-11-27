import { useEffect, useState } from "react";
import { fetchEvaluationReport } from "../api/chatApi";
import type { EvaluationReportResponse } from "../types/chat";

interface EvaluationModalProps {
  open: boolean;
  onClose: () => void;
}

type EvalTab = "rag" | "ml";

export function EvaluationModal({ open, onClose }: EvaluationModalProps) {
  const [rendered, setRendered] = useState<boolean>(open);
  const [visible, setVisible] = useState<boolean>(open);
  const [activeTab, setActiveTab] = useState<EvalTab>("rag");
  const [report, setReport] = useState<EvaluationReportResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setRendered(true);
      let raf2 = 0;
      const raf1 = requestAnimationFrame(() => {
        raf2 = requestAnimationFrame(() => setVisible(true));
      });
      return () => {
        cancelAnimationFrame(raf1);
        cancelAnimationFrame(raf2);
      };
    }
    setVisible(false);
    const timer = window.setTimeout(() => setRendered(false), 280);
    return () => window.clearTimeout(timer);
  }, [open]);

  useEffect(() => {
    if (!open) return;
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [open, onClose]);

  useEffect(() => {
    if (!open || report) return;
    let mounted = true;
    setIsLoading(true);
    setErrorMsg(null);
    fetchEvaluationReport()
      .then((data) => {
        if (mounted) setReport(data);
      })
      .catch((err) => {
        if (mounted) {
          setErrorMsg(
            err instanceof Error ? err.message : "Gagal memuat laporan evaluasi."
          );
        }
      })
      .finally(() => {
        if (mounted) setIsLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, [open, report]);

  if (!rendered) return null;

  const categories = Object.entries(report?.dataset.category_distribution ?? {});
  const maxCategoryCount = Math.max(1, ...categories.map(([, count]) => count));

  return (
    <div
      className={`fixed inset-0 z-50 flex items-center justify-center bg-[#0a0b0e]/75 p-3 backdrop-blur-[4px] transition-opacity duration-[260ms] ease-[cubic-bezier(0.16,1,0.3,1)] sm:p-5 ${
        visible ? "opacity-100" : "pointer-events-none opacity-0"
      }`}
      role="dialog"
      aria-modal="true"
      aria-labelledby="evaluation-modal-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className={`no-scrollbar flex max-h-[90dvh] w-full max-w-[820px] flex-col gap-4 overflow-y-auto rounded-[16px] border border-border-subtle bg-bg-sidebar p-4 shadow-[0_24px_48px_rgba(0,0,0,0.6)] transition-[transform,opacity] duration-[280ms] ease-[cubic-bezier(0.16,1,0.3,1)] sm:p-6 ${
          visible
            ? "translate-y-0 scale-100 opacity-100"
            : "translate-y-3 scale-[0.95] opacity-0"
        }`}
      >
        <div className="flex items-start justify-between gap-3 border-b border-border-subtle pb-3">
          <div>
            <h2
              id="evaluation-modal-title"
              className="mt-0 mb-1 text-[0.98rem] font-semibold text-text-primary sm:text-[1.08rem]"
            >
              Dataset Kaggle, Hybrid RAG &amp; Evaluasi ML
            </h2>
            <p className="m-0 text-[0.76rem] leading-[1.45] text-text-secondary sm:text-[0.82rem]">
              Perbandingan retrieval TF-IDF vs Okapi BM25 vs Hybrid Fusion (18 kasus uji) serta klasifikasi kategori Naive Bayes (80:20 stratified split).
            </p>
          </div>
          <button
            type="button"
            className="inline-flex h-8 w-8 shrink-0 cursor-pointer items-center justify-center rounded-[6px] border border-border-subtle bg-transparent text-sm text-text-secondary transition-colors duration-150 hover:bg-bg-surface hover:text-text-primary"
            onClick={onClose}
            aria-label="Tutup evaluasi"
          >
            ✕
          </button>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setActiveTab("rag")}
            className={`cursor-pointer rounded-[8px] border px-3 py-1.5 text-[0.78rem] font-medium transition-colors duration-150 ${
              activeTab === "rag"
                ? "border-border-focus bg-accent-bg text-white"
                : "border-border-subtle bg-bg-surface text-text-secondary hover:text-text-primary"
            }`}
          >
            Hybrid RAG (TF-IDF vs BM25) &amp; Uji Kasus
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("ml")}
            className={`cursor-pointer rounded-[8px] border px-3 py-1.5 text-[0.78rem] font-medium transition-colors duration-150 ${
              activeTab === "ml"
                ? "border-border-focus bg-accent-bg text-white"
                : "border-border-subtle bg-bg-surface text-text-secondary hover:text-text-primary"
            }`}
          >
            ML Category Classifier (80:20 Split)
          </button>
        </div>

        {isLoading ? (
          <div className="py-10 text-center text-[0.85rem] text-text-secondary">
            Menjalankan evaluasi sistem cerdas...
          </div>
        ) : errorMsg ? (
          <div className="rounded-[10px] border border-[#ef4444]/30 bg-[#ef4444]/10 p-4 text-[0.82rem] text-[#fca5a5]">
            {errorMsg}
          </div>
        ) : report ? (
          activeTab === "rag" ? (
            <>
              <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                <div className="rounded-[10px] border border-border-subtle bg-bg-surface p-3">
                  <div className="text-[0.7rem] text-text-muted">Top-1 Accuracy (Hybrid)</div>
                  <div className="mt-1 text-[1.15rem] font-semibold text-status-ok">
                    {report.metrics.top1_accuracy_pct}%
                  </div>
                </div>
                <div className="rounded-[10px] border border-border-subtle bg-bg-surface p-3">
                  <div className="text-[0.7rem] text-text-muted">Recall@3 (Konteks LLM)</div>
                  <div className="mt-1 text-[1.15rem] font-semibold text-status-ok">
                    {report.metrics.recall_at_3_pct}%
                  </div>
                </div>
                <div className="rounded-[10px] border border-border-subtle bg-bg-surface p-3">
                  <div className="text-[0.7rem] text-text-muted">Tolak Out-of-Domain</div>
                  <div className="mt-1 text-[1.15rem] font-semibold text-status-ok">
                    {report.metrics.ood_rejection_pct}%
                  </div>
                </div>
                <div className="rounded-[10px] border border-border-subtle bg-bg-surface p-3">
                  <div className="text-[0.7rem] text-text-muted">ML Accuracy (80:20)</div>
                  <div className="mt-1 text-[1.15rem] font-semibold text-[#60a5fa]">
                    {report.ml_classifier?.accuracy_pct ?? 0}%
                  </div>
                </div>
              </div>

              <div className="rounded-[10px] border border-border-subtle bg-bg-surface p-3.5">
                <h3 className="mt-0 mb-2 text-[0.8rem] font-semibold text-text-primary">
                  Perbandingan Metode Retrieval pada 18 Kasus Uji
                </h3>
                <div className="overflow-x-auto">
                  <table className="w-full border-collapse text-left text-[0.74rem]">
                    <thead>
                      <tr className="border-b border-border-subtle text-text-muted">
                        <th className="py-1.5 pr-3 font-medium">Metode</th>
                        <th className="py-1.5 pr-3 font-medium">Top-1 Accuracy</th>
                        <th className="py-1.5 pr-3 font-medium">Recall@3</th>
                        <th className="py-1.5 pr-3 font-medium">OOD Rejection</th>
                        <th className="py-1.5 font-medium">Rata-rata Skor</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(report.method_comparison ?? []).map((item) => (
                        <tr
                          key={item.key}
                          className={`border-b border-border-subtle/50 last:border-b-0 ${
                            item.key === "hybrid" ? "bg-[#2563eb]/10 font-medium" : ""
                          }`}
                        >
                          <td className="py-1.5 pr-3 text-text-primary">{item.label}</td>
                          <td className="py-1.5 pr-3 font-mono text-status-ok">
                            {item.top1_accuracy_pct}%
                          </td>
                          <td className="py-1.5 pr-3 font-mono text-text-primary">
                            {item.recall_at_3_pct}%
                          </td>
                          <td className="py-1.5 pr-3 font-mono text-text-primary">
                            {item.ood_rejection_pct}%
                          </td>
                          <td className="py-1.5 font-mono text-text-secondary">
                            {item.avg_score.toFixed(4)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="grid gap-3 md:grid-cols-2">
                <div className="rounded-[10px] border border-border-subtle bg-bg-surface p-3.5">
                  <h3 className="mt-0 mb-2 text-[0.8rem] font-semibold text-text-primary">
                    Sumber &amp; Preprocessing Dataset
                  </h3>
                  <dl className="m-0 flex flex-col gap-1 text-[0.75rem] text-text-secondary">
                    <div>
                      <span className="text-text-muted">Dataset:</span>{" "}
                      <strong className="text-text-primary">{report.dataset.name}</strong> (
                      {report.dataset.total_faqs} entri)
                    </div>
                    <div>
                      <span className="text-text-muted">Sumber:</span>{" "}
                      <a
                        href={report.dataset.source_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-[#60a5fa] underline-offset-2 hover:underline"
                      >
                        Kaggle ({report.dataset.author})
                      </a>
                    </div>
                    <div>
                      <span className="text-text-muted">Lisensi:</span> {report.dataset.license}
                    </div>
                  </dl>
                  <ul className="mt-2.5 mb-0 flex list-disc flex-col gap-1 pl-4 text-[0.73rem] leading-[1.4] text-text-secondary">
                    {report.dataset.preprocessing.map((step) => (
                      <li key={step}>{step}</li>
                    ))}
                  </ul>
                </div>

                <div className="rounded-[10px] border border-border-subtle bg-bg-surface p-3.5">
                  <h3 className="mt-0 mb-2.5 text-[0.8rem] font-semibold text-text-primary">
                    Distribusi Kategori ({report.dataset.total_faqs} FAQ)
                  </h3>
                  <div className="flex flex-col gap-2.5">
                    {categories.map(([cat, count]) => {
                      const widthPct = Math.round((count / maxCategoryCount) * 100);
                      return (
                        <div key={cat} className="flex flex-col gap-1">
                          <div className="flex items-center justify-between text-[0.74rem]">
                            <span className="text-text-secondary">{cat}</span>
                            <span className="font-mono text-text-primary">{count}</span>
                          </div>
                          <div className="h-2 w-full overflow-hidden rounded-full bg-bg-base">
                            <div
                              className="h-full rounded-full bg-[#3b82f6]"
                              style={{ width: `${widthPct}%` }}
                            />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>

              <div className="rounded-[10px] border border-border-subtle bg-bg-surface p-3.5">
                <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
                  <h3 className="m-0 text-[0.8rem] font-semibold text-text-primary">
                    Tabel Uji Kasus Evaluasi Hybrid ({report.metrics.total_cases} Skenario)
                  </h3>
                  <span className="rounded-[4px] border border-status-ok/30 bg-status-ok/10 px-2 py-0.5 font-mono text-[0.7rem] text-status-ok">
                    Lulus {report.metrics.overall_pass_pct}% · Gate TF-IDF {report.metrics.min_score_threshold}
                  </span>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full border-collapse text-left text-[0.73rem]">
                    <thead>
                      <tr className="border-b border-border-subtle text-text-muted">
                        <th className="py-1.5 pr-2 font-medium">ID</th>
                        <th className="py-1.5 pr-2 font-medium">Tipe</th>
                        <th className="py-1.5 pr-2 font-medium">Query Uji</th>
                        <th className="py-1.5 pr-2 font-medium">Rank</th>
                        <th className="py-1.5 pr-2 font-medium">Hybrid</th>
                        <th className="py-1.5 pr-2 font-medium">TF-IDF</th>
                        <th className="py-1.5 pr-2 font-medium">BM25</th>
                        <th className="py-1.5 font-medium">Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {report.cases.map((row) => (
                        <tr
                          key={row.id}
                          className="border-b border-border-subtle/50 last:border-b-0"
                        >
                          <td className="py-1.5 pr-2 font-mono text-text-muted">{row.id}</td>
                          <td className="py-1.5 pr-2 whitespace-nowrap text-text-secondary">
                            {row.type}
                          </td>
                          <td className="py-1.5 pr-2 text-text-primary">{row.query}</td>
                          <td className="py-1.5 pr-2 font-mono whitespace-nowrap text-[#93c5fd]">
                            {row.match_rank}
                          </td>
                          <td className="py-1.5 pr-2 font-mono text-text-primary">
                            {row.score.toFixed(2)}
                          </td>
                          <td className="py-1.5 pr-2 font-mono text-text-secondary">
                            {(row.tfidf_score ?? 0).toFixed(2)}
                          </td>
                          <td className="py-1.5 pr-2 font-mono text-text-secondary">
                            {(row.bm25_score ?? 0).toFixed(2)}
                          </td>
                          <td className="py-1.5 whitespace-nowrap">
                            <span
                              className={`rounded-[4px] px-1.5 py-0.5 font-mono text-[0.68rem] ${
                                row.passed
                                  ? "bg-status-ok/12 text-status-ok"
                                  : "bg-[#ef4444]/15 text-[#fca5a5]"
                              }`}
                            >
                              {row.status}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          ) : (
            <div className="flex flex-col gap-3">
              <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                <div className="rounded-[10px] border border-border-subtle bg-bg-surface p-3">
                  <div className="text-[0.7rem] text-text-muted">Accuracy (Test Set)</div>
                  <div className="mt-1 text-[1.15rem] font-semibold text-status-ok">
                    {report.ml_classifier.accuracy_pct}%
                  </div>
                </div>
                <div className="rounded-[10px] border border-border-subtle bg-bg-surface p-3">
                  <div className="text-[0.7rem] text-text-muted">Macro F1-Score</div>
                  <div className="mt-1 text-[1.15rem] font-semibold text-[#60a5fa]">
                    {report.ml_classifier.macro_f1_pct}%
                  </div>
                </div>
                <div className="rounded-[10px] border border-border-subtle bg-bg-surface p-3">
                  <div className="text-[0.7rem] text-text-muted">Data Latih (80%)</div>
                  <div className="mt-1 text-[1.15rem] font-semibold text-text-primary">
                    {report.ml_classifier.train_count}
                  </div>
                </div>
                <div className="rounded-[10px] border border-border-subtle bg-bg-surface p-3">
                  <div className="text-[0.7rem] text-text-muted">Data Uji (20%)</div>
                  <div className="mt-1 text-[1.15rem] font-semibold text-text-primary">
                    {report.ml_classifier.test_count}
                  </div>
                </div>
              </div>

              <div className="rounded-[10px] border border-border-subtle bg-bg-surface p-3.5">
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                  <h3 className="m-0 text-[0.82rem] font-semibold text-text-primary">
                    {report.ml_classifier.algorithm}
                  </h3>
                  <span className="font-mono text-[0.72rem] text-text-muted">
                    {report.ml_classifier.split_ratio}
                  </span>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full border-collapse text-left text-[0.75rem]">
                    <thead>
                      <tr className="border-b border-border-subtle text-text-muted">
                        <th className="py-1.5 pr-3 font-medium">Kategori</th>
                        <th className="py-1.5 pr-3 font-medium">Precision</th>
                        <th className="py-1.5 pr-3 font-medium">Recall</th>
                        <th className="py-1.5 pr-3 font-medium">F1-Score</th>
                        <th className="py-1.5 font-medium">Support (Uji)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {report.ml_classifier.per_class.map((cls) => (
                        <tr
                          key={cls.category}
                          className="border-b border-border-subtle/50 last:border-b-0"
                        >
                          <td className="py-1.5 pr-3 text-text-primary">{cls.category}</td>
                          <td className="py-1.5 pr-3 font-mono text-text-secondary">
                            {cls.precision_pct}%
                          </td>
                          <td className="py-1.5 pr-3 font-mono text-text-secondary">
                            {cls.recall_pct}%
                          </td>
                          <td className="py-1.5 pr-3 font-mono text-[#60a5fa]">
                            {cls.f1_pct}%
                          </td>
                          <td className="py-1.5 font-mono text-text-muted">{cls.support}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="mt-3 mb-0 text-[0.73rem] leading-[1.45] text-text-muted">
                  Catatan analisis: Kategori mayoritas (<em>Konsep Dasar &amp; Gejala</em>,{" "}
                  <em>Terapi, Obat &amp; Layanan</em>) mencapai F1 80%–100%, sedangkan kelas{" "}
                  <em>Zat Adiktif &amp; Gaya Hidup</em> memiliki presisi lebih rendah (40%) akibat{" "}
                  <em>class imbalance</em> (hanya 9 dari 98 entri / 2 data uji).
                </p>
              </div>
            </div>
          )
        ) : null}
      </div>
    </div>
  );
}
