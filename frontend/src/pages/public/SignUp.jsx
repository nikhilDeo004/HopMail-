import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import { z } from "zod";

import { authApi } from "@/api/endpoints";
import { errorMessage } from "@/api/client";
import { Button, Input } from "@/components/ui/ui";
import AuthExperience from "@/components/common/AuthExperience";
import Logo, { Wordmark } from "@/components/common/Logo";
import { emailValidationError } from "@/lib/emailValidation";
import { isValidName } from "@/lib/nameValidation";


const schema = z.object({
  name: z
    .string()
    .trim()
    .min(2, "Enter your name")
    .max(32, "Maximum 32 characters")
    .refine(isValidName, "Use letters and spaces only"),
  company_name: z
    .string()
    .trim()
    .min(2, "Enter the company name")
    .max(32, "Maximum 32 characters")
    .refine(isValidName, "Use letters and spaces only"),
  email: z
    .string()
    .trim()
    .max(250, "Email must be 250 characters or fewer")
    .refine((value) => !emailValidationError(value), "Enter a valid email"),
  password: z
    .string()
    .min(8, "At least 8 characters")
    .max(32, "Maximum 32 characters")
    .regex(/[A-Za-z]/, "Add a letter")
    .regex(/\d/, "Add a number"),
});


export default function SignUp() {
  const navigate = useNavigate();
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
      const email = values.email.trim().toLowerCase();
      await authApi.signup({ ...values, email });

      await new Promise((resolve) =>
        setTimeout(resolve, Math.max(0, 850 - (Date.now() - startedAt))),
      );

      toast.success("Account created. Check your email for the code.");
      navigate("/verify-otp", { state: { email } });
    } catch (error) {
      await new Promise((resolve) =>
        setTimeout(resolve, Math.max(0, 700 - (Date.now() - startedAt))),
      );
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthExperience wide>
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-3">
        <Link to="/" className="mb-1 flex items-center justify-center gap-2 text-lg font-semibold tracking-tight">
          <Logo className="h-9 w-9" />
          <Wordmark />
        </Link>

        <h1 className="text-center text-xl font-semibold leading-tight">
          Create your company account
        </h1>

        <p className="text-center text-xs leading-5 text-muted">
          Use your company mailbox to sign in. Passwords need 8 to 32 characters, including a letter and a number.
        </p>

        <div className="grid gap-x-4 gap-y-3 sm:grid-cols-2">
          <Input
            label={
              <>
                Your name <span className="text-red-500" aria-hidden="true">*</span>
              </>
            }
            required
            maxLength={32}
            autoComplete="name"
            {...register("name")}
            error={errors.name?.message}
          />

          <Input
            label={
              <>
                Company name <span className="text-red-500" aria-hidden="true">*</span>
              </>
            }
            required
            maxLength={32}
            autoComplete="organization"
            {...register("company_name")}
            error={errors.company_name?.message}
          />

          <Input
            label={
              <>
                Company main mail ID <span className="text-red-500" aria-hidden="true">*</span>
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
            autoComplete="new-password"
            {...register("password")}
            error={errors.password?.message}
          />
        </div>

        <div className="flex justify-center">
          <Button type="submit" loading={busy} className="w-44 py-1.5">
            Create account
          </Button>
        </div>

        <p className="text-center text-sm text-muted">
          Already have an account?{" "}
          <Link to="/signin" className="text-text underline">
            Sign in
          </Link>
        </p>
      </form>
    </AuthExperience>
  );
}
