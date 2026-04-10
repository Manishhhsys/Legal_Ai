"use client";

import { useEffect, useState } from "react";
import ModeToggle from "./components/ModeToggle";
import PresetSelector from "./components/PresetSelector";
import FileUpload from "./components/FileUpload";
import ChatWindow from "./components/ChatWindow";

export default function Home() {
  const [mode, setMode] = useState<"local" | "online">("local");
  const [selectedPreset, setSelectedPreset] = useState("base_system");
  const [caseId, setCaseId] = useState<string | null>(null);
  const [uploadedFileName, setUploadedFileName] = useState<string | null>(null);

  // Persist mode to localStorage
  useEffect(() => {
    const saved = localStorage.getItem("legalai-mode");
    if (saved === "local" || saved === "online") setMode(saved);
  }, []);

  const handleModeChange = (m: "local" | "online") => {
    setMode(m);
    localStorage.setItem("legalai-mode", m);
  };

  const handleUpload = (id: string, filename: string) => {
    setCaseId(id);
    setUploadedFileName(filename);
  };

  return (
    <div
      className="flex flex-col h-screen overflow-hidden relative"
      style={{ background: "var(--bg-void)" }}
    >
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
            style={{
              fontSize: "1.4rem",
              color: "var(--gold)",
              lineHeight: 1,
            }}
          >
            ⚖
          </span>
          <div className="flex flex-col leading-none">
            <span
              className="font-display gold-shimmer"
              style={{
                fontSize: "1rem",
                letterSpacing: "0.18em",
                fontWeight: 600,
              }}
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
          {/* Case indicator */}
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
          <FileUpload onUpload={handleUpload} mode={mode} />

          <div style={{ borderTop: "1px solid var(--border-subtle)", margin: "4px 0" }} />

          <PresetSelector selected={selectedPreset} onChange={setSelectedPreset} />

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
                {mode === "local" ? "Mistral 7B · Ollama" : "LLaMA 3.1 70B · Groq"}
              </div>
              <div>BAAI/bge-m3 · Embeddings</div>
            </div>
          </div>
        </aside>

        {/* ── Main Chat Area ─────────────────────────────────── */}
        <main className="flex-1 overflow-hidden flex flex-col">
          {caseId ? (
            <ChatWindow caseId={caseId} preset={selectedPreset} mode={mode} />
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
                  style={{
                    fontSize: "1.6rem",
                    color: "var(--text-primary)",
                    letterSpacing: "0.1em",
                  }}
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

              {/* Decorative rule */}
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
