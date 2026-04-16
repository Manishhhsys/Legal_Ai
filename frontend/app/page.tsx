"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import ModeToggle from "./components/ModeToggle";
import FileUpload from "./components/FileUpload";
import ChatWindow from "./components/ChatWindow";
import CaseManager, { CaseRecord } from "./components/CaseManager";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

/* ─── Landing Page ───────────────────────────────────────────────────── */
function LandingPage({ onEnter }: { onEnter: () => void }) {
  return (
    <div
      className="relative flex flex-col items-center justify-center min-h-screen overflow-hidden"
      style={{ background: "var(--bg-void)" }}
    >
      {/* Radial glow behind the seal */}
      <div
        aria-hidden
        style={{
          position: "absolute",
          top: "38%",
          left: "50%",
          transform: "translate(-50%, -50%)",
          width: 520,
          height: 520,
          borderRadius: "50%",
          background:
            "radial-gradient(ellipse at center, rgba(196,168,79,0.08) 0%, transparent 70%)",
          pointerEvents: "none",
        }}
      />

      {/* Decorative top rule */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 3,
          background:
            "linear-gradient(90deg, transparent 0%, var(--gold) 30%, var(--gold-bright) 50%, var(--gold) 70%, transparent 100%)",
          opacity: 0.7,
        }}
      />

      {/* Main card */}
      <div className="relative z-10 flex flex-col items-center text-center px-6" style={{ maxWidth: 680 }}>

        {/* Seal */}
        <div
          style={{
            fontSize: "6rem",
            lineHeight: 1,
            filter: "drop-shadow(0 0 28px rgba(196,168,79,0.35))",
            marginBottom: "1.4rem",
          }}
        >
          ⚖
        </div>

        {/* Title */}
        <h1
          className="font-display gold-shimmer"
          style={{
            fontSize: "clamp(2rem, 5vw, 3.2rem)",
            letterSpacing: "0.22em",
            fontWeight: 600,
            lineHeight: 1.15,
            marginBottom: "0.5rem",
          }}
        >
          Legal AI
        </h1>

        {/* Sub-title */}
        <p
          className="font-mono"
          style={{
            fontSize: "0.7rem",
            letterSpacing: "0.28em",
            color: "var(--text-muted)",
            textTransform: "uppercase",
            marginBottom: "2rem",
          }}
        >
          Indian Legal Research System
        </p>

        {/* Divider */}
        <div
          style={{
            width: 280,
            height: 1,
            background:
              "linear-gradient(90deg, transparent, var(--border-gold), transparent)",
            marginBottom: "2rem",
            opacity: 0.5,
          }}
        />

        {/* Description */}
        <p
          className="font-body"
          style={{
            fontSize: "1.1rem",
            color: "var(--text-secondary)",
            lineHeight: 1.75,
            maxWidth: 520,
            marginBottom: "2.8rem",
          }}
        >
          AI-powered legal analysis grounded in Indian law — IPC, CrPC, Constitution,
          Evidence Act, and landmark Supreme Court judgments. All data stays on your machine.
        </p>

        {/* Feature grid */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(3, 1fr)",
            gap: "10px",
            marginBottom: "3rem",
            width: "100%",
            maxWidth: 540,
          }}
        >
          {[
            { icon: "📋", label: "FIR Analysis" },
            { icon: "⚖", label: "Bail Application" },
            { icon: "📄", label: "Contract Review" },
            { icon: "🗂", label: "Charge Sheet" },
            { icon: "📜", label: "Judgment Summary" },
            { icon: "🔒", label: "Fully Private" },
          ].map(({ icon, label }) => (
            <div
              key={label}
              className="font-mono"
              style={{
                background: "var(--bg-panel)",
                border: "1px solid var(--border-subtle)",
                borderRadius: 4,
                padding: "10px 12px",
                fontSize: "0.68rem",
                letterSpacing: "0.06em",
                color: "var(--text-secondary)",
                display: "flex",
                alignItems: "center",
                gap: "6px",
              }}
            >
              <span style={{ fontSize: "0.85rem" }}>{icon}</span>
              {label}
            </div>
          ))}
        </div>

        {/* CTA */}
        <button
          onClick={onEnter}
          className="font-display"
          style={{
            background: "transparent",
            border: "1px solid var(--border-gold)",
            borderRadius: 3,
            color: "var(--gold)",
            cursor: "pointer",
            fontSize: "0.85rem",
            letterSpacing: "0.3em",
            padding: "14px 52px",
            textTransform: "uppercase",
            transition: "all 0.25s ease",
            boxShadow: "0 0 0 rgba(196,168,79,0)",
          }}
          onMouseEnter={(e) => {
            (e.currentTarget as HTMLButtonElement).style.background = "rgba(196,168,79,0.08)";
            (e.currentTarget as HTMLButtonElement).style.boxShadow = "0 0 20px rgba(196,168,79,0.18)";
          }}
          onMouseLeave={(e) => {
            (e.currentTarget as HTMLButtonElement).style.background = "transparent";
            (e.currentTarget as HTMLButtonElement).style.boxShadow = "0 0 0 rgba(196,168,79,0)";
          }}
        >
          Begin Analysis
        </button>

        {/* Privacy note */}
        <p
          className="font-mono"
          style={{
            marginTop: "1.6rem",
            fontSize: "0.6rem",
            letterSpacing: "0.18em",
            color: "var(--text-muted)",
            opacity: 0.5,
          }}
        >
          ── ALL CASE DATA STAYS ON YOUR MACHINE ──
        </p>
      </div>

      {/* Decorative bottom rule */}
      <div
        style={{
          position: "absolute",
          bottom: 0,
          left: 0,
          right: 0,
          height: 3,
          background:
            "linear-gradient(90deg, transparent 0%, var(--gold) 30%, var(--gold-bright) 50%, var(--gold) 70%, transparent 100%)",
          opacity: 0.7,
        }}
      />
    </div>
  );
}

/* ─── Main App ───────────────────────────────────────────────────────── */
export default function Home() {
  const [hasEntered, setHasEntered] = useState(false);
  const [mode, setMode] = useState<"local" | "online">("local");
  const [caseId, setCaseId] = useState<string | null>(null);
  const [uploadedFileName, setUploadedFileName] = useState<string | null>(null);
  const [theme, setTheme] = useState<"dark" | "light">("dark");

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

  // ── Theme — apply data-theme to <html> and persist ──────────────────────
  useEffect(() => {
    const saved = localStorage.getItem("legalai-theme");
    if (saved === "light" || saved === "dark") {
      setTheme(saved);
      document.documentElement.setAttribute("data-theme", saved);
    }
  }, []);

  const handleThemeToggle = () => {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("legalai-theme", next);
  };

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

  // Show landing page until user clicks "Begin Analysis"
  if (!hasEntered) {
    return <LandingPage onEnter={() => setHasEntered(true)} />;
  }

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
              Legal AI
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

          {/* Theme toggle */}
          <button
            onClick={handleThemeToggle}
            title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
            className="font-mono transition-all"
            style={{
              background: "none",
              border: "1px solid var(--border-subtle)",
              borderRadius: 2,
              cursor: "pointer",
              color: "var(--text-muted)",
              fontSize: "0.95rem",
              width: 30,
              height: 30,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              flexShrink: 0,
            }}
            onMouseEnter={(e) => {
              (e.currentTarget as HTMLElement).style.borderColor = "var(--border-gold)";
              (e.currentTarget as HTMLElement).style.color = "var(--gold)";
            }}
            onMouseLeave={(e) => {
              (e.currentTarget as HTMLElement).style.borderColor = "var(--border-subtle)";
              (e.currentTarget as HTMLElement).style.color = "var(--text-muted)";
            }}
          >
            {theme === "dark" ? "☀" : "☾"}
          </button>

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
                {mode === "local" ? "Mistral 7B · Ollama" : "E2E Networks · Cloud LLM"}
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
