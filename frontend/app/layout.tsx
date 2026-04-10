import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Legal Codex AI — Indian Legal Research",
  description: "AI-powered Indian legal research for lawyers. Grounded in IPC, CrPC, Constitution, and Supreme Court judgments.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
      </head>
      <body className="min-h-screen overflow-hidden" style={{ background: "var(--bg-void)" }}>
        {children}
      </body>
    </html>
  );
}
