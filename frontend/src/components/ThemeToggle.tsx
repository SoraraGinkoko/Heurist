"use client";

import { useEffect, useState } from "react";

export function ThemeToggle() {
  const [dark, setDark] = useState(false);

  useEffect(() => {
    setDark(document.documentElement.classList.contains("dark"));
  }, []);

  const toggle = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    try {
      localStorage.setItem("theme", next ? "dark" : "light");
    } catch (e) {}
  };

  return (
    <button
      onClick={toggle}
      aria-label="切换主题"
      className="flex w-full items-center justify-between rounded-md px-3 py-2 text-sm text-muted hover:bg-canvas"
    >
      <span>{dark ? "夜间模式" : "日间模式"}</span>
      <span>{dark ? "🌙" : "☀️"}</span>
    </button>
  );
}
