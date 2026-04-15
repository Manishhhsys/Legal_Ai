"use client";

export interface SourcePassage {
  text: string;
  page_num?: number;
}

export interface Source {
  label: string;
  collection: string;
  chunk_index: number;
  score: number;
  // Populated by backend for citation popup
  text?: string;
  page_num?: number;
  section_title?: string;
  passages?: SourcePassage[]; // for case_documents aggregate chip
}

interface SourceCitationsProps {
  sources: Source[];
  onChipClick?: (source: Source) => void;
}

const COLLECTION_CONFIG: Record<string, { bg: string; text: string; border: string; prefix: string }> = {
  legal_corpus: {
    bg: "var(--corpus-bg)",
    text: "var(--corpus-text)",
    border: "var(--corpus-border)",
    prefix: "§",
  },
  case_precedents: {
    bg: "var(--precedent-bg)",
    text: "var(--precedent-text)",
    border: "var(--precedent-border)",
    prefix: "⚖",
  },
  case_documents: {
    bg: "var(--casedoc-bg)",
    text: "var(--casedoc-text)",
    border: "var(--casedoc-border)",
    prefix: "📄",
  },
};

export default function SourceCitations({ sources, onChipClick }: SourceCitationsProps) {
  if (!sources || sources.length === 0) return null;

  return (
    <div className="flex flex-col gap-2 mt-3">
      {/* Header */}
      <div
        className="font-mono text-xs uppercase tracking-widest"
        style={{ color: "var(--text-muted)", fontSize: "0.6rem", letterSpacing: "0.14em" }}
      >
        Sources cited · click to view passage
      </div>

      {/* Chip row */}
      <div className="flex flex-wrap gap-1.5">
        {sources.map((src, i) => {
          const cfg = COLLECTION_CONFIG[src.collection] ?? {
            bg: "var(--bg-elevated)",
            text: "var(--text-secondary)",
            border: "var(--border-default)",
            prefix: "·",
          };

          const scorePercent = Math.round((src.score || 0) * 100);
          const hasPreview = !!(src.text || src.passages?.length);
          const isClickable = hasPreview && !!onChipClick;

          return (
            <button
              key={i}
              onClick={() => isClickable && onChipClick(src)}
              className="animate-stamp-in flex items-center gap-1.5 group transition-all duration-150"
              style={{
                animationDelay: `${i * 60}ms`,
                background: cfg.bg,
                border: `1px solid ${cfg.border}`,
                borderRadius: 2,
                padding: "3px 8px",
                maxWidth: 280,
                cursor: isClickable ? "pointer" : "default",
                outline: "none",
                // Subtle lift on hover when clickable
                boxShadow: "none",
              }}
              title={
                isClickable
                  ? `Click to view passage · ${src.collection} · ${scorePercent}% relevance`
                  : `${src.collection} · ${scorePercent}% relevance`
              }
              onMouseEnter={(e) => {
                if (isClickable) (e.currentTarget as HTMLElement).style.boxShadow = `0 0 0 1px ${cfg.border}`;
              }}
              onMouseLeave={(e) => {
                (e.currentTarget as HTMLElement).style.boxShadow = "none";
              }}
            >
              {/* Collection prefix icon */}
              <span style={{ color: cfg.text, fontSize: "0.7rem", opacity: 0.8, flexShrink: 0 }}>
                {cfg.prefix}
              </span>

              {/* Label */}
              <span
                className="font-mono text-xs truncate"
                style={{ color: cfg.text, fontSize: "0.7rem", maxWidth: 200 }}
              >
                {src.label}
              </span>

              {/* Score badge — visible on hover */}
              <span
                className="font-mono shrink-0 opacity-0 group-hover:opacity-100 transition-opacity duration-200"
                style={{ fontSize: "0.6rem", color: cfg.text, opacity: 0.5 }}
              >
                {scorePercent}%
              </span>

              {/* "view" indicator for clickable chips */}
              {isClickable && (
                <span
                  className="font-mono shrink-0 opacity-0 group-hover:opacity-100 transition-opacity duration-200"
                  style={{ fontSize: "0.55rem", color: cfg.text, marginLeft: 1 }}
                >
                  ↗
                </span>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}
