"use client";

import React, { createContext, useContext, useEffect, useState } from "react";

export type UiThemeId = "aurora" | "amethyst" | "solaris" | "daylight" | "cyber";

export interface UiThemeMeta {
  id: UiThemeId;
  name: string;
  description: string;
  isLight?: boolean;
  swatches: [string, string, string];
  starColors: string[];
  nebulaColors: [string, string, string];
  radialTop: string;
  radialMid: string;
  radialEdge: string;
  gridColor: string;
}

export const UI_THEMES: Record<UiThemeId, UiThemeMeta> = {
  aurora: {
    id: "aurora",
    name: "Emerald Aurora",
    description: "Deep forest obsidian with luminous emerald & gold",
    swatches: ["#041210", "#10b981", "#f59e0b"],
    starColors: ["#ffffff", "#d1fae5", "#99f6e4", "#fef3c7", "#34d399"],
    nebulaColors: [
      "rgba(16, 185, 129, 0.06)",
      "rgba(20, 184, 166, 0.05)",
      "rgba(245, 158, 11, 0.035)",
    ],
    radialTop: "rgba(16, 185, 129, 0.18)",
    radialMid: "rgba(4, 18, 16, 0.78)",
    radialEdge: "#041210",
    gridColor: "rgba(16, 185, 129, 0.045)",
  },
  amethyst: {
    id: "amethyst",
    name: "Royal Amethyst",
    description: "Velvet midnight plum with violet & cyan glow",
    swatches: ["#0c0716", "#a855f7", "#22d3ee"],
    starColors: ["#ffffff", "#f3e8ff", "#e0f2fe", "#fbcfe8", "#c084fc"],
    nebulaColors: [
      "rgba(168, 85, 247, 0.065)",
      "rgba(236, 72, 153, 0.045)",
      "rgba(34, 211, 238, 0.04)",
    ],
    radialTop: "rgba(168, 85, 247, 0.2)",
    radialMid: "rgba(12, 7, 22, 0.78)",
    radialEdge: "#0c0716",
    gridColor: "rgba(168, 85, 247, 0.045)",
  },
  solaris: {
    id: "solaris",
    name: "Solaris Amber",
    description: "Warm volcanic slate with amber & coral highlights",
    swatches: ["#120d08", "#f59e0b", "#fb7185"],
    starColors: ["#ffffff", "#fef3c7", "#ffedd5", "#fecdd3", "#fbbf24"],
    nebulaColors: [
      "rgba(245, 158, 11, 0.06)",
      "rgba(249, 115, 22, 0.045)",
      "rgba(251, 113, 133, 0.035)",
    ],
    radialTop: "rgba(245, 158, 11, 0.18)",
    radialMid: "rgba(18, 13, 8, 0.8)",
    radialEdge: "#120d08",
    gridColor: "rgba(245, 158, 11, 0.04)",
  },
  daylight: {
    id: "daylight",
    name: "Academic Daylight",
    description: "Crisp light editorial canvas with indigo & emerald",
    isLight: true,
    swatches: ["#f4f7fb", "#2563eb", "#059669"],
    starColors: ["#3b82f6", "#059669", "#6366f1", "#0ea5e9", "#94a3b8"],
    nebulaColors: [
      "rgba(37, 99, 235, 0.06)",
      "rgba(5, 150, 105, 0.05)",
      "rgba(99, 102, 241, 0.04)",
    ],
    radialTop: "rgba(59, 130, 246, 0.12)",
    radialMid: "rgba(244, 247, 251, 0.86)",
    radialEdge: "#f4f7fb",
    gridColor: "rgba(15, 23, 42, 0.04)",
  },
  cyber: {
    id: "cyber",
    name: "Cyber Obsidian",
    description: "Original deep space slate with electric sky blue",
    swatches: ["#080c15", "#38bdf8", "#818cf8"],
    starColors: ["#ffffff", "#e0f2fe", "#ede9fe", "#fef3c7", "#38bdf8"],
    nebulaColors: [
      "rgba(56, 189, 248, 0.045)",
      "rgba(168, 85, 247, 0.04)",
      "rgba(245, 158, 11, 0.03)",
    ],
    radialTop: "rgba(14, 165, 233, 0.16)",
    radialMid: "rgba(6, 9, 19, 0.75)",
    radialEdge: "#060913",
    gridColor: "rgba(56, 189, 248, 0.035)",
  },
};

const STORAGE_KEY = "amypo-ui-theme";
const DEFAULT_THEME: UiThemeId = "daylight";

interface ThemeContextValue {
  theme: UiThemeId;
  themeMeta: UiThemeMeta;
  setTheme: (id: UiThemeId) => void;
  themes: UiThemeMeta[];
}

const ThemeContext = createContext<ThemeContextValue>({
  theme: DEFAULT_THEME,
  themeMeta: UI_THEMES[DEFAULT_THEME],
  setTheme: () => {},
  themes: Object.values(UI_THEMES),
});

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setThemeState] = useState<UiThemeId>(DEFAULT_THEME);

  useEffect(() => {
    const saved = window.localStorage.getItem(STORAGE_KEY) as UiThemeId | null;
    const initial = saved && UI_THEMES[saved] ? saved : DEFAULT_THEME;
    document.documentElement.dataset.theme = initial;
    document.documentElement.classList.toggle("dark", !UI_THEMES[initial].isLight);
    if (initial !== DEFAULT_THEME) {
      const timer = window.setTimeout(() => setThemeState(initial), 0);
      return () => window.clearTimeout(timer);
    }
  }, []);

  const setTheme = (id: UiThemeId) => {
    setThemeState(id);
    window.localStorage.setItem(STORAGE_KEY, id);
    document.documentElement.dataset.theme = id;
    document.documentElement.classList.toggle("dark", !UI_THEMES[id].isLight);
  };

  return (
    <ThemeContext.Provider
      value={{
        theme,
        themeMeta: UI_THEMES[theme],
        setTheme,
        themes: Object.values(UI_THEMES),
      }}
    >
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  return useContext(ThemeContext);
}
