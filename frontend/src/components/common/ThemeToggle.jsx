import { Moon, Sun } from "lucide-react";
import toast from "react-hot-toast";

import { errorMessage } from "@/api/client";
import { authApi } from "@/api/endpoints";
import { useTheme } from "@/lib/theme";

export default function ThemeToggle({ persistForAccount = false, className = "" }) {
  const { theme, toggle } = useTheme();

  async function handleToggle() {
    const preference = toggle();
    if (!persistForAccount) return;

    try {
      await authApi.saveThemePreference({ preference });
    } catch (error) {
      toast.error(errorMessage(error, "Could not save your theme preference"));
    }
  }

  const nextTheme = theme === "dark" ? "light" : "dark";
  const Icon = theme === "dark" ? Moon : Sun;

  return (
    <button
      type="button"
      onClick={handleToggle}
      className={`rounded-md p-2 transition hover:bg-surface focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand ${className}`}
      aria-label={`Switch to ${nextTheme} mode`}
      title={`${theme === "dark" ? "Dark" : "Light"} mode · switch to ${nextTheme}`}
    >
      <Icon className="h-4 w-4" aria-hidden="true" />
    </button>
  );
}
