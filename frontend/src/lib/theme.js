import { create } from "zustand";

const THEME_KEY = "theme";
const PREFERENCE_KEY = "theme_preference";

function isNight() {
  const hour = new Date().getHours();
  return hour >= 20 || hour < 6;
}

function resolveTheme(preference, companyDefault) {
  const effective = preference === "company" ? companyDefault : preference;
  if (effective === "light" || effective === "dark") return effective;
  return isNight() ? "dark" : "light";
}

function applyTheme(theme) {
  document.documentElement.classList.toggle("dark", theme === "dark");
  document.documentElement.style.colorScheme = theme;
  localStorage.setItem(THEME_KEY, theme);
}

const initialPreference =
  localStorage.getItem(PREFERENCE_KEY) || localStorage.getItem(THEME_KEY) || "auto";
const initialCompanyDefault = "auto";
const initialTheme = resolveTheme(initialPreference, initialCompanyDefault);
applyTheme(initialTheme);

export const useTheme = create((set, get) => ({
  theme: initialTheme,
  preference: initialPreference,
  companyDefault: initialCompanyDefault,

  setPreference(preference, companyDefault = get().companyDefault) {
    const nextTheme = resolveTheme(preference, companyDefault);
    localStorage.setItem(PREFERENCE_KEY, preference);
    applyTheme(nextTheme);
    set({ theme: nextTheme, preference, companyDefault });
    return nextTheme;
  },

  setCompanyDefault(companyDefault) {
    const nextTheme = resolveTheme(get().preference, companyDefault);
    applyTheme(nextTheme);
    set({ theme: nextTheme, companyDefault });
  },

  refresh() {
    const nextTheme = resolveTheme(get().preference, get().companyDefault);
    if (nextTheme !== get().theme) {
      applyTheme(nextTheme);
      set({ theme: nextTheme });
    }
  },

  toggle() {
    const next = get().theme === "dark" ? "light" : "dark";
    get().setPreference(next);
    return next;
  },
}));

if (typeof window !== "undefined") {
  window.setInterval(() => useTheme.getState().refresh(), 60_000);
}
