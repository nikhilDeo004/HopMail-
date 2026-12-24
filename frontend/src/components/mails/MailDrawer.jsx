import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { useEffect, useState } from "react";
import toast from "react-hot-toast";

import { errorMessage } from "@/api/client";
import { mailApi } from "@/api/endpoints";
import {
  ImportanceBadge,
  SentimentBadge,
  StatusText,
} from "@/components/common/common";
import {
  Button,
  Drawer,
  ErrorBox,
  Select,
  Spinner,
  Textarea,
} from "@/components/ui/ui";
import { useAuth } from "@/context/AuthContext";
import { fmtDateTime } from "@/lib/utils";

import OpenInGmailButton from "./OpenInGmailButton";

const parseCorrectionKeywords = (value) => {
  const seen = new Set();
  return value
    .split(/[,;\n]+/)
    .map((keyword) => keyword.trim())
    .filter((keyword) => {
      const key = keyword.toLocaleLowerCase();
      if (!keyword || seen.has(key)) return false;
      seen.add(key);
      return true;
    });
};

export default function MailDrawer({ mailId, levels = [], departments = [], onClose }) {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const query = useQuery({
    queryKey: ["mail", mailId],
    queryFn: async () => (await mailApi.get(mailId)).data,
    enabled: Boolean(mailId),
  });

  const [sentiment, setSentiment] = useState("");
  const [importanceId, setImportanceId] = useState("");
  const [departmentId, setDepartmentId] = useState("0");
  const [correctionKeywords, setCorrectionKeywords] = useState("");
  const mail = query.data;

  useEffect(() => {
    if (mail) {
      setSentiment(mail.sentiment || "");
      setImportanceId(mail.importance?.id ? String(mail.importance.id) : "");
      setDepartmentId(String(mail.department?.id ?? 0));
      setCorrectionKeywords("");
    }
  }, [mail]);

  useEffect(() => {
    if (!mailId) return;

    mailApi
      .state(mailId, { is_read: true })
      .then(() => queryClient.invalidateQueries({ queryKey: ["mails"] }))
      .catch(() => {});
  }, [mailId, queryClient]);

  const isClientHead = user?.role === "ClientHead";
  const currentDepartmentId = mail?.department?.id ?? 0;
  const canChangeDepartment = Boolean(isClientHead && mail);
  const departmentChanged =
    canChangeDepartment && Number(departmentId) !== currentDepartmentId;
  const needsRoutingKeywords = Boolean(
    departmentChanged && currentDepartmentId === 0 && Number(departmentId) > 0,
  );
  const selectedDepartment = departments.find(
    (department) => department.id === Number(departmentId),
  );
  const parsedCorrectionKeywords = parseCorrectionKeywords(correctionKeywords);
  const existingKeywordSet = new Set(
    (selectedDepartment?.routing_keywords || []).map((keyword) =>
      keyword.trim().toLocaleLowerCase(),
    ),
  );
  const newCorrectionKeywords = parsedCorrectionKeywords.filter(
    (keyword) => !existingKeywordSet.has(keyword.toLocaleLowerCase()),
  );
  const keywordsReady =
    !needsRoutingKeywords ||
    (parsedCorrectionKeywords.length > 0 &&
      (selectedDepartment?.routing_keywords?.length || 0) +
        newCorrectionKeywords.length <=
        50);
  const sentimentChanged = Boolean(
    sentiment && sentiment !== (mail?.sentiment || ""),
  );
  const currentImportanceId = mail?.importance?.id
    ? String(mail.importance.id)
    : "";
  const importanceChanged = Boolean(
    importanceId && importanceId !== currentImportanceId,
  );
  const hasChanges = sentimentChanged || importanceChanged || departmentChanged;

  const invalidateMailData = () =>
    Promise.all(
      ["mails", "mail", "dashboard", "analytics", "client-me"].map((key) =>
        queryClient.invalidateQueries({ queryKey: [key] }),
      ),
    );

  const save = useMutation({
    mutationFn: () => {
      const body = {};
      if (sentimentChanged) body.sentiment = sentiment;
      if (importanceChanged) body.importance_id = Number(importanceId);
      if (departmentChanged) body.department_id = Number(departmentId);
      if (needsRoutingKeywords) {
        body.correction_keywords = parsedCorrectionKeywords;
      }
      return mailApi.feedback(mailId, body);
    },
    onSuccess: async (response) => {
      toast.success(
        departmentChanged && response.data?.routing_status === "Sent"
          ? "Department corrected and mail forwarded."
          : "Correction saved.",
      );
      setCorrectionKeywords("");
      await invalidateMailData();
    },
    onError: async (error) => {
      await invalidateMailData();
      toast.error(errorMessage(error));
    },
  });

  const retryForward = useMutation({
    mutationFn: () => mailApi.retryForward(mailId),
    onSuccess: () => {
      toast.success("Forwarding retry completed.");
      ["mails", "mail", "dashboard", "analytics"].forEach((key) =>
        queryClient.invalidateQueries({ queryKey: [key] }),
      );
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  const confirmDepartment = useMutation({
    mutationFn: () => mailApi.confirmDepartment(mailId),
    onSuccess: async () => {
      toast.success("Department confirmation saved for learning and calibration.");
      await invalidateMailData();
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  const detailRow = (label, value) => (
    <div className="flex justify-between gap-4 border-b border-border py-2 text-sm">
      <span className="text-muted">{label}</span>
      <span className="text-right">{value}</span>
    </div>
  );

  const canOpenInGmail =
    user?.role === "ClientHead" || Boolean(mail?.forwarded);

  return (
    <Drawer
      open={Boolean(mailId)}
      onClose={onClose}
      title={mail?.subject || "Mail"}
    >
      {query.isLoading && <Spinner />}
      <ErrorBox error={query.error} />

      {mail && (
        <div className="space-y-5">
          <div>
            {detailRow(
              "From",
              mail.sender_name
                ? `${mail.sender_name} <${mail.sender}>`
                : mail.sender,
            )}
            {detailRow("Received", fmtDateTime(mail.received_at))}
            {detailRow("Department", mail.department?.name || "General")}
            {detailRow("Routing", <StatusText value={mail.routing_status} />)}

            {mail.error_text &&
              detailRow(
                "Error",
                <span className="text-red-500">{mail.error_text}</span>,
              )}

            {user?.role === "ClientHead" &&
              mail.routing_status === "Failed" &&
              !mail.forwarded && (
                <div className="pt-3">
                  <Button
                    variant="outline"
                    loading={retryForward.isPending}
                    onClick={() => retryForward.mutate()}
                  >
                    Retry forwarding
                  </Button>
                  <ErrorBox error={retryForward.error} />
                </div>
              )}

            {detailRow(
              "Department confidence",
              mail.dept_confidence != null
                ? `${Math.round(mail.dept_confidence * 100)}%`
                : "-",
            )}
            {detailRow("Classifier", mail.dept_source || "Not recorded")}
            {detailRow(
              "Local classifier confidence",
              mail.local_dept_confidence != null
                ? `${Math.round(mail.local_dept_confidence * 100)}%`
                : "-",
            )}
            {detailRow(
              "Ollama confidence",
              mail.llm_dept_confidence != null
                ? `${Math.round(mail.llm_dept_confidence * 100)}%`
                : "-",
            )}
          </div>

          <div className="space-y-3 rounded-lg border border-border p-4">
            <p className="text-xs uppercase tracking-wide text-muted">
              What the AI decided
            </p>

            <div className="flex flex-wrap items-center gap-2">
              <SentimentBadge value={mail.sentiment} />
              <ImportanceBadge level={mail.importance} />
              {mail.needs_review && (
                <span className="rounded-full border border-amber-500/40 px-2 py-0.5 text-xs text-amber-500">
                  needs review
                </span>
              )}
              {mail.is_spam && (
                <span className="rounded-full border border-border px-2 py-0.5 text-xs text-muted">
                  spam
                </span>
              )}
            </div>

            <p className="text-sm text-muted">
              {mail.sentiment_reason || "No reason yet."}
            </p>
            <p className="text-sm text-muted">
              Department decision: {mail.dept_reason || "No department explanation recorded."}
            </p>
            {mail.department_disagreement && (
              <p className="rounded-md border border-amber-500/40 p-2 text-sm text-amber-500">
                The local classifier and Ollama disagreed. This mail needs human review.
              </p>
            )}
            <p className="text-sm text-muted">
              {mail.importance_reason || "No importance reason yet."}
            </p>
            <p className="text-xs text-muted">
              Model: {mail.llm_model || "-"} · Analysis: {mail.analysis_status}
              {mail.overridden ? " · corrected by a person" : ""}
            </p>
          </div>

          <div className="space-y-3">
            <p className="text-xs uppercase tracking-wide text-muted">
              Correct it
            </p>

            {isClientHead && (
              <Button
                type="button"
                variant="outline"
                loading={confirmDepartment.isPending}
                onClick={() => confirmDepartment.mutate()}
              >
                Confirm current department
              </Button>
            )}

            <Select
              label="Sentiment"
              value={sentiment}
              onChange={(event) => setSentiment(event.target.value)}
            >
              <option value="">-</option>
              <option value="Positive">Positive</option>
              <option value="Negative">Negative</option>
              <option value="Neutral">Neutral</option>
            </Select>

            {isClientHead && (
              <>
                <Select
                  label="Route to department"
                  value={departmentId}
                  disabled={!canChangeDepartment}
                  onChange={(event) => setDepartmentId(event.target.value)}
                >
                  <option value="0">General</option>
                  {mail.department &&
                    !departments.some((department) => department.id === mail.department.id) && (
                      <option value={mail.department.id}>
                        {mail.department.name} (current)
                      </option>
                    )}
                  {departments.map((department) => (
                    <option key={department.id} value={department.id}>
                      {department.name}
                    </option>
                  ))}
                </Select>
                {needsRoutingKeywords && (
                  <div className="space-y-2 rounded-md border border-border bg-bg p-3">
                    <p className="text-sm font-medium">
                      What keyword was in this mail that HopMail failed to classify?
                    </p>
                    <p className="text-xs text-muted">
                      Add one or more words or phrases. They will be appended to {selectedDepartment?.name || "this department"}'s routing keywords and used for future mail.
                    </p>
                    <Textarea
                      label="Keywords or phrases"
                      hint={`${(selectedDepartment?.routing_keywords?.length || 0) + newCorrectionKeywords.length}/50 keywords`}
                      placeholder="For example: leave request, annual leave"
                      value={correctionKeywords}
                      onChange={(event) => setCorrectionKeywords(event.target.value)}
                      error={
                        !keywordsReady && parsedCorrectionKeywords.length > 0
                          ? "This would exceed the 50 keyword limit for the department."
                          : undefined
                      }
                    />
                  </div>
                )}
                {mail.forwarded && departmentChanged && Number(departmentId) > 0 && (
                  <p className="text-xs text-muted">
                    This mail was already forwarded. Saving this change will send a new copy to the selected department.
                  </p>
                )}
              </>
            )}
            <Select
              label="Importance"
              value={importanceId}
              onChange={(event) => setImportanceId(event.target.value)}
            >
              <option value="">-</option>
              {levels.map((level) => (
                <option key={level.id} value={level.id}>
                  {level.name}
                </option>
              ))}
            </Select>

            <div className="flex items-center gap-2">
              <Button
                onClick={() => save.mutate()}
                loading={save.isPending}
                disabled={!hasChanges || !keywordsReady}
              >
                Save correction
              </Button>

              {canOpenInGmail && (
                <span className="ml-auto flex items-center gap-1 text-sm text-muted">
                  Open in Gmail
                  <OpenInGmailButton mailId={mail.id} />
                </span>
              )}
            </div>
          </div>
        </div>
      )}
    </Drawer>
  );
}
