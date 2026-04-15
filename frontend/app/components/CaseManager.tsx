"use client";

import { useCallback, useEffect, useState } from "react";

export interface CaseRecord {
  case_id: string;
  filename: string;
  upload_date: string;
  chunk_count: number;
  doc_case_name: string;
  doc_court: string;
  doc_judgment_date: string;
}

interface CaseManagerProps {
  activeCaseId: string | null;
  onSelect: (record: CaseRecord) => void;
  onDelete: (case_id: string) => void;
  /** Pass this to trigger a refresh after a new upload */
  refreshTrigger?: number;
}

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

function timeAgo(iso: string): string {
  if (!iso) return "";
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

export default function CaseManager({
  activeCaseId,
  onSelect,
  onDelete,
  refreshTrigger,
}: CaseManagerProps) {
  const [cases, setCases] = useState<CaseRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const fetchCases = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API_URL}/api/cases`);
      if (res.ok) {
        const data = await res.json();
        setCases(data.cases ?? []);
      }
    } catch {
      // Backend not running yet — fail silently, list stays empty
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchCases();
  }, [fetchCases, refreshTrigger]);

  const handleDelete = async (e: React.MouseEvent, case_id: string) => {
    e.stopPropagation();
    if (!confirm("Remove this case and all its embedded chunks?")) return;
    setDeletingId(case_id);
    try {
      await fetch(`${API_URL}/api/cases/${case_id}`, { method: "DELETE" });
      onDelete(case_id);
      setCases((prev) => prev.filter((c) => c.case_id !== case_id));
    } catch {
      // Ignore network errors — UI state already reflects optimistic removal
    } finally {
      setDeletingId(null);
    }
  };

  if (cases.length === 0 && !loading) return null;

  return (
    <div className="flex flex-col gap-2">
      {/* Section header */}
      <div className="divider mb-1">
        <span>Recent Cases</span>
      </div>

      {loading && cases.length === 0 && (
        <div
          className="font-mono text-xs text-center"
          style={{ color: "var(--text-muted)", padding: "8px 0" }}
        >
          Loading…
        </div>
      )}

      <div className="flex flex-col gap-1.5">
        {cases.map((c) => {
          const isActive = c.case_id === activeCaseId;
          const isDeleting = deletingId === c.case_id;

          return (
            <div
              key={c.case_id}
              onClick={() => !isDeleting && onSelect(c)}
              className="flex items-start justify-between gap-2 transition-all duration-150 cursor-pointer group"
              style={{
                background: isActive ? "var(--gold-glow)" : "var(--bg-surface)",
                border: `1px solid ${isActive ? "var(--border-gold)" : "var(--border-subtle)"}`,
                borderRadius: 2,
                padding: "9px 10px",
                opacity: isDeleting ? 0.4 : 1,
              }}
            >
              <div className="flex flex-col gap-0.5 min-w-0 flex-1">
                {/* Case name or filename */}
                <div
                  className="font-mono truncate"
                  style={{
                    fontSize: "0.72rem",
                    color: isActive ? "var(--gold-bright)" : "var(--text-primary)",
                    letterSpacing: "0.03em",
                  }}
                  title={c.doc_case_name || c.filename}
                >
                  {c.doc_case_name ? (
                    c.doc_case_name.length > 38
                      ? c.doc_case_name.slice(0, 36) + "…"
                      : c.doc_case_name
                  ) : (
                    c.filename.length > 28
                      ? c.filename.slice(0, 26) + "…"
                      : c.filename
                  )}
                </div>

                {/* Court + date row */}
                <div
                  className="flex items-center gap-2 font-mono"
                  style={{ fontSize: "0.6rem", color: "var(--text-muted)" }}
                >
                  {c.doc_court && (
                    <span
                      className="truncate"
                      style={{ maxWidth: 120 }}
                      title={c.doc_court}
                    >
                      {c.doc_court.replace("IN THE ", "").replace("SUPREME COURT OF INDIA", "SC India")}
                    </span>
                  )}
                  {c.doc_court && <span style={{ opacity: 0.4 }}>·</span>}
                  <span style={{ opacity: 0.7 }}>{timeAgo(c.upload_date)}</span>
                  <span style={{ opacity: 0.4 }}>·</span>
                  <span style={{ opacity: 0.6 }}>{c.chunk_count} chunks</span>
                </div>
              </div>

              {/* Delete button */}
              <button
                onClick={(e) => handleDelete(e, c.case_id)}
                disabled={isDeleting}
                className="shrink-0 opacity-0 group-hover:opacity-100 transition-opacity"
                style={{
                  background: "none",
                  border: "none",
                  cursor: "pointer",
                  color: "var(--text-muted)",
                  fontSize: "0.75rem",
                  padding: "0 2px",
                  lineHeight: 1,
                  marginTop: 1,
                }}
                title="Remove case"
              >
                ✕
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
}
