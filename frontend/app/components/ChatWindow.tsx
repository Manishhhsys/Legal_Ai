"use client";

import { useEffect, useRef, useState } from "react";
import SourceCitations, { Source } from "./SourceCitations";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
  streaming?: boolean;
  isError?: boolean;
}

interface ChatWindowProps {
  caseId: string;
  preset: string;
  mode: string;
}

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

function renderContent(text: string): React.ReactNode {
  const lines = text.split("\n");
  return lines.map((line, i) => {
    // Headings
    if (line.startsWith("### ")) {
      return (
        <h3 key={i} className="font-display mt-4 mb-1" style={{ color: "var(--gold)", fontSize: "1rem", letterSpacing: "0.05em" }}>
          {line.replace("### ", "")}
        </h3>
      );
    }
    if (line.startsWith("## ")) {
      return (
        <h2 key={i} className="font-display mt-5 mb-1.5" style={{ color: "var(--gold-bright)", fontSize: "1.1rem", letterSpacing: "0.05em" }}>
          {line.replace("## ", "")}
        </h2>
      );
    }
    if (line.startsWith("# ")) {
      return (
        <h1 key={i} className="font-display mt-5 mb-2" style={{ color: "var(--gold-bright)", fontSize: "1.2rem", letterSpacing: "0.06em" }}>
          {line.replace("# ", "")}
        </h1>
      );
    }
    // Bold
    const boldProcessed = line.split(/(\*\*[^*]+\*\*)/g).map((part, j) => {
      if (part.startsWith("**") && part.endsWith("**")) {
        return (
          <strong key={j} style={{ color: "var(--gold-bright)", fontWeight: 600 }}>
            {part.slice(2, -2)}
          </strong>
        );
      }
      return part;
    });

    // Bullet points
    if (line.startsWith("- ") || line.startsWith("• ")) {
      return (
        <div key={i} className="flex gap-2 my-0.5" style={{ paddingLeft: "0.5rem" }}>
          <span style={{ color: "var(--gold-dim)", flexShrink: 0, marginTop: 2 }}>▸</span>
          <span>{boldProcessed}</span>
        </div>
      );
    }

    // Numbered list
    const numMatch = line.match(/^(\d+)\.\s+(.+)/);
    if (numMatch) {
      return (
        <div key={i} className="flex gap-2 my-0.5" style={{ paddingLeft: "0.5rem" }}>
          <span className="font-mono shrink-0" style={{ color: "var(--gold-dim)", fontSize: "0.85rem", minWidth: "1.5rem" }}>
            {numMatch[1]}.
          </span>
          <span>{boldProcessed}</span>
        </div>
      );
    }

    // Empty line
    if (!line.trim()) return <div key={i} style={{ height: "0.5rem" }} />;

    return (
      <p key={i} className="my-0.5">
        {boldProcessed}
      </p>
    );
  });
}

export default function ChatWindow({ caseId, preset, mode }: ChatWindowProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const sendMessage = async () => {
    const query = input.trim();
    if (!query || isStreaming) return;

    const userMsg: Message = {
      id: Date.now().toString(),
      role: "user",
      content: query,
    };

    const assistantId = (Date.now() + 1).toString();
    const assistantMsg: Message = {
      id: assistantId,
      role: "assistant",
      content: "",
      streaming: true,
    };

    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    setInput("");
    setIsStreaming(true);

    // Build history from last 6 turns
    const history = messages.slice(-12).map((m) => ({
      role: m.role,
      content: m.content,
    }));

    try {
      const res = await fetch(`${API_URL}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query,
          case_id: caseId,
          preset,
          mode,
          history,
        }),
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
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, streaming: false } : m))
            );
            setIsStreaming(false);
            return;
          }

          if (data.startsWith("[SOURCES]")) {
            const sources: Source[] = JSON.parse(data.slice(9));
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, sources } : m))
            );
            continue;
          }

          try {
            const parsed = JSON.parse(data);

            // LLM-level error forwarded from backend
            if (parsed.error) {
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantId
                    ? { ...m, content: parsed.error, isError: true, streaming: false }
                    : m
                )
              );
              setIsStreaming(false);
              return;
            }

            const token = parsed.token ?? "";
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, content: m.content + token } : m
              )
            );
          } catch {
            // malformed chunk — ignore
          }
        }
      }
    } catch (err) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId
            ? {
                ...m,
                content: `Error: ${err instanceof Error ? err.message : "Request failed"}`,
                streaming: false,
              }
            : m
        )
      );
      setIsStreaming(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  // Auto-resize textarea
  const handleInput = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInput(e.target.value);
    e.target.style.height = "auto";
    e.target.style.height = Math.min(e.target.scrollHeight, 160) + "px";
  };

  return (
    <div className="flex flex-col h-full">
      {/* Messages */}
      <div className="flex-1 overflow-y-auto panel-scroll px-6 py-6 flex flex-col gap-6">
        {messages.length === 0 && (
          <div
            className="flex flex-col items-center justify-center h-full gap-4 animate-fade-in"
            style={{ opacity: 0.5 }}
          >
            <div
              className="font-display text-5xl"
              style={{ color: "var(--gold-dim)", letterSpacing: "0.1em" }}
            >
              ⚖
            </div>
            <div className="font-display text-lg" style={{ color: "var(--text-muted)", letterSpacing: "0.08em" }}>
              {caseId ? "Ask your legal question" : "Upload a case file to begin"}
            </div>
          </div>
        )}

        {messages.map((msg) => (
          <div
            key={msg.id}
            className="flex flex-col gap-1 animate-slide-up"
          >
            {msg.role === "user" ? (
              /* User message */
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
                  <div
                    className="font-mono text-xs mb-1 uppercase tracking-widest"
                    style={{ color: "var(--text-muted)", fontSize: "0.6rem" }}
                  >
                    Query
                  </div>
                  <p className="font-body" style={{ color: "var(--text-primary)", fontSize: "1rem", lineHeight: 1.5 }}>
                    {msg.content}
                  </p>
                </div>
              </div>
            ) : (
              /* Assistant message */
              <div className="flex flex-col gap-1">
                <div
                  style={{
                    borderLeft: `2px solid ${msg.isError ? "#7a2020" : "var(--gold-dim)"}`,
                    paddingLeft: "1.25rem",
                  }}
                >
                  <div
                    className="font-mono text-xs mb-2 uppercase tracking-widest flex items-center gap-2"
                    style={{ color: "var(--gold-dim)", fontSize: "0.6rem" }}
                  >
                    <span>Legal Analysis</span>
                    {msg.streaming && (
                      <span className="thinking-dots flex items-center gap-1">
                        <span /><span /><span />
                      </span>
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
                      <div className={msg.streaming ? "typing-cursor" : ""}>
                        {renderContent(msg.content)}
                      </div>
                    ) : (
                      msg.streaming && (
                        <div className="flex items-center gap-2" style={{ color: "var(--text-muted)" }}>
                          <span className="thinking-dots flex items-center gap-1">
                            <span /><span /><span />
                          </span>
                          <span className="font-mono text-xs" style={{ fontSize: "0.75rem" }}>
                            Analysing case...
                          </span>
                        </div>
                      )
                    )}
                  </div>

                  {msg.sources && msg.sources.length > 0 && (
                    <SourceCitations sources={msg.sources} />
                  )}
                </div>
              </div>
            )}
          </div>
        ))}
        <div ref={bottomRef} />
      </div>

      {/* Input bar */}
      <div
        style={{
          borderTop: "1px solid var(--border-subtle)",
          background: "var(--bg-panel)",
          padding: "12px 16px",
        }}
      >
        <div
          className="flex items-end gap-3"
          style={{
            background: "var(--bg-surface)",
            border: `1px solid ${isStreaming ? "var(--border-default)" : "var(--border-default)"}`,
            borderRadius: 2,
            padding: "10px 12px",
            transition: "border-color 0.2s",
          }}
          onFocus={() => {}}
        >
          <textarea
            ref={textareaRef}
            value={input}
            onChange={handleInput}
            onKeyDown={handleKeyDown}
            placeholder={
              !caseId
                ? "Upload a case file first..."
                : "Ask about this case — sections, bail, precedents, risk..."
            }
            disabled={isStreaming || !caseId}
            rows={1}
            className="flex-1 resize-none font-body text-base bg-transparent outline-none"
            style={{
              color: "var(--text-primary)",
              caretColor: "var(--gold)",
              lineHeight: 1.5,
              maxHeight: 160,
              overflow: "auto",
              opacity: !caseId ? 0.5 : 1,
            }}
          />

          {/* Send button */}
          <button
            onClick={sendMessage}
            disabled={isStreaming || !input.trim() || !caseId}
            className="shrink-0 flex items-center justify-center transition-all duration-200"
            style={{
              width: 34,
              height: 34,
              background:
                isStreaming || !input.trim() || !caseId
                  ? "var(--bg-elevated)"
                  : "var(--gold-glow)",
              border: `1px solid ${
                isStreaming || !input.trim() || !caseId
                  ? "var(--border-subtle)"
                  : "var(--border-gold)"
              }`,
              borderRadius: 2,
              cursor:
                isStreaming || !input.trim() || !caseId ? "not-allowed" : "pointer",
              color:
                isStreaming || !input.trim() || !caseId
                  ? "var(--text-muted)"
                  : "var(--gold-bright)",
              fontSize: "1rem",
            }}
            title="Send (Enter)"
          >
            {isStreaming ? (
              <div className="thinking-dots flex items-center gap-0.5">
                <span style={{ width: 3, height: 3 }} />
                <span style={{ width: 3, height: 3 }} />
                <span style={{ width: 3, height: 3 }} />
              </div>
            ) : (
              "→"
            )}
          </button>
        </div>

        {/* Hint */}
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
