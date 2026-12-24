import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import toast from "react-hot-toast";

import { profileApi } from "@/api/endpoints";
import { fmtDateTime } from "@/lib/utils";
import { PageHeader } from "@/components/common/common";
import ProfileForm from "@/components/profile/ProfileForm";
import {
  Button,
  Card,
  ErrorBox,
  Input,
  Spinner,
  Textarea,
} from "@/components/ui/ui";

const SAMPLE_SUBJECT = "Invoice payment is overdue";
const SAMPLE_BODY =
  "Hello, our invoice is overdue and we have not received payment. Please resolve this urgently.";
const EVALUATION_SAMPLES = [
  {
    id: "hr-leave",
    label: "HR · leave approval",
    subject: "Request for leave approval — 18–20 November",
    body: "I would like to request annual leave for these dates. Please let me know if HR needs any forms.",
    department: "HR",
  },
  {
    id: "sales-quote",
    label: "Sales · office chair quote",
    subject: "Quote request for 25 office chairs",
    body: "Please send pricing, delivery timing, and warranty details for a purchase of 25 chairs.",
    department: "Sales",
  },
  {
    id: "finance-invoice",
    label: "Finance · invoice payment",
    subject: "Invoice 1842 payment status",
    body: "Could you confirm whether invoice 1842 has been paid and provide the remittance details?",
    department: "Finance",
  },
  {
    id: "support-login",
    label: "Support · sign-in problem",
    subject: "Cannot sign in after password reset",
    body: "The password reset succeeds, but the HopMail application still reports an authentication error.",
    department: "Support",
  },
  {
    id: "ambiguous",
    label: "Ambiguous · payroll software quote",
    subject: "Payroll platform quote for HR",
    body: "HR is evaluating payroll software and wants a vendor quote. Please review this before routing.",
    department: "",
  },
];

function profilePayload(profile) {
  if (!profile) return undefined;

  return {
    general_context: profile.general_context || "",
    positive_desc: profile.positive_desc,
    negative_desc: profile.negative_desc,
    neutral_desc: profile.neutral_desc,
    levels: (profile.levels || []).map((level) => ({
      name: level.name,
      description: level.description,
      color: level.color || "#9CA3AF",
      notify: Boolean(level.notify),
      is_default: Boolean(level.is_default),
    })),
  };
}

export default function ClassificationProfile() {
  const queryClient = useQueryClient();

  const [sampleSubject, setSampleSubject] = useState(SAMPLE_SUBJECT);
  const [sampleBody, setSampleBody] = useState(SAMPLE_BODY);
  const [expectedDepartment, setExpectedDepartment] = useState("");
  const [sampleCaseId, setSampleCaseId] = useState("");

  const profileQuery = useQuery({
    queryKey: ["classification-profile"],
    queryFn: async () => {
      const { data } = await profileApi.get();
      if (data) return data.profile ?? data;
      return (await profileApi.defaults()).data;
    },
  });

  const versionsQuery = useQuery({
    queryKey: ["profile-versions"],
    queryFn: async () => (await profileApi.versions()).data,
  });

  const restoreMutation = useMutation({
    mutationFn: (version) => profileApi.restore(version),
    onSuccess: async (response, version) => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["classification-profile"] }),
        queryClient.invalidateQueries({ queryKey: ["profile-versions"] }),
      ]);
      toast.success(`Version ${version} restored as version ${response.data.version}`);
    },
    onError: (error) => {
      toast.error(error.response?.data?.detail || "Could not restore this version");
    },
  });

  const saveMutation = useMutation({
    mutationFn: (values) => profileApi.save(values),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["profile-versions"] });
      await queryClient.invalidateQueries({
        queryKey: ["classification-profile"],
      });
      toast.success("Classification profile saved");
    },
    onError: () => {
      toast.error("Could not save the classification profile");
    },
  });

  const testMutation = useMutation({
    mutationFn: (body) => profileApi.test(body),
    onSuccess: () => toast.success("Sample email analyzed"),
    onError: () => toast.error("Could not analyze the sample email"),
  });

  const profile = profileQuery.data?.profile ?? profileQuery.data;
  // Keep the same defaults object so ProfileForm doesn't reset on every render.
  const formDefaults = useMemo(
    () => (profile ? profilePayload(profile) : profile),
    [profile],
  );

  if (profileQuery.isLoading) return <Spinner />;

  function submitSample(event) {
    event.preventDefault();

    testMutation.mutate({
      subject: sampleSubject,
      body: sampleBody,
      department: expectedDepartment.trim() || undefined,
      profile: profilePayload(profile),
    });
  }

  const result = testMutation.data?.data;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Classification profile"
        text="Tell HopMail how to understand your company's mail and importance levels."
      />

      <ErrorBox error={profileQuery.error || saveMutation.error} />

      <ProfileForm
        defaultValues={formDefaults}
        onSubmit={(values) => saveMutation.mutate(values)}
        submitLabel="Save profile"
        busy={saveMutation.isPending}
      />

      <Card className="space-y-3">
        <div>
          <h2 className="font-medium">Version history</h2>
          <p className="mt-1 text-sm text-muted">
            Every save is kept. Restoring copies an old version into a new one, so nothing is lost.
          </p>
        </div>
        <ErrorBox error={versionsQuery.error} />
        {(versionsQuery.data || []).map((version) => (
          <div
            key={version.id}
            className="flex flex-wrap items-center justify-between gap-3 border-b border-border py-2 text-sm"
          >
            <div>
              <p className="font-medium">
                Version {version.version}
                {version.is_active && (
                  <span className="ml-2 rounded-full border border-emerald-500/40 px-2 py-0.5 text-xs text-emerald-500">
                    active
                  </span>
                )}
              </p>
              <p className="text-muted">
                {version.change_note || "No note"} · {fmtDateTime(version.created_at)}
              </p>
            </div>
            {!version.is_active && (
              <Button
                type="button"
                variant="outline"
                loading={restoreMutation.isPending && restoreMutation.variables === version.version}
                onClick={() => restoreMutation.mutate(version.version)}
              >
                Restore
              </Button>
            )}
          </div>
        ))}
      </Card>

      <Card className="space-y-4">
        <div>
          <h2 className="font-medium">Test with a sample email</h2>
          <p className="mt-1 text-sm text-muted">
            Preview how this profile classifies a message. Testing does not
            save or forward the sample.
          </p>
        </div>

        <ErrorBox error={testMutation.error} />

        <form onSubmit={submitSample} className="space-y-4">
          <label className="flex flex-col gap-1 text-sm">
            Evaluation example
            <select
              className="rounded-md border border-border bg-bg px-3 py-2 text-text"
              value={sampleCaseId}
              onChange={(event) => {
                const sample = EVALUATION_SAMPLES.find(
                  (item) => item.id === event.target.value,
                );
                setSampleCaseId(event.target.value);
                if (sample) {
                  setSampleSubject(sample.subject);
                  setSampleBody(sample.body);
                  setExpectedDepartment(sample.department);
                }
              }}
            >
              <option value="">Choose a sample email</option>
              {EVALUATION_SAMPLES.map((sample) => (
                <option key={sample.id} value={sample.id}>{sample.label}</option>
              ))}
            </select>
          </label>

          <Input
            label="Subject"
            value={sampleSubject}
            onChange={(event) => setSampleSubject(event.target.value)}
            maxLength={255}
            required
          />

          <Textarea
            label="Message body"
            value={sampleBody}
            onChange={(event) => setSampleBody(event.target.value)}
            maxLength={3000}
            required
          />

          <Input
            label="Expected department (optional)"
            value={expectedDepartment}
            onChange={(event) => setExpectedDepartment(event.target.value)}
            placeholder="For example, Finance"
          />

          <Button type="submit" loading={testMutation.isPending}>
            Analyze sample
          </Button>
        </form>

        {result && (
          <div className="grid gap-3 border-t border-border pt-4 sm:grid-cols-3">
            <div className="rounded-md border border-border p-3">
              <p className="text-sm text-muted">Department</p>
              <p className="mt-1 font-medium">
                {result.department?.name || "General"}
              </p>
              <p className="mt-1 text-xs text-muted">
                Confidence:{" "}
                {Math.round((result.department?.confidence || 0) * 100)}%
              </p>
              <p className="mt-1 text-xs text-muted">
                Classifier: {result.department?.source || "unknown"} · threshold {Math.round((result.department?.threshold || 0) * 100)}%
              </p>
              <p className="mt-1 text-xs text-muted">
                Local: {result.department?.local_department || "General"} ({Math.round((result.department?.local_confidence || 0) * 100)}%) · Ollama: {result.department?.ollama_department || "General"} ({result.department?.ollama_confidence == null ? "—" : `${Math.round(result.department.ollama_confidence * 100)}%`})
              </p>
              {result.department?.disagreement && (
                <p className="mt-1 text-xs text-amber-500">
                  The classifiers disagree; HopMail would leave this in General for review.
                </p>
              )}
              {result.department_matches !== null &&
                result.department_matches !== undefined && (
                  <p className="mt-1 text-xs text-muted">
                    {result.department_matches
                      ? "Matches expected department"
                      : "Does not match expected department"}
                  </p>
                )}
              {result.department?.reason && (
                <p className="mt-2 text-xs text-muted">
                  {result.department.reason}
                </p>
              )}
            </div>

            <div className="rounded-md border border-border p-3">
              <p className="text-sm text-muted">Sentiment</p>
              <p className="mt-1 font-medium">
                {result.sentiment?.label || "Neutral"}
              </p>
              <p className="mt-1 text-xs text-muted">
                Confidence:{" "}
                {Math.round((result.sentiment?.confidence || 0) * 100)}%
              </p>
              {result.sentiment?.reason && (
                <p className="mt-2 text-xs text-muted">
                  {result.sentiment.reason}
                </p>
              )}
            </div>

            <div className="rounded-md border border-border p-3">
              <p className="text-sm text-muted">Importance</p>
              <p className="mt-1 font-medium">
                {result.importance?.name || "Not classified"}
              </p>
              <p className="mt-1 text-xs text-muted">
                Confidence:{" "}
                {Math.round((result.importance?.confidence || 0) * 100)}%
              </p>
              {result.importance?.reason && (
                <p className="mt-2 text-xs text-muted">
                  {result.importance.reason}
                </p>
              )}
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
