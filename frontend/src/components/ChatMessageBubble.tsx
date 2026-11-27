import { useState } from "react";
import type { ChatMessage } from "../types/chat";
import { getProviderLabel } from "../utils/providerDetect";
import { MarkdownContent } from "./MarkdownContent";

interface ChatMessageBubbleProps {
  message: ChatMessage;
}

export function ChatMessageBubble({ message }: ChatMessageBubbleProps) {
  const isBot = message.role === "bot";
  const [showProof, setShowProof] = useState(false);

  const getModeLabel = (): string | null => {
    if (!message.mode) return null;
    if (message.mode === "rag_llm") {
      const modelLabel = message.model ?? getProviderLabel(message.provider);
      return message.cached
        ? `Hybrid RAG · ${modelLabel} · Cache`
        : `Hybrid RAG · ${modelLabel}`;
    }
    if (message.mode === "fallback_faq") {
      return "Referensi Lokal";
    }
    return "Di Luar Cakupan";
  };

  const modeLabel = getModeLabel();
  const sources = message.sources ?? [];
  const hasProof = sources.some((src) => Boolean(src.excerpt || src.question_en));

  return (
    <article
      className={`animate-message flex flex-col gap-1.5 ${
        isBot ? "items-start" : "items-end"
      }`}
    >
      <div className="flex items-center gap-2 px-0.5 text-[0.72rem] font-semibold text-text-muted">
        <span>{isBot ? "Asisten Kesehatan Mental" : "Anda"}</span>
        {isBot && message.predicted_category && (
          <span className="rounded-[4px] border border-border-subtle bg-bg-surface px-1.5 py-0.2 font-normal text-text-secondary">
            ML Topik: {message.predicted_category}
            {typeof message.category_confidence === "number" &&
            message.category_confidence > 0
              ? ` (${Math.round(message.category_confidence)}%)`
              : ""}
          </span>
        )}
      </div>

      {isBot && message.is_crisis && (
        <div
          className="w-full rounded-[12px] border border-[#f59e0b]/45 bg-[#f59e0b]/10 px-4 py-3 text-[0.8rem] leading-[1.5] text-[#fde68a]"
          role="alert"
        >
          <div className="font-semibold text-[#fbbf24]">
            Butuh Bantuan Darurat atau Sedang dalam Krisis?
          </div>
          <p className="mt-1 mb-0 text-[#fef3c7]/90">
            Anda tidak sendirian. Jika memiliki pikiran menyakiti diri atau butuh
            pertolongan segera, hubungi layanan konseling darurat{" "}
            <strong className="text-white">Kemenkes RI 119 (ekstensi 8)</strong>,{" "}
            <strong className="text-white">IGD Rumah Sakit terdekat</strong>, atau
            ceritakan kondisi Anda kepada orang tepercaya/psikolog profesional.
          </p>
        </div>
      )}

      <div
        className={`text-[0.88rem] leading-[1.62] whitespace-pre-wrap break-normal [overflow-wrap:break-word] sm:text-[0.94rem] sm:leading-[1.65] ${
          isBot
            ? "w-full max-w-full rounded-[14px] rounded-bl-[4px] border border-border-subtle bg-bg-surface px-4 py-3.5 text-text-primary shadow-[0_10px_28px_rgba(0,0,0,0.35)] sm:rounded-[16px] sm:px-6 sm:py-5"
            : "max-w-[88%] rounded-[14px] rounded-br-[4px] border border-[#1e3a8a] bg-bg-user-bubble px-3.5 py-2.5 text-[#f8fafc] shadow-[0_4px_16px_rgba(0,0,0,0.3)] sm:max-w-[78%] sm:rounded-[16px] sm:px-[18px] sm:py-3"
        }`}
      >
        {isBot ? <MarkdownContent content={message.text} /> : message.text}
      </div>

      {isBot && (modeLabel || sources.length > 0) && (
        <footer className="flex w-full flex-col gap-2 pt-0.5">
          <div className="flex flex-wrap items-center gap-1.5">
            {modeLabel && (
              <span
                className={`rounded-[4px] border px-[7px] py-0.5 font-mono text-[0.72rem] ${
                  message.mode === "rag_llm"
                    ? "border-[#1d4ed8] bg-[#2563eb]/16 text-[#93c5fd]"
                    : "border-border-subtle bg-transparent text-text-secondary"
                }`}
              >
                {modeLabel}
              </span>
            )}
            {sources.map((src, idx) => (
              <span
                className="rounded-[4px] border border-border-subtle bg-[#1b2e59]/25 px-[7px] py-0.5 font-mono text-[0.72rem] text-text-secondary"
                key={`${src.source}-${idx}`}
                title={
                  typeof src.tfidf_score === "number" &&
                  typeof src.bm25_score === "number"
                    ? `Hybrid: ${Math.round(src.score * 100)}% | TF-IDF: ${Math.round(
                        src.tfidf_score * 100
                      )}% | BM25: ${Math.round(src.bm25_score * 100)}%`
                    : undefined
                }
              >
                {src.source} · {Math.round(src.score * 100)}%
              </span>
            ))}
            {hasProof && (
              <button
                type="button"
                onClick={() => setShowProof((prev) => !prev)}
                className="cursor-pointer rounded-[4px] border border-border-subtle bg-transparent px-2 py-0.5 font-mono text-[0.7rem] text-[#93c5fd] transition-colors duration-150 hover:border-border-focus hover:bg-bg-surface"
                aria-expanded={showProof}
              >
                {showProof
                  ? "Tutup Bukti Sumber"
                  : `Lihat Bukti Kaggle (${sources.length})`}
              </button>
            )}
          </div>

          {showProof && hasProof && (
            <div className="flex flex-col gap-2 rounded-[10px] border border-border-subtle bg-bg-sidebar/90 p-3 text-[0.75rem] text-text-secondary">
              <div className="font-semibold text-text-primary">
                Konteks Asli Dataset Kaggle yang Dikirim ke LLM (Top-{sources.length})
              </div>
              {sources.map((src, idx) => (
                <div
                  key={`proof-${src.source}-${idx}`}
                  className="rounded-[8px] border border-border-subtle/70 bg-bg-surface px-3 py-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 text-[0.71rem]">
                    <span className="font-medium text-[#93c5fd]">
                      #{idx + 1} · {src.source} ({src.category})
                    </span>
                    <span className="font-mono text-text-muted">
                      Hybrid {Math.round(src.score * 100)}%
                      {typeof src.tfidf_score === "number"
                        ? ` · TF-IDF ${Math.round(src.tfidf_score * 100)}%`
                        : ""}
                      {typeof src.bm25_score === "number"
                        ? ` · BM25 ${Math.round(src.bm25_score * 100)}%`
                        : ""}
                    </span>
                  </div>
                  {src.question_en && (
                    <div className="mt-1 font-medium text-text-primary">
                      Q (EN): {src.question_en}
                    </div>
                  )}
                  {src.excerpt && (
                    <p className="mt-1 mb-0 leading-[1.45] text-text-secondary">
                      {src.excerpt}
                    </p>
                  )}
                </div>
              ))}
            </div>
          )}
        </footer>
      )}
    </article>
  );
}
