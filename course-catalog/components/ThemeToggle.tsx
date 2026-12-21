"use client";

import { useEffect, useSyncExternalStore } from "react";

const storageKey = "course-catalog-theme";
const themeEvent = "course-catalog-theme-change";

function subscribe(onChange: () => void) {
  window.addEventListener(themeEvent, onChange);
  window.addEventListener("storage", onChange);
  return () => {
    window.removeEventListener(themeEvent, onChange);
    window.removeEventListener("storage", onChange);
  };
}

function getSnapshot() {
  return document.documentElement.classList.contains("dark");
}

function getServerSnapshot() {
  return false;
}

export function ThemeToggle() {
  const dark = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);

  useEffect(() => {
    const enabled = window.localStorage.getItem(storageKey) === "dark";
    document.documentElement.classList.toggle("dark", enabled);
    window.dispatchEvent(new Event(themeEvent));
  }, []);

  function toggle() {
    const next = !dark;
    document.documentElement.classList.toggle("dark", next);
    window.localStorage.setItem(storageKey, next ? "dark" : "light");
    window.dispatchEvent(new Event(themeEvent));
  }

  return <button type="button" onClick={toggle} aria-label={dark ? "Включить светлую тему" : "Включить тёмную тему"} aria-pressed={dark} className="inline-flex items-center gap-1 rounded-md border border-zinc-200 px-2 py-1 text-xs font-semibold text-zinc-600 transition-colors hover:border-red-200 hover:text-red-700 focus-visible:outline-2 focus-visible:outline-red-600">
    <span aria-hidden="true">{dark ? "☀" : "☾"}</span><span className="hidden sm:inline">{dark ? "Светлая" : "Тёмная"}</span>
  </button>;
}
