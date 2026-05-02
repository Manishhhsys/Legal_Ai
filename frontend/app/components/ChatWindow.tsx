"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import SourceCitations, { Source } from "./SourceCitations";
import PromptGrid from "./PromptGrid";
import { type LegalPrompt } from "../lib/legalPrompts";

// ── Citation popup modal ───────────────────────────────────────────────────
function CitationModal({ source, onClose }: { source: Source; onClose: () => void }) {
  // Close on Escape key
  useEffect(() => {
    const handler = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [onClose]);

  const COLLECTION_LABEL: Record<string, string> = {
    legal_corpus: "Legal Corpus",
    case_precedents: "Case Precedents",
    case_documents: "Uploaded Document",
  };

  const COLLECTION_COLOR: Record<string, string> = {
    legal_corpus: "var(--corpus-text)",
    case_precedents: "var(--precedent-text)",
    case_documents: "var(--casedoc-text)",
  };

  const accentColor = COLLECTION_COLOR[source.collection] ?? "var(--gold)";
  const scorePercent = Math.round((source.score || 0) * 100);

  // For case_documents aggregate chip, show each passage separately
  const isAggregate = source.chunk_index === -1 && source.passages;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center"
      style={{ background: "rgba(0,0,0,0.72)", backdropFilter: "blur(2px)" }}
      onClick={onClose}
    >
      <div
        className="relative flex flex-col"
        style={{
          background: "var(--bg-panel)",
          border: `1px solid ${accentColor}`,
          borderRadius: 3,
          width: "min(680px, 94vw)",
          maxHeight: "82vh",
          boxShadow: `0 0 40px rgba(0,0,0,0.6), 0 0 0 1px ${accentColor}22`,
        }}
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div style={{ padding: "16px 20px 14px", borderBottom: "1px solid var(--border-subtle)", flexShrink: 0 }}>
          <div className="flex items-start justify-between gap-3">
            <div className="flex-1 min-w-0">
              <div className="font-mono text-xs uppercase tracking-widest mb-1" style={{ color: "var(--text-muted)", fontSize: "0.58rem" }}>
                {COLLECTION_LABEL[source.collection] ?? source.collection}
                {source.score < 1 && (
                  <span style={{ marginLeft: 8, color: accentColor }}>{scorePercent}% relevance</span>
                )}
              </div>
              <div className="font-display" style={{ color: accentColor, fontSize: "1rem", lineHeight: 1.4, wordBreak: "break-word" }}>
                {source.label}
              </div>
              {/* Metadata row */}
              <div className="flex flex-wrap gap-3 mt-1.5">
                {source.page_num && (
                  <span className="font-mono text-xs" style={{ color: "var(--text-muted)", fontSize: "0.65rem" }}>
                    Page {source.page_num}
                  </span>
                )}
                {source.section_title && source.section_title !== source.label && (
                  <span className="font-mono text-xs" style={{ color: "var(--text-muted)", fontSize: "0.65rem" }}>
                    § {source.section_title}
                  </span>
                )}
              </div>
            </div>
            <button
              onClick={onClose}
              className="shrink-0 font-mono transition-colors"
              style={{
                background: "none", border: "1px solid var(--border-subtle)", borderRadius: 2,
                color: "var(--text-muted)", cursor: "pointer", padding: "2px 8px", fontSize: "0.75rem",
              }}
              title="Close (Esc)"
            >
              ✕
            </button>
          </div>
        </div>

        {/* Body — scrollable */}
        <div className="overflow-y-auto panel-scroll" style={{ padding: "16px 20px", flex: 1 }}>
          {isAggregate ? (
            // Multiple passages from the uploaded document
            <div className="flex flex-col gap-5">
              {source.passages!.map((p, idx) => (
                <div key={idx}>
                  {p.page_num && (
                    <div className="font-mono text-xs mb-1.5 uppercase tracking-widest" style={{ color: "var(--text-muted)", fontSize: "0.58rem" }}>
                      Page {p.page_num}
                    </div>
                  )}
                  <p className="font-body" style={{
                    color: "var(--text-secondary)", lineHeight: 1.85, fontSize: "0.9rem",
                    whiteSpace: "pre-wrap", wordBreak: "break-word",
                  }}>
                    {p.text}
                  </p>
                  {idx < source.passages!.length - 1 && (
                    <hr style={{ border: "none", borderTop: "1px solid var(--border-subtle)", marginTop: 16 }} />
                  )}
                </div>
              ))}
            </div>
          ) : source.text ? (
            <p className="font-body" style={{
              color: "var(--text-secondary)", lineHeight: 1.85, fontSize: "0.9rem",
              whiteSpace: "pre-wrap", wordBreak: "break-word",
            }}>
              {source.text}
            </p>
          ) : (
            <p className="font-body" style={{ color: "var(--text-muted)", fontStyle: "italic" }}>
              No passage preview available for this source.
            </p>
          )}
        </div>

        {/* Footer */}
        <div style={{ padding: "10px 20px", borderTop: "1px solid var(--border-subtle)", flexShrink: 0 }}>
          <p className="font-mono text-xs" style={{ color: "var(--text-muted)", fontSize: "0.58rem" }}>
            Press Esc or click outside to close · Content extracted from indexed legal corpus
          </p>
        </div>
      </div>
    </div>
  );
}

// One LLM response — stored for versioning when the user edits their query
interface MessageVersion {
  content: string;
  sources?: Source[];
  query: string;        // the exact query that produced this response
  promptLabel?: string;
}

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
  streaming?: boolean;
  isError?: boolean;
  promptLabel?: string;
  // Edit / versioning
  pairedMsgId?: string;      // user msg ↔ assistant msg link
  isEditing?: boolean;       // user msg: currently in edit mode
  versions?: MessageVersion[]; // assistant msg: all past responses
  activeVersion?: number;    // assistant msg: which version is shown (0-based)
}

interface ChatWindowProps {
  caseId: string;
  mode: string;
}

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const STORAGE_KEY = (id: string) => `legalai-chat-${id}`;
const MAX_STORED_MESSAGES = 40;

// ── Inline formatter: bold, italic, inline-code, [N] citation refs ─────────
// `sources` and `onCitationClick` are optional — when provided, [N] refs become clickable.
function renderInline(
  text: string,
  sources?: Source[],
  onCitationClick?: (src: Source) => void,
): React.ReactNode {
  // Split on **bold**, *italic*, `code`, [N] citation numbers
  const parts = text.split(/(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`|\[\d+\])/g);
  return parts.map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**"))
      return <strong key={i} style={{ color: "var(--gold-bright)", fontWeight: 600 }}>{part.slice(2, -2)}</strong>;
    if (part.startsWith("*") && part.endsWith("*"))
      return <em key={i} style={{ color: "var(--text-secondary)", fontStyle: "italic" }}>{part.slice(1, -1)}</em>;
    if (part.startsWith("`") && part.endsWith("`"))
      return (
        <code key={i} className="font-mono" style={{
          background: "var(--bg-elevated)", color: "var(--gold)", borderRadius: 2,
          padding: "1px 5px", fontSize: "0.85em", border: "1px solid var(--border-subtle)",
        }}>{part.slice(1, -1)}</code>
      );
    // [N] citation reference — link to corresponding source if available
    if (/^\[\d+\]$/.test(part) && sources && onCitationClick) {
      const n = parseInt(part.slice(1, -1));
      // LLM numbers chunks 1-based; sources use 0-based chunk_index
      const src = sources.find((s) => s.chunk_index === n - 1);
      return (
        <button
          key={i}
          onClick={() => src && onCitationClick(src)}
          className="font-mono transition-all"
          style={{
            background: src ? "var(--gold-glow)" : "var(--bg-elevated)",
            border: `1px solid ${src ? "var(--border-gold)" : "var(--border-subtle)"}`,
            borderRadius: 2,
            padding: "0px 4px",
            color: src ? "var(--gold)" : "var(--text-muted)",
            fontSize: "0.75em",
            cursor: src ? "pointer" : "default",
            margin: "0 2px",
            verticalAlign: "middle",
            lineHeight: 1.6,
          }}
          title={src ? `View source: ${src.label}` : `Reference [${n}]`}
        >
          {part}
        </button>
      );
    }
    return <span key={i}>{part}</span>;
  });
}

// ── Markdown renderer ──────────────────────────────────────────────────────
function renderContent(
  text: string,
  sources?: Source[],
  onCitationClick?: (src: Source) => void,
): React.ReactNode {
  const ri = (t: string) => renderInline(t, sources, onCitationClick);
  const lines = text.split("\n");
  const nodes: React.ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];
    const trimmed = line.trim();

    // ── Fenced code block ```
    if (trimmed.startsWith("```")) {
      const lang = trimmed.slice(3).trim();
      const codeLines: string[] = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith("```")) {
        codeLines.push(lines[i]);
        i++;
      }
      nodes.push(
        <pre key={i} className="font-mono" style={{
          background: "var(--bg-elevated)", border: "1px solid var(--border-subtle)",
          borderRadius: 3, padding: "10px 14px", fontSize: "0.82rem", overflowX: "auto",
          color: "var(--text-secondary)", marginTop: 8, marginBottom: 8, lineHeight: 1.6,
        }}>
          {lang && <div style={{ color: "var(--text-muted)", fontSize: "0.7rem", marginBottom: 4, textTransform: "uppercase", letterSpacing: "0.08em" }}>{lang}</div>}
          {codeLines.join("\n")}
        </pre>
      );
      i++;
      continue;
    }

    // ── Horizontal rule ---
    if (/^[-*_]{3,}$/.test(trimmed)) {
      nodes.push(<hr key={i} style={{ border: "none", borderTop: "1px solid var(--border-subtle)", margin: "12px 0" }} />);
      i++; continue;
    }

    // ── Headings — handle #, ##, ###, #### (LLMs sometimes use 4-level headings)
    // Check longest prefix first to avoid ### matching ####
    if (trimmed.startsWith("#### ")) {
      // #### → same visual weight as ###, just slightly smaller
      nodes.push(
        <h4 key={i} className="font-display mt-3 mb-1" style={{ color: "var(--color-heading)", fontSize: "0.92rem", letterSpacing: "0.05em", opacity: 0.9 }}>
          {ri(trimmed.slice(5))}
        </h4>
      );
      i++; continue;
    }
    if (trimmed.startsWith("### ")) {
      nodes.push(
        <h3 key={i} className="font-display mt-4 mb-1" style={{ color: "var(--color-heading)", fontSize: "1rem", letterSpacing: "0.05em" }}>
          {ri(trimmed.slice(4))}
        </h3>
      );
      i++; continue;
    }
    if (trimmed.startsWith("## ")) {
      nodes.push(
        <h2 key={i} className="font-display mt-5 mb-1" style={{ color: "var(--color-heading)", fontSize: "1.1rem", letterSpacing: "0.05em" }}>
          {ri(trimmed.slice(3))}
        </h2>
      );
      i++; continue;
    }
    if (trimmed.startsWith("# ")) {
      nodes.push(
        <h1 key={i} className="font-display mt-5 mb-2" style={{ color: "var(--color-heading)", fontSize: "1.2rem", letterSpacing: "0.06em" }}>
          {ri(trimmed.slice(2))}
        </h1>
      );
      i++; continue;
    }

    // ── Blockquote >
    if (trimmed.startsWith("> ")) {
      nodes.push(
        <div key={i} className="font-body" style={{
          borderLeft: "3px solid var(--border-gold)", paddingLeft: "0.75rem",
          margin: "4px 0", color: "var(--text-secondary)", fontStyle: "italic", fontSize: "0.93rem",
        }}>
          {ri(trimmed.slice(2))}
        </div>
      );
      i++; continue;
    }

    // ── Table rows | col | col |
    if (trimmed.startsWith("|") && trimmed.endsWith("|")) {
      const tableLines: string[] = [];
      while (i < lines.length && lines[i].trim().startsWith("|") && lines[i].trim().endsWith("|")) {
        tableLines.push(lines[i].trim());
        i++;
      }
      const rows = tableLines.filter((r) => !r.split("|").slice(1, -1).every((c) => /^[-:\s]+$/.test(c)));
      const [headerRow, ...bodyRows] = rows;
      // Guard: if all lines were separators the table is malformed — skip it
      if (!headerRow) continue;
      const headerCells = headerRow.split("|").slice(1, -1).map((c) => c.trim());
      nodes.push(
        <div key={`table-${i}`} style={{ overflowX: "auto", margin: "8px 0" }}>
          <table style={{ borderCollapse: "collapse", width: "100%", fontSize: "0.87rem" }}>
            <thead>
              <tr>
                {headerCells.map((cell, j) => (
                  <th key={j} className="font-mono" style={{
                    padding: "6px 10px", textAlign: "left", color: "var(--color-heading)",
                    borderBottom: "1px solid var(--border-gold)", fontWeight: 600, letterSpacing: "0.04em",
                  }}>{ri(cell)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {bodyRows.map((row, rowIdx) => {
                const cells = row.split("|").slice(1, -1).map((c) => c.trim());
                return (
                  <tr key={rowIdx} style={{ borderBottom: "1px solid var(--border-subtle)", background: rowIdx % 2 === 0 ? "transparent" : "rgba(255,255,255,0.015)" }}>
                    {cells.map((cell, j) => (
                      <td key={j} style={{ padding: "5px 10px", color: "var(--text-primary)", verticalAlign: "top" }}>{ri(cell)}</td>
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      );
      continue;
    }

    // ── Unordered list
    // Matches: "- text", "• text", "* text", "▸ text" (LLMs sometimes emit ▸ directly)
    // Also handles the case where the LLM puts "- " alone on one line and content on the next.
    if (/^(\s*)[-•*▸]\s*/.test(line) && /^(\s*)[-•*▸]/.test(trimmed)) {
      const indent = line.match(/^(\s*)/)?.[1]?.length ?? 0;
      let content = line.replace(/^\s*[-•*▸]\s*/, "").trim();

      // Empty bullet: LLM put "- " on one line and content on the next line
      // Look-ahead: if next non-empty line is not itself a bullet/heading, absorb it
      if (!content && i + 1 < lines.length) {
        const nextTrimmed = lines[i + 1].trim();
        const nextIsBullet = /^[-•*▸#|`\d]/.test(nextTrimmed);
        if (nextTrimmed && !nextIsBullet) {
          i++;
          content = lines[i].replace(/^\s+/, ""); // strip leading indent only
        }
      }

      nodes.push(
        <div key={i} className="flex gap-2 my-0.5" style={{ paddingLeft: `${0.5 + indent * 0.6}rem` }}>
          <span style={{ color: "var(--gold-dim)", flexShrink: 0, marginTop: 3, fontSize: indent > 0 ? "0.6rem" : "0.75rem" }}>
            {indent > 0 ? "◦" : "▸"}
          </span>
          <span className="font-body" style={{ fontSize: "0.93rem", lineHeight: 1.6 }}>{ri(content)}</span>
        </div>
      );
      i++; continue;
    }

    // ── Numbered list  e.g. "1. text" or "1.\n   text" (LLM two-line variant)
    const numMatch = line.match(/^(\s*)(\d+)\.\s*(.*)/);
    if (numMatch) {
      const indent = numMatch[1].length;
      let content = numMatch[3].trim();

      // Empty numbered item: absorb next non-structural line
      if (!content && i + 1 < lines.length) {
        const nextTrimmed = lines[i + 1].trim();
        const nextIsStructural = /^[-•*▸#|`\d]/.test(nextTrimmed);
        if (nextTrimmed && !nextIsStructural) {
          i++;
          content = lines[i].replace(/^\s+/, "");
        }
      }

      nodes.push(
        <div key={i} className="flex gap-2 my-0.5" style={{ paddingLeft: `${0.5 + indent * 0.6}rem` }}>
          <span className="font-mono shrink-0" style={{ color: "var(--gold-dim)", fontSize: "0.85rem", minWidth: "1.5rem" }}>
            {numMatch[2]}.
          </span>
          <span className="font-body" style={{ fontSize: "0.93rem", lineHeight: 1.6 }}>{ri(content)}</span>
        </div>
      );
      i++; continue;
    }

    // ── Empty line
    if (!trimmed) {
      nodes.push(<div key={i} style={{ height: "0.4rem" }} />);
      i++; continue;
    }

    // ── Plain paragraph
    nodes.push(
      <p key={i} className="font-body my-0.5" style={{ fontSize: "0.93rem", lineHeight: 1.7, color: "var(--text-primary)" }}>
        {ri(line)}
      </p>
    );
    i++;
  }

  return nodes;
}

// ── Inline edit bubble — replaces user message with editable textarea ─────
function EditBubble({
  initialValue,
  onSubmit,
  onCancel,
  disabled,
}: {
  initialValue: string;
  onSubmit: (v: string) => void;
  onCancel: () => void;
  disabled: boolean;
}) {
  const [value, setValue] = useState(initialValue);
  const ref = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    ref.current?.focus();
    // Place cursor at end
    const len = ref.current?.value.length ?? 0;
    ref.current?.setSelectionRange(len, len);
  }, []);

  const submit = () => { if (value.trim() && !disabled) onSubmit(value.trim()); };

  return (
    <div style={{
      background: "var(--bg-surface)",
      border: "1px solid var(--border-gold)",
      borderRadius: "2px 2px 0 2px",
      padding: "10px 14px",
      minWidth: 280,
    }}>
      <div className="font-mono text-xs mb-2 uppercase tracking-widest" style={{ color: "var(--gold-dim)", fontSize: "0.58rem" }}>
        ✎ Editing query
      </div>
      <textarea
        ref={ref}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); }
          if (e.key === "Escape") onCancel();
        }}
        rows={3}
        className="font-body w-full resize-none bg-transparent outline-none"
        style={{ color: "var(--text-primary)", fontSize: "0.95rem", lineHeight: 1.6, caretColor: "var(--gold)" }}
        disabled={disabled}
      />
      <div className="flex items-center justify-end gap-2 mt-2">
        <button
          onClick={onCancel}
          className="font-mono text-xs transition-colors"
          style={{ background: "none", border: "1px solid var(--border-subtle)", borderRadius: 2, cursor: "pointer", color: "var(--text-muted)", padding: "3px 10px", fontSize: "0.65rem", letterSpacing: "0.06em" }}
        >
          Cancel
        </button>
        <button
          onClick={submit}
          disabled={!value.trim() || disabled}
          className="font-mono text-xs transition-all"
          style={{
            background: value.trim() && !disabled ? "var(--gold-glow)" : "none",
            border: `1px solid ${value.trim() && !disabled ? "var(--border-gold)" : "var(--border-subtle)"}`,
            borderRadius: 2, cursor: value.trim() && !disabled ? "pointer" : "not-allowed",
            color: value.trim() && !disabled ? "var(--gold)" : "var(--text-muted)",
            padding: "3px 14px", fontSize: "0.65rem", letterSpacing: "0.06em",
          }}
        >
          Resend →
        </button>
      </div>
    </div>
  );
}

// ── Component ──────────────────────────────────────────────────────────────
export default function ChatWindow({ caseId, mode }: ChatWindowProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [showPromptPanel, setShowPromptPanel] = useState(false);
  const [modalSource, setModalSource] = useState<Source | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // ── Persistence ────────────────────────────────────────────────────────
  useEffect(() => {
    if (!caseId) { setMessages([]); return; }
    try {
      const raw = localStorage.getItem(STORAGE_KEY(caseId));
      setMessages(raw ? JSON.parse(raw).map((m: Message) => ({ ...m, streaming: false })) : []);
    } catch { setMessages([]); }
  }, [caseId]);

  useEffect(() => {
    if (!caseId || isStreaming || messages.length === 0) return;
    try {
      localStorage.setItem(STORAGE_KEY(caseId), JSON.stringify(messages.slice(-MAX_STORED_MESSAGES)));
    } catch { /* quota */ }
  }, [caseId, messages, isStreaming]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // ── Actions ────────────────────────────────────────────────────────────
  const clearChat = useCallback(() => {
    if (!confirm("Clear this conversation? The case file stays uploaded.")) return;
    setMessages([]);
    if (caseId) localStorage.removeItem(STORAGE_KEY(caseId));
  }, [caseId]);

  const copyMessage = useCallback(async (msg: Message) => {
    const plain = msg.content.replace(/#{1,3} /g, "").replace(/\*\*(.*?)\*\*/g, "$1");
    await navigator.clipboard.writeText(plain);
    setCopiedId(msg.id);
    setTimeout(() => setCopiedId(null), 1800);
  }, []);

  const exportChat = useCallback(() => {
    if (!messages.length) return;
    const lines = [`Legal AI — Case ${caseId}`, "=".repeat(60), ""];
    for (const m of messages) {
      if (m.role === "user") {
        lines.push(`[QUERY]${m.promptLabel ? ` (${m.promptLabel})` : ""}`, m.content, "");
      } else {
        lines.push("[LEGAL ANALYSIS]", m.content, "");
        if (m.sources?.length) lines.push("Sources: " + m.sources.map((s) => s.label).join(" | "), "");
        lines.push("-".repeat(60), "");
      }
    }
    const blob = new Blob([lines.join("\n")], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `legal-analysis-${caseId.slice(0, 8)}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  }, [caseId, messages]);

  // ── Shared SSE streaming helper ───────────────────────────────────────
  // Streams a chat request and calls callbacks as tokens/sources/done arrive.
  const streamChat = useCallback(async (
    query: string,
    preset: string,
    history: { role: string; content: string }[],
    onToken: (token: string) => void,
    onSources: (sources: Source[]) => void,
    onDone: () => void,
    onError: (msg: string) => void,
  ) => {
    const res = await fetch(`${API_URL}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, case_id: caseId, preset, mode, history }),
    });
    if (!res.ok) throw new Error(`API error ${res.status}`);
    if (!res.body) throw new Error("No response body");

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split("\n\n");
      buffer = events.pop() ?? "";
      for (const event of events) {
        if (!event.startsWith("data: ")) continue;
        const data = event.slice(6).trim();
        if (data === "[DONE]") { onDone(); return; }
        if (data.startsWith("[SOURCES]")) { onSources(JSON.parse(data.slice(9))); continue; }
        try {
          const parsed = JSON.parse(data);
          if (parsed.error) { onError(parsed.error); return; }
          onToken(parsed.token ?? "");
        } catch { /* malformed chunk */ }
      }
    }
  }, [caseId, mode]);

  // ── Core send — new message pair ──────────────────────────────────────
  const sendMessage = useCallback(async (
    queryOverride?: string,
    presetOverride?: string,
    promptLabel?: string,
  ) => {
    const query = (queryOverride ?? input).trim();
    if (!query || isStreaming) return;
    const preset = presetOverride ?? "base_system";

    const userId = Date.now().toString();
    const assistantId = (Date.now() + 1).toString();

    const userMsg: Message = {
      id: userId, role: "user", content: query, promptLabel,
      pairedMsgId: assistantId,
    };
    const assistantMsg: Message = {
      id: assistantId, role: "assistant", content: "", streaming: true,
      pairedMsgId: userId, versions: [],
    };

    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    if (!queryOverride) setInput("");
    setIsStreaming(true);

    const history = messages.slice(-12).map((m) => ({ role: m.role, content: m.content }));

    try {
      await streamChat(
        query, preset, history,
        (token) => setMessages((prev) => prev.map((m) =>
          m.id === assistantId ? { ...m, content: m.content + token } : m)),
        (sources) => setMessages((prev) => prev.map((m) =>
          m.id === assistantId ? { ...m, sources } : m)),
        () => {
          // On done: seal current response as v1 in versions array
          setMessages((prev) => prev.map((m) => {
            if (m.id !== assistantId) return m;
            const v1: MessageVersion = { content: m.content, sources: m.sources, query, promptLabel };
            return { ...m, streaming: false, versions: [v1], activeVersion: 0 };
          }));
          setIsStreaming(false);
        },
        (errMsg) => {
          setMessages((prev) => prev.map((m) =>
            m.id === assistantId ? { ...m, content: errMsg, isError: true, streaming: false } : m));
          setIsStreaming(false);
        },
      );
    } catch (err) {
      setMessages((prev) => prev.map((m) =>
        m.id === assistantId
          ? { ...m, content: `Error: ${err instanceof Error ? err.message : "Request failed"}`, streaming: false }
          : m));
      setIsStreaming(false);
    }
  }, [caseId, input, isStreaming, messages, streamChat]);

  // ── Edit & resend — adds a new version to the existing assistant message ─
  const editAndResend = useCallback(async (
    userMsgId: string,
    assistantMsgId: string,
    newQuery: string,
    preset: string,
    promptLabel?: string,
  ) => {
    if (!newQuery.trim() || isStreaming) return;

    // Update user bubble + clear assistant bubble for streaming
    setMessages((prev) => prev.map((m) => {
      if (m.id === userMsgId) return { ...m, content: newQuery, promptLabel, isEditing: false };
      if (m.id === assistantMsgId) return { ...m, content: "", sources: undefined, streaming: true };
      return m;
    }));
    setIsStreaming(true);

    const history = messages
      .filter((m) => m.id !== userMsgId && m.id !== assistantMsgId)
      .slice(-12)
      .map((m) => ({ role: m.role, content: m.content }));

    try {
      await streamChat(
        newQuery, preset, history,
        (token) => setMessages((prev) => prev.map((m) =>
          m.id === assistantMsgId ? { ...m, content: m.content + token } : m)),
        (sources) => setMessages((prev) => prev.map((m) =>
          m.id === assistantMsgId ? { ...m, sources } : m)),
        () => {
          setMessages((prev) => prev.map((m) => {
            if (m.id !== assistantMsgId) return m;
            const newVersion: MessageVersion = { content: m.content, sources: m.sources, query: newQuery, promptLabel };
            const versions = [...(m.versions ?? []), newVersion];
            return { ...m, streaming: false, versions, activeVersion: versions.length - 1 };
          }));
          setIsStreaming(false);
        },
        (errMsg) => {
          setMessages((prev) => prev.map((m) =>
            m.id === assistantMsgId ? { ...m, content: errMsg, isError: true, streaming: false } : m));
          setIsStreaming(false);
        },
      );
    } catch (err) {
      setMessages((prev) => prev.map((m) =>
        m.id === assistantMsgId
          ? { ...m, content: `Error: ${err instanceof Error ? err.message : "Request failed"}`, streaming: false }
          : m));
      setIsStreaming(false);
    }
  }, [isStreaming, messages, streamChat]);

  // ── Navigate between versions on an assistant message ─────────────────
  const goToVersion = useCallback((assistantMsgId: string, index: number) => {
    setMessages((prev) => prev.map((m) => {
      if (m.id !== assistantMsgId || !m.versions) return m;
      const v = m.versions[index];
      if (!v) return m;
      return { ...m, content: v.content, sources: v.sources, activeVersion: index };
    }));
  }, []);

  // ── Enter / exit edit mode on a user message ──────────────────────────
  const toggleEdit = useCallback((msgId: string, editing: boolean) => {
    setMessages((prev) => prev.map((m) => m.id === msgId ? { ...m, isEditing: editing } : m));
  }, []);

  // Called when a prompt card is clicked
  const handlePromptSelect = useCallback((prompt: LegalPrompt) => {
    setShowPromptPanel(false);
    sendMessage(prompt.query, prompt.preset, prompt.label);
  }, [sendMessage]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); }
  };

  const handleInputChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInput(e.target.value);
    e.target.style.height = "auto";
    e.target.style.height = Math.min(e.target.scrollHeight, 160) + "px";
  };

  const showGrid = messages.length === 0 && !showPromptPanel;

  // ── Render ─────────────────────────────────────────────────────────────
  return (
    <div className="flex flex-col h-full">

      {/* Toolbar — always shown once case is loaded */}
      <div
        className="flex items-center justify-between shrink-0 px-5"
        style={{ borderBottom: "1px solid var(--border-subtle)", background: "var(--bg-panel)", height: 36 }}
      >
        {/* Left: Prompts toggle */}
        <button
          onClick={() => setShowPromptPanel((v) => !v)}
          disabled={isStreaming}
          className="font-mono text-xs flex items-center gap-1.5 transition-all"
          style={{
            background: showPromptPanel ? "var(--gold-glow)" : "none",
            border: showPromptPanel ? "1px solid var(--border-gold)" : "1px solid transparent",
            borderRadius: 2,
            cursor: isStreaming ? "not-allowed" : "pointer",
            color: showPromptPanel ? "var(--gold-bright)" : "var(--text-muted)",
            letterSpacing: "0.06em",
            padding: "2px 8px",
            opacity: isStreaming ? 0.5 : 1,
          }}
          title={showPromptPanel ? "Close prompt list" : "Browse analysis prompts"}
        >
          ⚡ Prompts {showPromptPanel ? "▲" : "▼"}
        </button>

        {/* Right: Export + Clear (only when messages exist) */}
        {messages.length > 0 && (
          <div className="flex items-center gap-3">
            <button
              onClick={exportChat}
              className="font-mono text-xs transition-colors"
              style={{ background: "none", border: "none", cursor: "pointer", color: "var(--text-muted)", letterSpacing: "0.06em" }}
              title="Download conversation as .txt"
            >
              ↓ Export
            </button>
            <span style={{ color: "var(--border-subtle)" }}>|</span>
            <button
              onClick={clearChat}
              className="font-mono text-xs transition-colors"
              style={{ background: "none", border: "none", cursor: "pointer", color: "var(--text-muted)", letterSpacing: "0.06em" }}
              title="Clear conversation"
            >
              ✕ Clear
            </button>
          </div>
        )}
      </div>

      {/* Slide-down prompt panel (when toggled from toolbar on an active session) */}
      {showPromptPanel && messages.length > 0 && (
        <div
          className="overflow-y-auto panel-scroll shrink-0 animate-fade-in"
          style={{
            borderBottom: "1px solid var(--border-subtle)",
            background: "var(--bg-panel)",
            maxHeight: "55vh",
          }}
        >
          <PromptGrid caseId={caseId} onSelect={handlePromptSelect} />
        </div>
      )}

      {/* Message list / Prompt grid (empty state) */}
      <div className="flex-1 overflow-y-auto panel-scroll px-4 py-4 flex flex-col gap-6">

        {showGrid ? (
          <PromptGrid caseId={caseId} onSelect={handlePromptSelect} />
        ) : (
          messages.map((msg) => (
            <div key={msg.id} className="flex flex-col gap-1 animate-slide-up">

              {/* ── User message ────────────────────────────────── */}
              {msg.role === "user" ? (
                <div className="flex justify-end">
                  <div className="max-w-[75%] group/user" style={{ position: "relative" }}>

                    {msg.isEditing ? (
                      /* ── Edit mode: inline textarea ── */
                      <EditBubble
                        initialValue={msg.content}
                        onSubmit={(newQuery) => {
                          const assistantMsg = messages.find((m) => m.id === msg.pairedMsgId);
                          if (assistantMsg) {
                            const preset = assistantMsg.versions?.[0] ? "base_system" : "base_system";
                            editAndResend(msg.id, assistantMsg.id, newQuery, preset, msg.promptLabel);
                          }
                        }}
                        onCancel={() => toggleEdit(msg.id, false)}
                        disabled={isStreaming}
                      />
                    ) : (
                      /* ── Normal display ── */
                      <div
                        style={{
                          background: "var(--bg-surface)",
                          border: "1px solid var(--border-default)",
                          borderRadius: "2px 2px 0 2px",
                          padding: "10px 14px",
                        }}
                      >
                        <div className="flex items-center justify-between mb-1 gap-2">
                          <span className="font-mono text-xs uppercase tracking-widest" style={{ color: "var(--text-muted)", fontSize: "0.6rem" }}>
                            {msg.promptLabel ?? "Custom Query"}
                          </span>
                          {/* Edit pencil — shown on hover, hidden while streaming */}
                          {!isStreaming && (
                            <button
                              onClick={() => toggleEdit(msg.id, true)}
                              className="font-mono opacity-0 group-hover/user:opacity-100 transition-opacity"
                              style={{
                                background: "none", border: "1px solid var(--border-subtle)",
                                borderRadius: 2, cursor: "pointer",
                                color: "var(--text-muted)", fontSize: "0.6rem",
                                padding: "1px 6px", letterSpacing: "0.06em", flexShrink: 0,
                              }}
                              title="Edit and resend"
                            >
                              ✎ Edit
                            </button>
                          )}
                        </div>
                        <p className="font-body" style={{ color: "var(--text-primary)", fontSize: "1rem", lineHeight: 1.5 }}>
                          {msg.promptLabel ?? msg.content}
                        </p>
                      </div>
                    )}
                  </div>
                </div>

              ) : (
                /* ── Assistant message ──────────────────────────── */
                <div className="flex flex-col gap-1">
                  <div style={{ borderLeft: `2px solid ${msg.isError ? "#7a2020" : "var(--color-label)"}`, paddingLeft: "1.25rem" }}>

                    {/* Label row */}
                    <div
                      className="font-mono text-xs mb-2 uppercase tracking-widest flex items-center justify-between gap-2"
                      style={{ color: "var(--color-label)", fontSize: "0.6rem" }}
                    >
                      <div className="flex items-center gap-2">
                        <span>Legal Analysis</span>
                        {msg.streaming && (
                          <span className="thinking-dots flex items-center gap-1"><span /><span /><span /></span>
                        )}
                      </div>
                      {!msg.streaming && !msg.isError && msg.content && (
                        <button
                          onClick={() => copyMessage(msg)}
                          className="font-mono transition-colors"
                          style={{
                            background: "none", border: "none", cursor: "pointer",
                            color: copiedId === msg.id ? "var(--gold)" : "var(--text-muted)",
                            fontSize: "0.6rem", letterSpacing: "0.06em", textTransform: "uppercase",
                          }}
                          title="Copy to clipboard"
                        >
                          {copiedId === msg.id ? "✓ Copied" : "⎘ Copy"}
                        </button>
                      )}
                    </div>

                    {/* Response body */}
                    <div className="prose-legal">
                      {msg.isError ? (
                        <div className="font-mono text-sm" style={{
                          color: "#c05050", background: "rgba(122,32,32,0.12)",
                          border: "1px solid #7a2020", borderRadius: 2, padding: "10px 14px", lineHeight: 1.6,
                        }}>
                          ⚠ {msg.content}
                        </div>
                      ) : msg.content ? (
                        <div className={msg.streaming ? "typing-cursor" : ""}>
                          {renderContent(msg.content, msg.sources, setModalSource)}
                        </div>
                      ) : (
                        msg.streaming && (
                          <div className="flex items-center gap-2" style={{ color: "var(--text-muted)" }}>
                            <span className="thinking-dots flex items-center gap-1"><span /><span /><span /></span>
                            <span className="font-mono text-xs" style={{ fontSize: "0.75rem" }}>Analysing case…</span>
                          </div>
                        )
                      )}
                    </div>

                    {/* Sources */}
                    {msg.sources && msg.sources.length > 0 && (
                      <SourceCitations sources={msg.sources} onChipClick={setModalSource} />
                    )}

                    {/* ── Version navigator ── only when > 1 version exists */}
                    {!msg.streaming && (msg.versions?.length ?? 0) > 1 && (
                      <div className="flex items-center gap-2 mt-3">
                        <button
                          onClick={() => goToVersion(msg.id, (msg.activeVersion ?? 0) - 1)}
                          disabled={(msg.activeVersion ?? 0) === 0}
                          className="font-mono transition-all"
                          style={{
                            background: "none",
                            border: "1px solid var(--border-subtle)",
                            borderRadius: 2, cursor: (msg.activeVersion ?? 0) === 0 ? "not-allowed" : "pointer",
                            color: (msg.activeVersion ?? 0) === 0 ? "var(--text-muted)" : "var(--gold)",
                            opacity: (msg.activeVersion ?? 0) === 0 ? 0.35 : 1,
                            padding: "2px 8px", fontSize: "0.7rem",
                          }}
                          title="Previous version"
                        >
                          ‹
                        </button>

                        <span className="font-mono" style={{ fontSize: "0.6rem", color: "var(--text-muted)", letterSpacing: "0.1em" }}>
                          v{(msg.activeVersion ?? 0) + 1}
                          <span style={{ color: "var(--border-default)", margin: "0 3px" }}>/</span>
                          {msg.versions!.length}
                        </span>

                        <button
                          onClick={() => goToVersion(msg.id, (msg.activeVersion ?? 0) + 1)}
                          disabled={(msg.activeVersion ?? 0) >= msg.versions!.length - 1}
                          className="font-mono transition-all"
                          style={{
                            background: "none",
                            border: "1px solid var(--border-subtle)",
                            borderRadius: 2,
                            cursor: (msg.activeVersion ?? 0) >= msg.versions!.length - 1 ? "not-allowed" : "pointer",
                            color: (msg.activeVersion ?? 0) >= msg.versions!.length - 1 ? "var(--text-muted)" : "var(--gold)",
                            opacity: (msg.activeVersion ?? 0) >= msg.versions!.length - 1 ? 0.35 : 1,
                            padding: "2px 8px", fontSize: "0.7rem",
                          }}
                          title="Next version"
                        >
                          ›
                        </button>

                        {/* Show which query produced this version */}
                        {msg.versions![msg.activeVersion ?? 0]?.query && (
                          <span
                            className="font-mono truncate"
                            style={{ fontSize: "0.55rem", color: "var(--text-muted)", maxWidth: 220, opacity: 0.7 }}
                            title={msg.versions![msg.activeVersion ?? 0].query}
                          >
                            "{msg.versions![msg.activeVersion ?? 0].query}"
                          </span>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          ))
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input bar */}
      <div
        style={{ borderTop: "1px solid var(--border-subtle)", background: "var(--bg-panel)", padding: "12px 16px" }}
      >
        <div
          className="flex items-end gap-3"
          style={{
            background: "var(--bg-surface)",
            border: "1px solid var(--border-default)",
            borderRadius: 2,
            padding: "10px 12px",
          }}
        >
          <textarea
            ref={textareaRef}
            value={input}
            onChange={handleInputChange}
            onKeyDown={handleKeyDown}
            placeholder="Ask a custom question about this case…"
            disabled={isStreaming}
            rows={1}
            className="flex-1 resize-none font-body text-base bg-transparent outline-none"
            style={{ color: "var(--text-primary)", caretColor: "var(--gold)", lineHeight: 1.5, maxHeight: 160, overflow: "auto" }}
          />
          <button
            onClick={() => sendMessage()}
            disabled={isStreaming || !input.trim()}
            className="shrink-0 flex items-center justify-center transition-all duration-200"
            style={{
              width: 34, height: 34,
              background: isStreaming || !input.trim() ? "var(--bg-elevated)" : "var(--gold-glow)",
              border: `1px solid ${isStreaming || !input.trim() ? "var(--border-subtle)" : "var(--border-gold)"}`,
              borderRadius: 2,
              cursor: isStreaming || !input.trim() ? "not-allowed" : "pointer",
              color: isStreaming || !input.trim() ? "var(--text-muted)" : "var(--gold-bright)",
              fontSize: "1rem",
            }}
            title="Send (Enter)"
          >
            {isStreaming ? (
              <div className="thinking-dots flex items-center gap-0.5">
                <span style={{ width: 3, height: 3 }} /><span style={{ width: 3, height: 3 }} /><span style={{ width: 3, height: 3 }} />
              </div>
            ) : "→"}
          </button>
        </div>
        <div
          className="font-mono text-xs mt-1.5 text-right"
          style={{ color: "var(--text-muted)", fontSize: "0.6rem", letterSpacing: "0.08em" }}
        >
          Enter to send · Shift+Enter for new line
        </div>
      </div>

      {/* Citation modal — rendered outside scroll container to avoid clipping */}
      {modalSource && (
        <CitationModal source={modalSource} onClose={() => setModalSource(null)} />
      )}
    </div>
  );
}
