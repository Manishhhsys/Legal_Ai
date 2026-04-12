"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import SourceCitations, { Source } from "./SourceCitations";
import PromptGrid from "./PromptGrid";
import { type LegalPrompt } from "../lib/legalPrompts";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
  streaming?: boolean;
  isError?: boolean;
  promptLabel?: string;  // label of the prompt card that triggered this, if any
}

interface ChatWindowProps {
  caseId: string;
  mode: string;
}

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const STORAGE_KEY = (id: string) => `legalai-chat-${id}`;
const MAX_STORED_MESSAGES = 40;

// ── Markdown renderer ──────────────────────────────────────────────────────
function renderContent(text: string): React.ReactNode {
  const lines = text.split("\n");
  return lines.map((line, i) => {
    if (line.startsWith("### "))
      return (
        <h3 key={i} className="font-display mt-4 mb-1" style={{ color: "var(--gold)", fontSize: "1rem", letterSpacing: "0.05em" }}>
          {line.replace("### ", "")}
        </h3>
      );
    if (line.startsWith("## "))
      return (
        <h2 key={i} className="font-display mt-5 mb-1.5" style={{ color: "var(--gold-bright)", fontSize: "1.1rem", letterSpacing: "0.05em" }}>
          {line.replace("## ", "")}
        </h2>
      );
    if (line.startsWith("# "))
      return (
        <h1 key={i} className="font-display mt-5 mb-2" style={{ color: "var(--gold-bright)", fontSize: "1.2rem", letterSpacing: "0.06em" }}>
          {line.replace("# ", "")}
        </h1>
      );

    // Table rows — | col | col |
    if (line.trim().startsWith("|") && line.trim().endsWith("|")) {
      const cells = line.split("|").slice(1, -1).map((c) => c.trim());
      const isSeparator = cells.every((c) => /^[-:]+$/.test(c));
      if (isSeparator) return null;
      return (
        <div key={i} className="flex gap-0" style={{ borderBottom: "1px solid var(--border-subtle)" }}>
          {cells.map((cell, j) => (
            <div
              key={j}
              className="font-body"
              style={{
                flex: 1,
                padding: "5px 8px",
                fontSize: "0.88rem",
                color: "var(--text-primary)",
                borderRight: j < cells.length - 1 ? "1px solid var(--border-subtle)" : "none",
              }}
            >
              {cell}
            </div>
          ))}
        </div>
      );
    }

    const boldProcessed = line.split(/(\*\*[^*]+\*\*)/g).map((part, j) =>
      part.startsWith("**") && part.endsWith("**") ? (
        <strong key={j} style={{ color: "var(--gold-bright)", fontWeight: 600 }}>{part.slice(2, -2)}</strong>
      ) : part
    );

    if (line.startsWith("- ") || line.startsWith("• "))
      return (
        <div key={i} className="flex gap-2 my-0.5" style={{ paddingLeft: "0.5rem" }}>
          <span style={{ color: "var(--gold-dim)", flexShrink: 0, marginTop: 2 }}>▸</span>
          <span>{boldProcessed}</span>
        </div>
      );

    const numMatch = line.match(/^(\d+)\.\s+(.+)/);
    if (numMatch)
      return (
        <div key={i} className="flex gap-2 my-0.5" style={{ paddingLeft: "0.5rem" }}>
          <span className="font-mono shrink-0" style={{ color: "var(--gold-dim)", fontSize: "0.85rem", minWidth: "1.5rem" }}>
            {numMatch[1]}.
          </span>
          <span>{boldProcessed}</span>
        </div>
      );

    if (!line.trim()) return <div key={i} style={{ height: "0.5rem" }} />;

    return <p key={i} className="my-0.5">{boldProcessed}</p>;
  });
}

// ── Component ──────────────────────────────────────────────────────────────
export default function ChatWindow({ caseId, mode }: ChatWindowProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [showPromptPanel, setShowPromptPanel] = useState(false);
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
    const lines = [`Legal Codex AI — Case ${caseId}`, "=".repeat(60), ""];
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

  // ── Core send — accepts optional overrides from prompt cards ─────────
  const sendMessage = useCallback(async (
    queryOverride?: string,
    presetOverride?: string,
    promptLabel?: string,
  ) => {
    const query = (queryOverride ?? input).trim();
    if (!query || isStreaming) return;

    const preset = presetOverride ?? "base_system";

    const userMsg: Message = {
      id: Date.now().toString(),
      role: "user",
      content: query,
      promptLabel,
    };
    const assistantId = (Date.now() + 1).toString();
    const assistantMsg: Message = { id: assistantId, role: "assistant", content: "", streaming: true };

    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    if (!queryOverride) setInput("");
    setIsStreaming(true);

    const history = messages.slice(-12).map((m) => ({ role: m.role, content: m.content }));

    try {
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

          if (data === "[DONE]") {
            setMessages((prev) => prev.map((m) => m.id === assistantId ? { ...m, streaming: false } : m));
            setIsStreaming(false);
            return;
          }

          if (data.startsWith("[SOURCES]")) {
            const sources: Source[] = JSON.parse(data.slice(9));
            setMessages((prev) => prev.map((m) => m.id === assistantId ? { ...m, sources } : m));
            continue;
          }

          try {
            const parsed = JSON.parse(data);
            if (parsed.error) {
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantId ? { ...m, content: parsed.error, isError: true, streaming: false } : m
                )
              );
              setIsStreaming(false);
              return;
            }
            const token = parsed.token ?? "";
            setMessages((prev) =>
              prev.map((m) => m.id === assistantId ? { ...m, content: m.content + token } : m)
            );
          } catch { /* malformed chunk */ }
        }
      }
    } catch (err) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId
            ? { ...m, content: `Error: ${err instanceof Error ? err.message : "Request failed"}`, streaming: false }
            : m
        )
      );
      setIsStreaming(false);
    }
  }, [caseId, input, isStreaming, messages]);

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
              {msg.role === "user" ? (
                <div className="flex justify-end">
                  <div
                    className="max-w-[75%]"
                    style={{
                      background: "var(--bg-surface)",
                      border: "1px solid var(--border-default)",
                      borderRadius: "2px 2px 0 2px",
                      padding: "10px 14px",
                    }}
                  >
                    <div className="font-mono text-xs mb-1 uppercase tracking-widest" style={{ color: "var(--text-muted)", fontSize: "0.6rem" }}>
                      {msg.promptLabel ?? "Custom Query"}
                    </div>
                    {/* Show abbreviated label if it was a prompt card, else full text */}
                    <p className="font-body" style={{ color: "var(--text-primary)", fontSize: "1rem", lineHeight: 1.5 }}>
                      {msg.promptLabel ?? msg.content}
                    </p>
                  </div>
                </div>
              ) : (
                <div className="flex flex-col gap-1">
                  <div
                    style={{
                      borderLeft: `2px solid ${msg.isError ? "#7a2020" : "var(--gold-dim)"}`,
                      paddingLeft: "1.25rem",
                    }}
                  >
                    {/* Label row */}
                    <div
                      className="font-mono text-xs mb-2 uppercase tracking-widest flex items-center justify-between gap-2"
                      style={{ color: "var(--gold-dim)", fontSize: "0.6rem" }}
                    >
                      <div className="flex items-center gap-2">
                        <span>Legal Analysis</span>
                        {msg.streaming && (
                          <span className="thinking-dots flex items-center gap-1">
                            <span /><span /><span />
                          </span>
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

                    <div className="prose-legal">
                      {msg.isError ? (
                        <div
                          className="font-mono text-sm"
                          style={{
                            color: "#c05050",
                            background: "rgba(122,32,32,0.12)",
                            border: "1px solid #7a2020",
                            borderRadius: 2,
                            padding: "10px 14px",
                            lineHeight: 1.6,
                          }}
                        >
                          ⚠ {msg.content}
                        </div>
                      ) : msg.content ? (
                        <div className={msg.streaming ? "typing-cursor" : ""}>{renderContent(msg.content)}</div>
                      ) : (
                        msg.streaming && (
                          <div className="flex items-center gap-2" style={{ color: "var(--text-muted)" }}>
                            <span className="thinking-dots flex items-center gap-1"><span /><span /><span /></span>
                            <span className="font-mono text-xs" style={{ fontSize: "0.75rem" }}>Analysing case…</span>
                          </div>
                        )
                      )}
                    </div>

                    {msg.sources && msg.sources.length > 0 && <SourceCitations sources={msg.sources} />}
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
    </div>
  );
}
