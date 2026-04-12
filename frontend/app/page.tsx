"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import ModeToggle from "./components/ModeToggle";
import FileUpload from "./components/FileUpload";
import ChatWindow from "./components/ChatWindow";
import CaseManager, { CaseRecord } from "./components/CaseManager";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export default function Home() {
  const [mode, setMode] = useState<"local" | "online">("local");
  const [caseId, setCaseId] = useState<string | null>(null);
  const [uploadedFileName, setUploadedFileName] = useState<string | null>(null);

  // Triggers CaseManager to re-fetch after a new upload
  const [caseRefreshTick, setCaseRefreshTick] = useState(0);

  // Ollama health state (only checked in local mode)
  const [ollamaStatus, setOllamaStatus] = useState<"ok" | "error" | "checking" | null>(null);
  const ollamaCheckRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // ── Persist mode ────────────────────────────────────────────────────────
  useEffect(() => {
    const saved = localStorage.getItem("legalai-mode");
    if (saved === "local" || saved === "online") setMode(saved);
  }, []);

  const handleModeChange = (m: "local" | "online") => {
    setMode(m);
    localStorage.setItem("legalai-mode", m);
  };

  // ── Ollama health check (local mode only) ───────────────────────────────
  const checkOllama = useCallback(async () => {
    if (mode !== "local") { setOllamaStatus(null); return; }
    setOllamaStatus("checking");
    try {
      const res = await fetch(`${API_URL}/api/health/ollama`);
      const data = await res.json();
      setOllamaStatus(data.status === "ok" ? "ok" : "error");
    } catch {
      setOllamaStatus("error");
    }
  }, [mode]);

  useEffect(() => {
    checkOllama();
    // Re-check every 30 seconds
    ollamaCheckRef.current = setInterval(checkOllama, 30_000);
    return () => { if (ollamaCheckRef.current) clearInterval(ollamaCheckRef.current); };
  }, [checkOllama]);

  // ── Upload handler ───────────────────────────────────────────────────────
  const handleUpload = (id: string, filename: string) => {
    setCaseId(id);
    setUploadedFileName(filename);
    setCaseRefreshTick((t) => t + 1); // trigger CaseManager refresh
  };

  // ── Case switch from CaseManager ─────────────────────────────────────────
  const handleCaseSelect = (record: CaseRecord) => {
    setCaseId(record.case_id);
    setUploadedFileName(record.filename);
  };

  // ── Case delete ──────────────────────────────────────────────────────────
  const handleCaseDelete = (deletedId: string) => {
    if (caseId === deletedId) {
      setCaseId(null);
      setUploadedFileName(null);
    }
  };

  return (
    <div
      className="flex flex-col h-screen overflow-hidden relative"
      style={{ background: "var(--bg-void)" }}
    >
      {/* ── Ollama warning banner ────────────────────────────────────────── */}
      {mode === "local" && ollamaStatus === "error" && (
        <div
          className="shrink-0 flex items-center justify-between px-5 font-mono text-xs animate-fade-in"
          style={{
            background: "rgba(90,40,10,0.85)",
            borderBottom: "1px solid #7a4020",
            color: "#e09060",
            height: 34,
            letterSpacing: "0.05em",
          }}
        >
          <span>
            ⚠ Ollama not running — start with:{" "}
            <code
              style={{
                background: "rgba(0,0,0,0.3)",
                padding: "1px 6px",
                borderRadius: 2,
                color: "#f0b070",
              }}
            >
              ollama serve
            </code>
            {" "}then{" "}
            <code
              style={{
                background: "rgba(0,0,0,0.3)",
                padding: "1px 6px",
                borderRadius: 2,
                color: "#f0b070",
              }}
            >
              ollama pull mistral:7b-instruct
            </code>
          </span>
          <button
            onClick={checkOllama}
            style={{
              background: "none",
              border: "1px solid #7a4020",
              borderRadius: 2,
              color: "#e09060",
              cursor: "pointer",
              padding: "2px 10px",
              fontSize: "0.65rem",
              letterSpacing: "0.08em",
            }}
          >
            Retry
          </button>
        </div>
      )}

      {/* ── Top Bar ─────────────────────────────────────────── */}
      <header
        className="flex items-center justify-between shrink-0 z-10"
        style={{
          borderBottom: "1px solid var(--border-subtle)",
          background: "var(--bg-panel)",
          padding: "0 24px",
          height: 52,
        }}
      >
        {/* Logo */}
        <div className="flex items-center gap-3">
          <span
            className="font-display"
            style={{ fontSize: "1.4rem", color: "var(--gold)", lineHeight: 1 }}
          >
            ⚖
          </span>
          <div className="flex flex-col leading-none">
            <span
              className="font-display gold-shimmer"
              style={{ fontSize: "1rem", letterSpacing: "0.18em", fontWeight: 600 }}
            >
              Legal Codex AI
            </span>
            <span
              className="font-mono"
              style={{
                fontSize: "0.55rem",
                color: "var(--text-muted)",
                letterSpacing: "0.2em",
                textTransform: "uppercase",
              }}
            >
              Indian Legal Research System
            </span>
          </div>
        </div>

        {/* Right controls */}
        <div className="flex items-center gap-6">
          {/* Active case indicator */}
          {caseId && (
            <div
              className="flex items-center gap-2 animate-fade-in font-mono text-xs"
              style={{ color: "var(--casedoc-text)", fontSize: "0.7rem" }}
            >
              <span style={{ opacity: 0.6 }}>CASE</span>
              <span
                style={{
                  background: "var(--casedoc-bg)",
                  border: "1px solid var(--casedoc-border)",
                  borderRadius: 2,
                  padding: "2px 8px",
                  maxWidth: 200,
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                  whiteSpace: "nowrap",
                }}
                title={uploadedFileName ?? caseId}
              >
                {uploadedFileName ?? caseId.slice(0, 12) + "..."}
              </span>
            </div>
          )}

          {/* Ollama status dot in local mode */}
          {mode === "local" && ollamaStatus === "ok" && (
            <div
              className="flex items-center gap-1.5 font-mono"
              style={{ fontSize: "0.6rem", color: "var(--text-muted)", letterSpacing: "0.06em" }}
              title="Ollama is running"
            >
              <span
                style={{
                  width: 6, height: 6, borderRadius: "50%",
                  background: "#4a9960", display: "inline-block",
                }}
              />
              Ollama
            </div>
          )}

          <ModeToggle mode={mode} onChange={handleModeChange} />
        </div>
      </header>

      {/* ── Body ─────────────────────────────────────────────── */}
      <div className="flex flex-1 overflow-hidden">

        {/* ── Left Sidebar ───────────────────────────────────── */}
        <aside
          className="shrink-0 flex flex-col panel-scroll overflow-y-auto"
          style={{
            width: 280,
            borderRight: "1px solid var(--border-subtle)",
            background: "var(--bg-panel)",
            padding: "20px 16px",
            gap: "20px",
            display: "flex",
            flexDirection: "column",
          }}
        >
          <FileUpload
            onUpload={handleUpload}
            mode={mode}
            activeCaseId={caseId}
          />

          <div style={{ borderTop: "1px solid var(--border-subtle)", margin: "4px 0" }} />

          {/* Case history list */}
          <CaseManager
            activeCaseId={caseId}
            onSelect={handleCaseSelect}
            onDelete={handleCaseDelete}
            refreshTrigger={caseRefreshTick}
          />

          {/* Footer */}
          <div className="mt-auto pt-4" style={{ borderTop: "1px solid var(--border-subtle)" }}>
            <div
              className="font-mono"
              style={{
                fontSize: "0.6rem",
                color: "var(--text-muted)",
                lineHeight: 1.7,
                letterSpacing: "0.05em",
              }}
            >
              <div>ChromaDB · Local storage</div>
              <div>
                {mode === "local" ? "Mistral 7B · Ollama" : "LLaMA 3.3 70B · Groq"}
              </div>
              <div>BAAI/bge-m3 · Embeddings</div>
            </div>
          </div>
        </aside>

        {/* ── Main Chat Area ─────────────────────────────────── */}
        <main className="flex-1 overflow-hidden flex flex-col">
          {caseId ? (
            <ChatWindow caseId={caseId} mode={mode} />
          ) : (
            /* Empty state */
            <div className="flex-1 flex flex-col items-center justify-center gap-6 animate-fade-in">
              <div
                className="font-display text-7xl animate-pulse-gold"
                style={{ color: "var(--gold-dim)", lineHeight: 1 }}
              >
                ⚖
              </div>
              <div className="flex flex-col items-center gap-2 text-center">
                <h2
                  className="font-display"
                  style={{ fontSize: "1.6rem", color: "var(--text-primary)", letterSpacing: "0.1em" }}
                >
                  Upload a Case File
                </h2>
                <p
                  className="font-body"
                  style={{
                    color: "var(--text-secondary)",
                    fontSize: "1.05rem",
                    maxWidth: 400,
                    lineHeight: 1.6,
                  }}
                >
                  Drop your FIR, bail application, charge sheet, contract, or judgment
                  into the sidebar to begin analysis.
                </p>
              </div>

              {/* Feature pills */}
              <div className="flex flex-wrap gap-2 justify-center mt-2">
                {[
                  "IPC & BNS Sections",
                  "CrPC & BNSS",
                  "SC Precedents",
                  "Bail Jurisprudence",
                  "Evidence Act",
                  "Constitution",
                ].map((tag) => (
                  <span
                    key={tag}
                    className="font-mono text-xs"
                    style={{
                      background: "var(--bg-surface)",
                      border: "1px solid var(--border-subtle)",
                      borderRadius: 2,
                      padding: "4px 10px",
                      color: "var(--text-muted)",
                      fontSize: "0.68rem",
                      letterSpacing: "0.08em",
                    }}
                  >
                    {tag}
                  </span>
                ))}
              </div>

              <div
                className="font-mono text-xs"
                style={{
                  color: "var(--text-muted)",
                  fontSize: "0.65rem",
                  letterSpacing: "0.2em",
                  opacity: 0.4,
                }}
              >
                ── ALL DATA STAYS ON YOUR MACHINE ──
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
