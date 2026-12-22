import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import toast from "react-hot-toast";

import { authApi } from "@/api/endpoints";
import { errorMessage } from "@/api/client";
import { Brand } from "@/components/common/Logo";
import { Button, Input } from "@/components/ui/ui";
import { emailValidationError } from "@/lib/emailValidation";


export default function VerifyOtp() {
  const location = useLocation();
  const navigate = useNavigate();

  const [email, setEmail] = useState(location.state?.email || "");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);

  const verify = async (event) => {
    event.preventDefault();
    setBusy(true);

    try {
      await authApi.verifyOtp({
        email: email.trim().toLowerCase(),
        code,
      });
      toast.success("Email verified. Please sign in.");
      navigate("/signin");
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  const resend = async () => {
    const validationError = emailValidationError(email);
    if (validationError) {
      toast.error(validationError);
      return;
    }

    try {
      await authApi.resendOtp({ email: email.trim().toLowerCase() });
      toast.success("A new code was sent.");
    } catch (error) {
      toast.error(errorMessage(error));
    }
  };

  return (
    <div className="grid min-h-screen place-items-center p-4">
      <form onSubmit={verify} className="w-full max-w-sm space-y-4">
        <Brand />
        <h1 className="text-center text-xl font-semibold">
          Verify your email
        </h1>

        <p className="text-center text-sm text-muted">
          Enter the 6-digit code we sent. In development, the code is printed
          in the Uvicorn terminal.
        </p>

        <Input
          label="Email"
          type="email"
          required
          maxLength={250}
          autoComplete="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          error={email ? emailValidationError(email) : undefined}
        />

        <Input
          label="6-digit code"
          inputMode="numeric"
          maxLength={6}
          value={code}
          onChange={(event) =>
            setCode(event.target.value.replace(/\D/g, ""))
          }
          className="text-center text-lg tracking-[0.5em]"
        />

        <Button
          type="submit"
          loading={busy}
          disabled={code.length !== 6}
          className="w-full"
        >
          Verify
        </Button>

        <div className="flex justify-between text-sm text-muted">
          <button
            type="button"
            onClick={resend}
            className="hover:text-text"
          >
            Resend code
          </button>
          <Link to="/signin" className="hover:text-text">
            Back to sign in
          </Link>
        </div>
      </form>
    </div>
  );
}