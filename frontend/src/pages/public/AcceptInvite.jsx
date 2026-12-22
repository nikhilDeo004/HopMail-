import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import toast from "react-hot-toast";

import { authApi } from "@/api/endpoints";
import { errorMessage } from "@/api/client";
import { Brand } from "@/components/common/Logo";
import { Button, ErrorBox, Input, Spinner } from "@/components/ui/ui";
import { homeFor, useAuth } from "@/context/AuthContext";
import { nameValidationError } from "@/lib/nameValidation";


export default function AcceptInvite() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token");
  const { startSession } = useAuth();
  const navigate = useNavigate();

  const [name, setName] = useState("");
  const [password, setPassword] = useState("");

  const info = useQuery({
    queryKey: ["invite", token],
    queryFn: async () => (await authApi.inviteInfo(token)).data,
    retry: false,
    enabled: Boolean(token),
  });

  const submit = async (event) => {
    event.preventDefault();

    const nameError = nameValidationError(name, { maxLength: 32 });
    if (nameError) {
      toast.error(nameError);
      return;
    }

    try {
      const { data } = await authApi.acceptInvite({
        token,
        name,
        password,
      });
      navigate(homeFor(startSession(data)), { replace: true });
    } catch (error) {
      toast.error(errorMessage(error));
    }
  };

  if (!token) {
    return (
      <div className="mx-auto mt-24 max-w-sm">
        <ErrorBox error={{ message: "Invite link is missing its token." }} />
      </div>
    );
  }

  if (info.isLoading) {
    return (
      <div className="grid h-screen place-items-center">
        <Spinner />
      </div>
    );
  }

  if (info.error) {
    return (
      <div className="mx-auto mt-24 max-w-sm">
        <ErrorBox error={info.error} />
      </div>
    );
  }

  return (
    <div className="grid min-h-screen place-items-center p-4">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4">
        <Brand />
        <h1 className="text-center text-xl font-semibold">
          Join {info.data.company_name}
        </h1>

        <p className="text-center text-sm text-muted">
          You were invited as head of{" "}
          <b>{info.data.department_name}</b> ({info.data.email}).
        </p>

        <Input
          label="Your name"
          minLength={2}
          maxLength={32}
          value={name}
          onChange={(event) => setName(event.target.value)}
          error={name ? nameValidationError(name, { maxLength: 32 }) : undefined}
          required
        />

        <Input
          label="Choose a password"
          type="password"
          minLength={8}
          maxLength={32}
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          hint="Use 8 to 32 characters, including a letter and a number."
          required
        />

        <Button type="submit" className="w-full">
          Create my login
        </Button>
      </form>
    </div>
  );
}