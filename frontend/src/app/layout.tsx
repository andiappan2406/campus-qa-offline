import type { Metadata } from "next";
import "./globals.css";
import { ThemeProvider } from "@/lib/themeContext";

const faviconSvg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64"><defs><linearGradient id="s" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#0B132B"/><stop offset="50%" stop-color="#1C2541"/><stop offset="100%" stop-color="#0F172A"/></linearGradient><linearGradient id="g" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#FDE68A"/><stop offset="45%" stop-color="#F59E0B"/><stop offset="100%" stop-color="#D97706"/></linearGradient><linearGradient id="p" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#38BDF8"/><stop offset="100%" stop-color="#818CF8"/></linearGradient></defs><path d="M32 4 L56 16 V38 C56 50 32 60 32 60 C32 60 8 50 8 38 V16 Z" fill="url(#s)" stroke="url(#g)" stroke-width="2.5" stroke-linejoin="round"/><path d="M32 9 L51 19 V36 C51 45.5 32 54 32 54 C32 54 13 45.5 13 36 V19 Z" fill="none" stroke="rgba(245,158,11,0.3)" stroke-width="1.2"/><path d="M32 17 L44 24 L32 31 L20 24 Z" fill="url(#g)"/><path d="M24 27 V33.5 C24 35.8 27.5 37.8 32 37.8 C36.5 37.8 40 35.8 40 33.5 V27" fill="none" stroke="url(#g)" stroke-width="2" stroke-linecap="round"/><circle cx="32" cy="45" r="3.2" fill="url(#p)"/><circle cx="23" cy="42" r="2" fill="url(#g)"/><circle cx="41" cy="42" r="2" fill="url(#g)"/><line x1="23" y1="42" x2="32" y2="45" stroke="url(#g)" stroke-width="1.2" stroke-opacity="0.8"/><line x1="41" y1="42" x2="32" y2="45" stroke="url(#g)" stroke-width="1.2" stroke-opacity="0.8"/><line x1="32" y1="37.8" x2="32" y2="42" stroke="url(#p)" stroke-width="1.4" stroke-dasharray="1 1.5"/></svg>`;
const faviconDataUri = `data:image/svg+xml,${encodeURIComponent(faviconSvg)}`;

export const metadata: Metadata = {
  title: "Amypo Q&A | Multi-Route Institutional Intelligence & Verification",
  description:
    "Next.js + Tailwind modern chat interface for institutional Q&A with live confidence badges, source citations, routing traces (Cache/SQL/Vector/LLM), Web Speech input, and student and staff sign-in. Grafted by darkplasma.",
  icons: {
    icon: [
      { url: faviconDataUri, type: "image/svg+xml" },
      { url: "/icon.svg", type: "image/svg+xml" },
    ],
    shortcut: faviconDataUri,
    apple: faviconDataUri,
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="en"
      data-theme="daylight"
      className="h-full antialiased"
    >
      <body className="min-h-full bg-[var(--background)] text-[var(--foreground)] antialiased selection:bg-blue-500/20 selection:text-blue-950">
        <ThemeProvider>{children}</ThemeProvider>
      </body>
    </html>
  );
}
