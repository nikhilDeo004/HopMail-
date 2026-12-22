import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import toast from "react-hot-toast";

import { authApi } from "@/api/endpoints";
import { errorMessage } from "@/api/client";
import { Brand } from "@/components/common/Logo";
import { Button, Input } from "@/components/ui/ui";
import { emailValidationError } from "@/lib/emailValidation";


function Shell({ title, children }) {
  return (
    <div className="grid min-h-screen place-items-center p-4">
      <div className="w-full max-w-sm space-y-4">
        <Brand />
        <h1 className="text-center text-xl font-semibold">{title}</h1>
        {children}
      </div>
    </div>
  );
}


export function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);

  const submit = async (event) => {
    event.preventDefault();

    try {
      await authApi.forgot({ email: email.trim().toLowerCase() });
      setSent(true);
    } catch (error) {
      toast.error(errorMessage(error));
    }
  };

  return (
    <Shell title="Forgot password">
      {sent ? (
        <p className="text-center text-sm text-muted">
          If this email exists, a reset link was sent. Check your inbox or the
          Uvicorn terminal during development.
        </p>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          <Input
            label="Email"
            type="email"
            maxLength={250}
            autoComplete="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            required
            error={email ? emailValidationError(email) : undefined}
          />
          <Button type="submit" className="w-full">
            Send reset link
          </Button>
        </form>
      )}

      <p className="text-center text-sm">
        <Link to="/signin" className="text-muted hover:text-text">
          Back to sign in
        </Link>
      </p>
    </Shell>
  );
}


export function ResetPassword() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [password, setPassword] = useState("");

  const submit = async (event) => {
    event.preventDefault();

    try {
      await authApi.reset({
        token: params.get("token"),
        new_password: password,
      });
      toast.success("Password changed.");
      navigate("/signin");
    } catch (error) {
      toast.error(errorMessage(error));
    }
  };

  return (
    <Shell title="Choose a new password">
      <form onSubmit={submit} className="space-y-4">
        <Input
          label="New password"
          type="password"
          minLength={8}
          maxLength={32}
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          hint="Use 8 to 32 characters, including a letter and a number."
          required
        />
        <Button type="submit" className="w-full">
          Change password
        </Button>
      </form>
    </Shell>
  );
}