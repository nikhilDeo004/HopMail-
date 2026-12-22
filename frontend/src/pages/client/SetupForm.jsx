import { useQuery } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import toast from "react-hot-toast";

import { errorMessage } from "@/api/client";
import { clientApi, profileApi } from "@/api/endpoints";
import ProfileForm from "@/components/profile/ProfileForm";
import { HopMark } from "@/components/common/Logo";
import { WatchButton } from "@/components/common/VideoPlayer";
import { Button, Card, Input, Spinner, Textarea } from "@/components/ui/ui";
import { useAuth } from "@/context/AuthContext";
import { emailValidationError, isValidEmail } from "@/lib/emailValidation";
import { isValidName, nameValidationError } from "@/lib/nameValidation";
import {
  keepWithinRoutingKeywordLimit,
  MAX_ROUTING_KEYWORDS,
  routingKeywordCount,
  splitRoutingKeywords,
} from "@/lib/routingKeywords";
import { VIDEOS } from "@/lib/videos";


const STEPS = ["Mailbox", "Departments", "Classification", "Review"];
const EMPTY_DEPT = { name: "", description: "", dept_mail: "", routing_keywords_text: "" };


export default function SetupForm() {
  const navigate = useNavigate();
  const { user, refreshUser } = useAuth();
  const [params, setParams] = useSearchParams();

  const [step, setStep] = useState(0);
  const [justConnected, setJustConnected] = useState(false);
  const [general, setGeneral] = useState("");
  const [departments, setDepartments] = useState([{ ...EMPTY_DEPT }]);
  const [touchedEmails, setTouchedEmails] = useState({});
  const [profile, setProfile] = useState(null);
  const [agree, setAgree] = useState(false);
  const [busy, setBusy] = useState(false);

  const client = useQuery({
    queryKey: ["client-me"],
    queryFn: async () => (await clientApi.me()).data,
  });

  const defaults = useQuery({
    queryKey: ["profile-default"],
    queryFn: async () => (await profileApi.defaults()).data,
  });

  const refetchClient = client.refetch;

  // Google returns here during setup with ?gmail=connected or ?gmail=error.
  // Show the result once, then remove the parameter so it is not repeated.
  useEffect(() => {
    const result = params.get("gmail");
    if (!result) return;

    if (result === "connected") {
      toast.success("Gmail connected");
      setJustConnected(true);
      refetchClient();
    } else {
      toast.error(
        "Google connection did not complete. Check the OAuth setup and try again.",
      );
    }

    const next = new URLSearchParams(params);
    next.delete("gmail");
    setParams(next, { replace: true });
  }, [params, setParams, refetchClient]);

  // The mark hops along the step bar each time the step changes.
  const [hopping, setHopping] = useState(false);
  useEffect(() => {
    setHopping(true);
    const timer = setTimeout(() => setHopping(false), 650);
    return () => clearTimeout(timer);
  }, [step]);

  if (client.isLoading || defaults.isLoading) {
    return (
      <div className="grid h-screen place-items-center">
        <Spinner />
      </div>
    );
  }

  if (client.error || defaults.error) {
    const error = client.error || defaults.error;
    return (
      <div className="mx-auto max-w-3xl p-6 text-sm text-red-500">
        {errorMessage(error)}
      </div>
    );
  }

  const connectGmail = async () => {
    try {
      const { data } = await clientApi.googleStart();
      const authorizationUrl = data.authorization_url || data.url;

      if (!authorizationUrl) {
        toast.error("The server did not return a Google authorization URL");
        return;
      }

      window.location.assign(authorizationUrl);
    } catch (error) {
      toast.error(errorMessage(error, "Could not start Google connection"));
    }
  };

  const setDepartment = (index, key, value) => {
    setDepartments((current) =>
      current.map((department, currentIndex) =>
        currentIndex === index
          ? { ...department, [key]: value }
          : department,
      ),
    );
  };

  const departmentsValid =
    departments.length > 0 &&
    departments.every(
      (department) =>
        isValidName(department.name, { maxLength: 32 }) &&
        isValidEmail(department.dept_mail, { maxLength: 250 }),
    );

  const generalValid = isValidEmail(general, { maxLength: 250 });

  const send = async () => {
    setBusy(true);

    try {
      await clientApi.setup({
        general_mail: general,
        mail_provider: "gmail_oauth",
        departments: departments.map((department) => ({
          id: department.id,
          name: department.name.trim(),
          description: department.description,
          dept_mail: department.dept_mail,
          routing_keywords: splitRoutingKeywords(
            department.routing_keywords_text || "",
          ),
        })),
        profile,
        agree,
      });

      await refreshUser();
      toast.success("Sent to the Admin for approval");
      navigate("/status", { replace: true });
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6 p-4 md:p-8">
      <div>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-xl font-semibold">
            Set up {user?.company_name || "your company"}
          </h1>
          <WatchButton video={VIDEOS.setup} label="How setup works" variant="ghost" />
        </div>

        <div className="relative mt-11 flex gap-2">
          <div
            className="setup-hopper pointer-events-none absolute -top-9"
            style={{ left: `calc(${(step + 0.5) * (100 / STEPS.length)}% - 14px)` }}
          >
            <HopMark hop={hopping} className="h-7 w-7" />
          </div>
          {STEPS.map((label, index) => (
            <div
              key={label}
              className={`flex-1 border-t-2 pt-1 text-xs ${
                index <= step ? "border-brand" : "border-border text-muted"
              }`}
            >
              {index + 1}. {label}
            </div>
          ))}
        </div>
      </div>

      {step === 0 && (
        <Card className="space-y-4">
          <p className="text-sm text-muted">
            Main mail ID:{" "}
            <b className="text-text">{client.data.main_mail}</b> (your login).
            Company mail arrives here.
          </p>

          <Input
            label="General mailbox"
            type="email"
            required
            maxLength={250}
            autoComplete="email"
            value={general}
            onChange={(event) => setGeneral(event.target.value)}
            onBlur={() =>
              setTouchedEmails((current) => ({ ...current, general: true }))
            }
            error={
              touchedEmails.general || general
                ? emailValidationError(general)
                : undefined
            }
            hint="Mail the AI is unsure about goes here for manual review."
          />

          <div>
            <p className="mb-2 text-sm font-medium">Connect the main mailbox</p>
            <div className="flex items-center gap-3">
              <Button variant="outline" onClick={connectGmail}>
                Connect Gmail
              </Button>
              <span className="text-sm">
                {client.data.mail_connected ? (
                  <span className="inline-flex items-center gap-1.5 text-emerald-500">
                    <HopMark
                      key={justConnected ? "pop" : "idle"}
                      pose={justConnected ? "pop" : "idle"}
                      className="h-6 w-6"
                    />
                    Connected
                  </span>
                ) : (
                  <span className="text-muted">Not connected yet</span>
                )}
              </span>
            </div>
          </div>

          <div className="flex justify-end">
            <Button disabled={!generalValid} onClick={() => setStep(1)}>
              Next
            </Button>
          </div>
        </Card>
      )}

      {step === 1 && (
        <Card className="space-y-4">
          {departments.map((department, index) => (
            <div
              key={index}
              className="space-y-3 rounded-lg border border-border bg-bg p-4"
            >
              <div className="grid gap-3 md:grid-cols-2">
                <Input
                  label="Department name"
                  required
                  minLength={2}
                  maxLength={32}
                  value={department.name}
                  onChange={(event) =>
                    setDepartment(index, "name", event.target.value)
                  }
                  error={
                    department.name
                      ? nameValidationError(department.name, { maxLength: 32 })
                      : undefined
                  }
                  placeholder="Sales"
                />
                <Input
                  label="Department mail ID"
                  type="email"
                  required
                  maxLength={250}
                  autoComplete="email"
                  value={department.dept_mail}
                  onChange={(event) =>
                    setDepartment(index, "dept_mail", event.target.value)
                  }
                  onBlur={() =>
                    setTouchedEmails((current) => ({
                      ...current,
                      [`department-${index}`]: true,
                    }))
                  }
                  error={
                    touchedEmails[`department-${index}`] || department.dept_mail
                      ? emailValidationError(department.dept_mail)
                      : undefined
                  }
                  placeholder="sales@company.com"
                />
              </div>

              <Input
                label="What does this department handle?"
                value={department.description}
                onChange={(event) =>
                  setDepartment(index, "description", event.target.value)
                }
                placeholder="Quotes, prices, orders, demos"
                hint="A short description helps route mail."
              />

              <Textarea
                label={
                  <span className="flex items-center justify-between gap-3">
                    <span>Exact phrases for this department (optional; one per line)</span>
                    <span
                      className={
                        routingKeywordCount(department.routing_keywords_text) >=
                        MAX_ROUTING_KEYWORDS
                          ? "shrink-0 text-xs font-medium text-red-500"
                          : "shrink-0 text-xs text-muted"
                      }
                    >
                      {routingKeywordCount(department.routing_keywords_text) >=
                      MAX_ROUTING_KEYWORDS
                        ? "Limit reached"
                        : `${routingKeywordCount(department.routing_keywords_text)}/${MAX_ROUTING_KEYWORDS}`}
                    </span>
                  </span>
                }
                value={department.routing_keywords_text || ""}
                onKeyDown={(event) => {
                  if (
                    routingKeywordCount(department.routing_keywords_text) >=
                      MAX_ROUTING_KEYWORDS &&
                    (event.key === "Enter" || event.key === ",")
                  ) {
                    event.preventDefault();
                  }
                }}
                onChange={(event) =>
                  setDepartment(
                    index,
                    "routing_keywords_text",
                    keepWithinRoutingKeywordLimit(
                      department.routing_keywords_text || "",
                      event.target.value,
                    ),
                  )
                }
                rows={3}
                hint="Use distinctive phrases from subjects or bodies. A unique match routes directly; overlapping rules are reviewed."
              />

              {departments.length > 1 && (
                <button
                  type="button"
                  className="text-xs text-red-500"
                  onClick={() =>
                    setDepartments((current) =>
                      current.filter((_, currentIndex) => currentIndex !== index),
                    )
                  }
                >
                  <Trash2 className="mr-1 inline h-3 w-3" />
                  Remove
                </button>
              )}
            </div>
          ))}

          <Button
            variant="outline"
            onClick={() =>
              setDepartments((current) => [...current, { ...EMPTY_DEPT }])
            }
          >
            <Plus className="h-4 w-4" />
            Add department
          </Button>

          <div className="flex justify-between">
            <Button variant="ghost" onClick={() => setStep(0)}>
              Back
            </Button>
            <Button
              disabled={!departmentsValid}
              onClick={() => setStep(2)}
            >
              Next
            </Button>
          </div>
        </Card>
      )}

      {step === 2 && (
        <div className="space-y-4">
          <ProfileForm
            defaultValues={profile || defaults.data}
            submitLabel="Next"
            onSubmit={(values) => {
              setProfile(values);
              setStep(3);
            }}
          />
          <Button variant="ghost" onClick={() => setStep(1)}>
            Back
          </Button>
        </div>
      )}

      {step === 3 && (
        <Card className="space-y-4">
          <p className="text-sm">
            Ready to send: <b>{departments.length}</b> department(s), general
            mailbox <b>{general}</b>, {profile?.levels.length || 0} importance
            levels.
          </p>

          <label className="flex items-start gap-2 text-sm">
            <input
              type="checkbox"
              checked={agree}
              onChange={(event) => setAgree(event.target.checked)}
              className="mt-1"
            />
            I agree that HopMail reads my main mailbox, forwards mail to my
            departments, and analyzes it with AI. Mail bodies are not stored.
          </label>

          <div className="flex justify-between">
            <Button variant="ghost" onClick={() => setStep(2)}>
              Back
            </Button>
            <Button loading={busy} disabled={!agree} onClick={send}>
              Send for approval
            </Button>
          </div>
        </Card>
      )}
    </div>
  );
}
