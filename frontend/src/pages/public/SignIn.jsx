import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useLocation, useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import { z } from "zod";

import { errorMessage } from "@/api/client";
import { Button, Input } from "@/components/ui/ui";
import AuthExperience from "@/components/common/AuthExperience";
import { homeFor, useAuth } from "@/context/AuthContext";
import Logo, { Wordmark } from "@/components/common/Logo";
import { emailValidationError } from "@/lib/emailValidation";


const schema = z.object({
  email: z
    .string()
    .trim()
    .max(250, "Email must be 250 characters or fewer")
    .refine((value) => !emailValidationError(value), "Enter a valid email"),
  password: z
    .string()
    .min(1, "Enter your password")
    .max(32, "Maximum 32 characters"),
});


export default function SignIn() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [busy, setBusy] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm({ resolver: zodResolver(schema), mode: "onChange" });

  const onSubmit = async (values) => {
    const startedAt = Date.now();
    setBusy(true);

    try {
      const user = await login(
        values.email.trim().toLowerCase(),
        values.password,
      );
      await new Promise((resolve) =>
        setTimeout(resolve, Math.max(0, 850 - (Date.now() - startedAt))),
      );
      navigate(location.state?.from || homeFor(user), { replace: true });
    } catch (error) {
      await new Promise((resolve) =>
        setTimeout(resolve, Math.max(0, 700 - (Date.now() - startedAt))),
      );
      const message = errorMessage(error);
      toast.error(message);

      if (message.includes("verify your email")) {
        navigate("/verify-otp", {
          state: { email: values.email },
        });
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthExperience>
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
        <Link to="/" className="relative -top-2 mb-0 flex items-center justify-center gap-2 text-lg font-semibold tracking-tight">
          <Logo className="h-9 w-9" />
          <Wordmark />
        </Link>

        <div
          className="mx-auto w-3/4 border-t border-dotted border-border/80"
          aria-hidden="true"
        />

        <h1 className="text-center text-xl font-semibold">Sign in</h1>

        <Input
          label={
            <>
              Email <span className="text-red-500" aria-hidden="true">*</span>
            </>
          }
          type="email"
          required
          maxLength={250}
          autoComplete="email"
          {...register("email")}
          error={errors.email?.message}
        />

        <Input
          label={
            <>
              Password <span className="text-red-500" aria-hidden="true">*</span>
            </>
          }
          type="password"
          required
          maxLength={32}
          autoComplete="current-password"
          {...register("password")}
          error={errors.password?.message}
        />

        <div className="flex justify-center">
          <Button type="submit" loading={busy} className="w-44 py-1.5">
            Sign in
          </Button>
        </div>

        <div className="flex justify-between text-sm text-muted">
          <Link to="/forgot-password" className="hover:text-text">
            Forgot password?
          </Link>
          <Link to="/signup" className="hover:text-text">
            Create account
          </Link>
        </div>
      </form>
    </AuthExperience>
  );
}
