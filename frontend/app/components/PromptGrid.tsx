"use client";

import { useState } from "react";
import { LEGAL_PROMPTS, PROMPT_CATEGORIES, type LegalPrompt } from "../lib/legalPrompts";

interface PromptGridProps {
  caseId: string | null;
  onSelect: (prompt: LegalPrompt) => void;
}

export default function PromptGrid({ caseId, onSelect }: PromptGridProps) {
  const [hoveredId, setHoveredId] = useState<string | null>(null);

  const locked = !caseId;

  return (
    <div className="flex flex-col gap-6 w-full max-w-4xl mx-auto px-2 py-4">
      {/* Header */}
      <div className="flex flex-col items-center gap-2 text-center">
        <div
          className="font-display"
          style={{ fontSize: "1.4rem", color: "var(--color-heading)", letterSpacing: "0.12em" }}
        >
          ⚖ Legal Analysis
        </div>
        <p
          className="font-body"
          style={{
            color: locked ? "var(--text-muted)" : "var(--text-secondary)",
            fontSize: "0.95rem",
            maxWidth: 480,
            lineHeight: 1.5,
          }}
        >
          {locked
            ? "Upload a case file to unlock these prompts"
            : "Select an analysis below — or type your own question in the input box"}
        </p>
      </div>

      {/* Category sections */}
      {PROMPT_CATEGORIES.map((category) => {
        const prompts = LEGAL_PROMPTS.filter((p) => p.category === category);
        if (prompts.length === 0) return null;

        return (
          <div key={category} className="flex flex-col gap-2">
            {/* Category divider */}
            <div
              className="flex items-center gap-3"
              style={{ opacity: locked ? 0.4 : 1 }}
            >
              <div
                style={{
                  height: 1,
                  flex: 1,
                  background: "var(--border-subtle)",
                }}
              />
              <span
                className="font-mono uppercase tracking-widest"
                style={{
                  fontSize: "0.6rem",
                  color: "var(--color-label)",
                  letterSpacing: "0.18em",
                  whiteSpace: "nowrap",
                }}
              >
                {category}
              </span>
              <div
                style={{
                  height: 1,
                  flex: 1,
                  background: "var(--border-subtle)",
                }}
              />
            </div>

            {/* Cards grid */}
            <div
              className="grid gap-2"
              style={{
                gridTemplateColumns: "repeat(auto-fill, minmax(200px, 1fr))",
              }}
            >
              {prompts.map((prompt) => {
                const isHovered = hoveredId === prompt.id;

                return (
                  <button
                    key={prompt.id}
                    onClick={() => !locked && onSelect(prompt)}
                    onMouseEnter={() => !locked && setHoveredId(prompt.id)}
                    onMouseLeave={() => setHoveredId(null)}
                    disabled={locked}
                    className="flex flex-col items-start gap-1.5 text-left transition-all duration-150"
                    style={{
                      background: isHovered
                        ? "var(--gold-glow)"
                        : "var(--bg-surface)",
                      border: `1px solid ${
                        isHovered ? "var(--border-gold)" : "var(--border-subtle)"
                      }`,
                      borderRadius: 2,
                      padding: "11px 13px",
                      cursor: locked ? "not-allowed" : "pointer",
                      opacity: locked ? 0.35 : 1,
                      transform: isHovered ? "translateY(-1px)" : "none",
                      boxShadow: isHovered
                        ? "0 4px 16px rgba(197,160,90,0.08)"
                        : "none",
                    }}
                  >
                    {/* Icon + label row */}
                    <div className="flex items-center gap-2 w-full">
                      <span style={{ fontSize: "0.95rem", lineHeight: 1 }}>
                        {prompt.icon}
                      </span>
                      <span
                        className="font-display truncate"
                        style={{
                          fontSize: "0.82rem",
                          color: isHovered
                            ? "var(--gold-bright)"
                            : "var(--text-primary)",
                          letterSpacing: "0.04em",
                          lineHeight: 1.2,
                        }}
                      >
                        {prompt.label}
                      </span>
                    </div>

                    {/* Description */}
                    <span
                      className="font-mono"
                      style={{
                        fontSize: "0.63rem",
                        color: "var(--text-muted)",
                        lineHeight: 1.4,
                        letterSpacing: "0.02em",
                      }}
                    >
                      {prompt.description}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        );
      })}

      {/* Hint */}
      {!locked && (
        <div
          className="text-center font-mono"
          style={{
            fontSize: "0.6rem",
            color: "var(--text-muted)",
            letterSpacing: "0.12em",
            opacity: 0.5,
          }}
        >
          ── OR TYPE A CUSTOM QUESTION IN THE INPUT BELOW ──
        </div>
      )}
    </div>
  );
}
