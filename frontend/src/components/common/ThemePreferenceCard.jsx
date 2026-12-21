import { useEffect, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import toast from "react-hot-toast";

import { authApi } from "@/api/endpoints";
import { useAuth } from "@/context/AuthContext";
import { Select } from "@/components/ui/ui";

export default function ThemePreferenceCard() {
  const { user, refreshUser } = useAuth();
  const [preference, setPreference] = useState(user?.theme_preference || "company");

  useEffect(() => {
    setPreference(user?.theme_preference || "company");
  }, [user?.theme_preference]);

  const saveMutation = useMutation({
    mutationFn: (value) => authApi.saveThemePreference({ preference: value }),
    onSuccess: async () => {
      await refreshUser();
      toast.success("Appearance preference saved");
    },
    onError: (error) => {
      setPreference(user?.theme_preference || "company");
      toast.error(error.response?.data?.detail || "Could not save appearance preference");
    },
  });

  return (
    <section className="rounded-xl border border-border bg-bg p-5">
      <div className="mb-3">
        <h2 className="font-medium">Appearance</h2>
        <p className="mt-1 text-sm text-muted">
          Choose your default theme. Automatic mode is light from 6:00 AM to 7:59 PM and dark from 8:00 PM to 5:59 AM.
        </p>
      </div>
      <div className="max-w-sm">
        <Select
          label="Default theme"
          value={preference}
          disabled={saveMutation.isPending}
          onChange={(event) => {
            const next = event.target.value;
            setPreference(next);
            saveMutation.mutate(next);
          }}
        >
          <option value="company">Use HopMail company default</option>
          <option value="auto">Automatic day/night</option>
          <option value="light">Always light</option>
          <option value="dark">Always dark</option>
        </Select>
      </div>
    </section>
  );
}
