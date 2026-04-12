"use client";

import { useRef, useState } from "react";
import { v4 as uuidv4 } from "uuid";

type UploadState = "idle" | "dragging" | "uploading" | "processing" | "success" | "error";

interface FileUploadProps {
  onUpload: (caseId: string, filename: string) => void;
  mode: string;
  /** When provided, additional files are added to this case instead of creating a new one */
  activeCaseId?: string | null;
}

export default function FileUpload({ onUpload, mode, activeCaseId }: FileUploadProps) {
  const [uploadState, setUploadState] = useState<UploadState>("idle");
  const [filename, setFilename] = useState<string | null>(null);
  const [addingFile, setAddingFile] = useState(false);
  const [progress, setProgress] = useState(0);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const addInputRef = useRef<HTMLInputElement>(null);

  const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

  const MAX_SIZE_MB = 50;

  const handleFile = async (file: File, overrideCaseId?: string) => {
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setErrorMsg("Only PDF files are accepted.");
      setUploadState("error");
      return;
    }
    if (file.size === 0) {
      setErrorMsg("The file is empty. Please select a valid PDF.");
      setUploadState("error");
      return;
    }
    if (file.size > MAX_SIZE_MB * 1024 * 1024) {
      setErrorMsg(`File too large (${Math.round(file.size / (1024 * 1024))} MB). Maximum is ${MAX_SIZE_MB} MB.`);
      setUploadState("error");
      return;
    }

    setFilename(file.name);
    setErrorMsg(null);
    setUploadState("uploading");
    setProgress(20);

    // Use existing case_id when adding a second file, otherwise generate new
    const caseId = overrideCaseId ?? uuidv4();
    const formData = new FormData();
    formData.append("file", file);
    formData.append("case_id", caseId);
    formData.append("mode", mode);

    try {
      setProgress(40);
      const res = await fetch(`${API_URL}/api/ingest`, {
        method: "POST",
        body: formData,
      });

      setProgress(80);
      setUploadState("processing");

      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Upload failed (${res.status})`);
      }

      const data = await res.json();
      setProgress(100);
      setUploadState("success");
      onUpload(data.case_id, file.name);
    } catch (e: unknown) {
      setErrorMsg(e instanceof Error ? e.message : "Upload failed. Try again.");
      setUploadState("error");
    }
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setUploadState("idle");
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  };

  const onInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) handleFile(file);
  };

  const onAddFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file && activeCaseId) {
      setAddingFile(true);
      handleFile(file, activeCaseId).finally(() => setAddingFile(false));
    }
    if (addInputRef.current) addInputRef.current.value = "";
  };

  const reset = () => {
    setUploadState("idle");
    setFilename(null);
    setProgress(0);
    setErrorMsg(null);
    if (inputRef.current) inputRef.current.value = "";
  };

  return (
    <div className="flex flex-col gap-2">
      <div className="divider mb-1">
        <span>Case File</span>
      </div>

      <input
        ref={inputRef}
        type="file"
        accept=".pdf"
        className="hidden"
        onChange={onInputChange}
      />

      {/* Drop zone */}
      {uploadState !== "success" ? (
        <div
          onClick={() => uploadState === "idle" && inputRef.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setUploadState("dragging"); }}
          onDragLeave={() => setUploadState("idle")}
          onDrop={onDrop}
          className="relative transition-all duration-200"
          style={{
            border: `1px dashed ${
              uploadState === "dragging"
                ? "var(--gold-bright)"
                : uploadState === "error"
                ? "#7a2020"
                : "var(--border-default)"
            }`,
            background:
              uploadState === "dragging"
                ? "var(--gold-glow)"
                : uploadState === "error"
                ? "rgba(122,32,32,0.08)"
                : "var(--bg-surface)",
            borderRadius: 2,
            padding: "18px 12px",
            cursor: uploadState === "idle" ? "pointer" : "default",
            textAlign: "center",
          }}
        >
          {/* Uploading / processing state */}
          {(uploadState === "uploading" || uploadState === "processing") && (
            <div className="flex flex-col items-center gap-3">
              <div
                className="font-display text-sm"
                style={{ color: "var(--gold)", letterSpacing: "0.1em" }}
              >
                {uploadState === "uploading" ? "Uploading" : "Processing"}
              </div>
              {filename && (
                <div className="font-mono text-xs" style={{ color: "var(--text-muted)" }}>
                  {filename}
                </div>
              )}
              {/* Progress bar */}
              <div
                className="w-full rounded-full overflow-hidden"
                style={{ height: 2, background: "var(--border-subtle)" }}
              >
                <div
                  className="h-full rounded-full transition-all duration-500"
                  style={{
                    width: `${progress}%`,
                    background: "linear-gradient(90deg, var(--gold-dim), var(--gold-bright))",
                  }}
                />
              </div>
              <div className="thinking-dots flex items-center gap-1">
                <span /><span /><span />
              </div>
            </div>
          )}

          {/* Idle state */}
          {uploadState === "idle" && (
            <div className="flex flex-col items-center gap-2">
              <div
                className="font-display text-3xl"
                style={{ color: "var(--text-muted)", lineHeight: 1 }}
              >
                ⊕
              </div>
              <div className="font-body text-sm" style={{ color: "var(--text-secondary)" }}>
                Drop PDF or{" "}
                <span style={{ color: "var(--gold)", textDecoration: "underline" }}>
                  click to browse
                </span>
              </div>
              <div className="font-mono text-xs" style={{ color: "var(--text-muted)", fontSize: "0.65rem", letterSpacing: "0.1em" }}>
                FIR · BAIL APPLICATION · CHARGE SHEET · CONTRACT
              </div>
            </div>
          )}

          {/* Dragging state */}
          {uploadState === "dragging" && (
            <div className="flex flex-col items-center gap-2">
              <div className="font-display text-2xl" style={{ color: "var(--gold-bright)", lineHeight: 1 }}>
                ↓
              </div>
              <div className="font-body text-sm" style={{ color: "var(--gold)" }}>
                Drop to upload
              </div>
            </div>
          )}

          {/* Error state */}
          {uploadState === "error" && (
            <div className="flex flex-col items-center gap-2">
              <div className="font-display text-xl" style={{ color: "#c05050", lineHeight: 1 }}>✕</div>
              <div className="font-body text-sm" style={{ color: "#c05050" }}>{errorMsg}</div>
              <button
                onClick={(e) => { e.stopPropagation(); reset(); }}
                className="font-mono text-xs"
                style={{
                  color: "var(--gold)",
                  textDecoration: "underline",
                  background: "none",
                  border: "none",
                  cursor: "pointer",
                }}
              >
                Try again
              </button>
            </div>
          )}
        </div>
      ) : (
        /* Success state */
        <div
          className="animate-slide-up flex flex-col gap-2"
          style={{
            background: "rgba(30,58,42,0.5)",
            border: "1px solid var(--casedoc-border)",
            borderRadius: 2,
            padding: "12px 14px",
          }}
        >
          <div className="flex items-start justify-between gap-2">
            <div className="flex flex-col gap-1 min-w-0">
              <div className="flex items-center gap-2">
                <span style={{ color: "var(--casedoc-text)", fontSize: "0.9rem" }}>✓</span>
                <span
                  className="font-display text-sm"
                  style={{ color: "var(--casedoc-text)", letterSpacing: "0.04em" }}
                >
                  Case Loaded
                </span>
              </div>
              <span
                className="font-mono text-xs truncate block"
                style={{ color: "var(--text-muted)", maxWidth: "100%", fontSize: "0.7rem" }}
              >
                {filename}
              </span>
            </div>
            <button
              onClick={reset}
              className="font-mono text-xs shrink-0"
              style={{
                color: "var(--text-muted)",
                background: "none",
                border: "none",
                cursor: "pointer",
                paddingTop: 2,
              }}
              title="Remove and upload new file"
            >
              ✕
            </button>
          </div>

          {/* Add another file to same case */}
          <input
            ref={addInputRef}
            type="file"
            accept=".pdf"
            className="hidden"
            onChange={onAddFileChange}
          />
          <button
            onClick={() => addInputRef.current?.click()}
            disabled={addingFile}
            className="font-mono text-xs w-full transition-colors"
            style={{
              background: "none",
              border: "1px dashed var(--casedoc-border)",
              borderRadius: 2,
              padding: "5px 0",
              cursor: addingFile ? "wait" : "pointer",
              color: addingFile ? "var(--text-muted)" : "var(--casedoc-text)",
              letterSpacing: "0.07em",
              opacity: addingFile ? 0.6 : 1,
            }}
            title="Add a second PDF to the same case (e.g. FIR + charge sheet)"
          >
            {addingFile ? "Adding…" : "+ Add another file"}
          </button>
        </div>
      )}
    </div>
  );
}
