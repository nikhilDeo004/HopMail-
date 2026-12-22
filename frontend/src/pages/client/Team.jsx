import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { useEffect, useState } from "react";

import { clientApi, teamApi } from "@/api/endpoints";
import { PageHeader } from "@/components/common/common";
import { Button, Card, ErrorBox, Input, Spinner, Textarea } from "@/components/ui/ui";
import { emailValidationError } from "@/lib/emailValidation";
import { nameValidationError } from "@/lib/nameValidation";
import {
  keepWithinRoutingKeywordLimit,
  MAX_ROUTING_KEYWORDS,
  routingKeywordCount,
  splitRoutingKeywords,
} from "@/lib/routingKeywords";

export default function Team() {
  const queryClient = useQueryClient();

  const [email, setEmail] = useState("");
  const [departmentId, setDepartmentId] = useState("");
  const [departmentDrafts, setDepartmentDrafts] = useState([]);

  const [newDepartmentName, setNewDepartmentName] = useState("");
  const [newDepartmentDescription, setNewDepartmentDescription] = useState("");
  const [newDepartmentMail, setNewDepartmentMail] = useState("");
  const [newDepartmentKeywords, setNewDepartmentKeywords] = useState("");
  const [newHeadName, setNewHeadName] = useState("");
  const [newHeadEmail, setNewHeadEmail] = useState("");

  const teamQuery = useQuery({
    queryKey: ["team-dept-heads"],
    queryFn: async () => (await teamApi.list()).data,
  });

  const clientQuery = useQuery({
    queryKey: ["client-me"],
    queryFn: async () => (await clientApi.me()).data,
  });

  useEffect(() => {
    if (clientQuery.data?.departments) {
      setDepartmentDrafts(
        clientQuery.data.departments.map((department) => ({
          ...department,
          active: true,
        })),
      );
    }
  }, [clientQuery.data]);

  const departmentsMutation = useMutation({
    mutationFn: (drafts) =>
      clientApi.putDepartments(
        drafts
          .filter((department) => department.active)
          .map(({ active, routing_keywords_text, ...department }) =>
            // The phrase box keeps raw text while typing; split it on save.
            routing_keywords_text === undefined
              ? department
              : {
                  ...department,
                  routing_keywords: splitRoutingKeywords(routing_keywords_text),
                },
          ),
      ),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["client-me"] }),
        queryClient.invalidateQueries({ queryKey: ["team-dept-heads"] }),
      ]);
      toast.success("Department mailboxes updated");
    },
    onError: (error) => {
      toast.error(
        error.response?.data?.detail || "Could not update department mailboxes",
      );
    },
  });

  const inviteMutation = useMutation({
    mutationFn: (body) => teamApi.invite(body),
    onSuccess: async () => {
      setEmail("");
      setDepartmentId("");
      await queryClient.invalidateQueries({ queryKey: ["team-dept-heads"] });
      toast.success("Invitation sent");
    },
    onError: (error) => {
      toast.error(
        error.response?.data?.detail || "Could not send the invitation",
      );
    },
  });

  const createAndInviteMutation = useMutation({
    mutationFn: (form) =>
      teamApi.createDepartmentAndInvite({
        name: form.departmentName.trim(),
        description: form.description.trim() || null,
        dept_mail: form.departmentMail.trim(),
        routing_keywords: splitRoutingKeywords(form.routingKeywords),
        head_name: form.headName.trim() || null,
        head_email: form.headEmail.trim(),
      }),
    onSuccess: async () => {
      setNewDepartmentName("");
      setNewDepartmentDescription("");
      setNewDepartmentMail("");
      setNewDepartmentKeywords("");
      setNewHeadName("");
      setNewHeadEmail("");

      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["client-me"] }),
        queryClient.invalidateQueries({ queryKey: ["team-dept-heads"] }),
      ]);

      toast.success("Department created and invitation sent");
    },
    onError: async (error) => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["client-me"] }),
        queryClient.invalidateQueries({ queryKey: ["team-dept-heads"] }),
      ]);

      if (error.response?.status === 502) {
        toast.error(
          error.response?.data?.detail ||
            "Department created, but the invitation could not be delivered. You can invite its head from the form above.",
        );
      } else {
        toast.error(
          error.response?.data?.detail ||
            error.message ||
            "Could not create the department",
        );
      }
    },
  });

  const departments = clientQuery.data?.departments ?? [];

  const heads = Array.isArray(teamQuery.data)
    ? teamQuery.data
    : teamQuery.data?.heads ?? [];

  const invites = teamQuery.data?.invites ?? [];

  const records = [
    ...heads.map((head) => ({
      ...head,
      recordType: "head",
      displayStatus: head.is_active ? "Active" : "Inactive",
    })),
    ...invites.map((invite) => ({
      ...invite,
      recordType: "invite",
      displayStatus: "Invitation pending",
    })),
  ];

  function submitInvite(event) {
    event.preventDefault();

    const validationError = emailValidationError(email);
    if (validationError || !departmentId) {
      toast.error(validationError || "Choose a department");
      return;
    }

    inviteMutation.mutate({
      email: email.trim().toLowerCase(),
      department_id: Number(departmentId),
    });
  }

  function submitCreateAndInvite(event) {
    event.preventDefault();

    const departmentNameError = nameValidationError(newDepartmentName, {
      maxLength: 32,
    });
    const departmentMailError = emailValidationError(newDepartmentMail);
    const headMailError = emailValidationError(newHeadEmail);
    const headNameError = nameValidationError(newHeadName, {
      required: false,
      maxLength: 120,
    });
    if (departmentNameError || departmentMailError || headMailError || headNameError) {
      toast.error(
        departmentNameError ||
          departmentMailError ||
          headMailError ||
          headNameError,
      );
      return;
    }

    createAndInviteMutation.mutate({
      departmentName: newDepartmentName,
      description: newDepartmentDescription,
      departmentMail: newDepartmentMail,
      headName: newHeadName,
      headEmail: newHeadEmail,
      routingKeywords: newDepartmentKeywords,
    });
  }

  if (teamQuery.isLoading || clientQuery.isLoading) {
    return <Spinner />;
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Department heads"
        text="Create departments, invite their heads, and manage your team."
      />

      <ErrorBox error={teamQuery.error || clientQuery.error} />
      <ErrorBox error={inviteMutation.error} />
      <ErrorBox error={createAndInviteMutation.error} />

      <Card className="space-y-4">
        <div>
          <h2 className="font-medium">Department routing mailboxes</h2>
          <p className="mt-1 text-sm text-muted">
            Set the real inbox for each department. Uncheck departments you are
            not using yet; they will be inactive for routing until re-added.
          </p>
        </div>

        {departmentDrafts.map((department, index) => (
          <div
            key={department.id ?? department.name}
            className="grid gap-3 rounded-md border border-border p-3 sm:grid-cols-2 sm:items-end"
          >
            <Input label="Department" value={department.name} readOnly />
            <Input
              label="Forwarding mailbox"
              type="email"
              required
              maxLength={250}
              autoComplete="email"
              value={department.dept_mail}
              disabled={!department.active}
              onChange={(event) =>
                setDepartmentDrafts((current) =>
                  current.map((item, itemIndex) =>
                    itemIndex === index
                      ? { ...item, dept_mail: event.target.value }
                      : item,
                  ),
                )
              }
              error={
                department.active && department.dept_mail
                  ? emailValidationError(department.dept_mail)
                  : undefined
              }
            />
            <Textarea
              label={
                <span className="flex items-center justify-between gap-3">
                  <span>Exact routing phrases (one per line)</span>
                  <span
                    className={
                      routingKeywordCount(
                        department.routing_keywords_text ??
                          (department.routing_keywords || []).join("\n"),
                      ) >= MAX_ROUTING_KEYWORDS
                        ? "shrink-0 text-xs font-medium text-red-500"
                        : "shrink-0 text-xs text-muted"
                    }
                  >
                    {routingKeywordCount(
                      department.routing_keywords_text ??
                        (department.routing_keywords || []).join("\n"),
                    ) >= MAX_ROUTING_KEYWORDS
                      ? "Limit reached"
                      : `${routingKeywordCount(
                          department.routing_keywords_text ??
                            (department.routing_keywords || []).join("\n"),
                        )}/${MAX_ROUTING_KEYWORDS}`}
                  </span>
                </span>
              }
              value={
                department.routing_keywords_text ??
                (department.routing_keywords || []).join("\n")
              }
              disabled={!department.active}
              onKeyDown={(event) => {
                const currentText =
                  department.routing_keywords_text ??
                  (department.routing_keywords || []).join("\n");
                if (
                  routingKeywordCount(currentText) >= MAX_ROUTING_KEYWORDS &&
                  (event.key === "Enter" || event.key === ",")
                ) {
                  event.preventDefault();
                }
              }}
              onChange={(event) => {
                const previousText =
                  department.routing_keywords_text ??
                  (department.routing_keywords || []).join("\n");
                const nextText = keepWithinRoutingKeywordLimit(
                  previousText,
                  event.target.value,
                );
                setDepartmentDrafts((current) =>
                  current.map((item, itemIndex) =>
                    itemIndex === index
                      ? { ...item, routing_keywords_text: nextText }
                      : item,
                  ),
                );
              }}
              rows={3}
              hint="Distinctive subject or body phrases. Unique matches route directly; overlaps go to review."
            />
            <label className="flex items-center gap-2 pb-2 text-sm">
              <input
                type="checkbox"
                checked={department.active}
                onChange={(event) =>
                  setDepartmentDrafts((current) =>
                    current.map((item, itemIndex) =>
                      itemIndex === index
                        ? { ...item, active: event.target.checked }
                        : item,
                    ),
                  )
                }
              />
              Active
            </label>
          </div>
        ))}

        <Button
          type="button"
          loading={departmentsMutation.isPending}
          disabled={
            !departmentDrafts.some((department) => department.active) ||
            departmentsMutation.isPending
          }
          onClick={() => {
            const invalidDepartment = departmentDrafts.find(
              (department) =>
                department.active &&
                emailValidationError(department.dept_mail),
            );
            if (invalidDepartment) {
              toast.error(emailValidationError(invalidDepartment.dept_mail));
              return;
            }
            departmentsMutation.mutate(departmentDrafts);
          }}
        >
          Save routing mailboxes
        </Button>
        <ErrorBox error={departmentsMutation.error} />
      </Card>

      <Card className="space-y-4">
        <h2 className="font-medium">Invite a department head</h2>

        <form onSubmit={submitInvite} className="flex flex-col gap-3 sm:flex-row">
          <Input
            label="Email address"
            type="email"
            required
            maxLength={250}
            autoComplete="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            error={email ? emailValidationError(email) : undefined}
          />

          <label className="flex flex-col gap-1 text-sm">
            Department
            <select
              className="rounded-md border border-border bg-bg px-3 py-2 text-text"
              value={departmentId}
              onChange={(event) => setDepartmentId(event.target.value)}
              required
            >
              <option value="">Choose a department</option>
              {departments.map((department) => (
                <option key={department.id} value={department.id}>
                  {department.name}
                </option>
              ))}
            </select>
          </label>

          <div className="self-end">
            <Button type="submit" loading={inviteMutation.isPending}>
              Send invitation
            </Button>
          </div>
        </form>
      </Card>

      <Card className="space-y-4">
        <div>
          <h2 className="font-medium">Create a department and invite its head</h2>
          <p className="mt-1 text-sm text-muted">
            The department email receives routed messages. The head’s email
            receives the HopMail invitation.
          </p>
        </div>

        <form onSubmit={submitCreateAndInvite} className="grid gap-4 sm:grid-cols-2">
          <Input
            label="Department name"
            minLength={2}
            maxLength={32}
            value={newDepartmentName}
            onChange={(event) => setNewDepartmentName(event.target.value)}
            required
            error={
              newDepartmentName
                ? nameValidationError(newDepartmentName, { maxLength: 32 })
                : undefined
            }
          />

          <Input
            label="Department forwarding email"
            type="email"
            required
            maxLength={250}
            autoComplete="email"
            value={newDepartmentMail}
            onChange={(event) => setNewDepartmentMail(event.target.value)}
            error={
              newDepartmentMail
                ? emailValidationError(newDepartmentMail)
                : undefined
            }
          />

          <Input
            label="Description (optional)"
            value={newDepartmentDescription}
            onChange={(event) => setNewDepartmentDescription(event.target.value)}
          />

          <Textarea
            label={
              <span className="flex items-center justify-between gap-3">
                <span>Exact routing phrases (optional; one per line)</span>
                <span
                  className={
                    routingKeywordCount(newDepartmentKeywords) >=
                    MAX_ROUTING_KEYWORDS
                      ? "shrink-0 text-xs font-medium text-red-500"
                      : "shrink-0 text-xs text-muted"
                  }
                >
                  {routingKeywordCount(newDepartmentKeywords) >=
                  MAX_ROUTING_KEYWORDS
                    ? "Limit reached"
                    : `${routingKeywordCount(newDepartmentKeywords)}/${MAX_ROUTING_KEYWORDS}`}
                </span>
              </span>
            }
            value={newDepartmentKeywords}
            onKeyDown={(event) => {
              if (
                routingKeywordCount(newDepartmentKeywords) >=
                  MAX_ROUTING_KEYWORDS &&
                (event.key === "Enter" || event.key === ",")
              ) {
                event.preventDefault();
              }
            }}
            onChange={(event) =>
              setNewDepartmentKeywords((current) =>
                keepWithinRoutingKeywordLimit(current, event.target.value),
              )
            }
            rows={3}
            hint="Distinctive phrases that clearly identify this department."
          />

          <Input
            label="Head’s name (optional)"
            maxLength={120}
            value={newHeadName}
            onChange={(event) => setNewHeadName(event.target.value)}
            error={
              newHeadName
                ? nameValidationError(newHeadName, {
                    required: false,
                    maxLength: 120,
                  })
                : undefined
            }
          />

          <Input
            label="Head’s invitation email"
            type="email"
            required
            maxLength={250}
            autoComplete="email"
            value={newHeadEmail}
            onChange={(event) => setNewHeadEmail(event.target.value)}
            error={newHeadEmail ? emailValidationError(newHeadEmail) : undefined}
          />

          <div className="flex items-end">
            <Button
              type="submit"
              loading={createAndInviteMutation.isPending}
            >
              Create department and invite
            </Button>
          </div>
        </form>
      </Card>

      <Card className="space-y-4">
        <h2 className="font-medium">Department heads and invitations</h2>

        {records.length === 0 ? (
          <p className="text-sm text-muted">
            No department heads or invitations yet.
          </p>
        ) : (
          <div className="space-y-2">
            {records.map((record, index) => (
              <div
                key={`${record.recordType}-${record.id ?? index}`}
                className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-border p-3"
              >
                <div>
                  <p className="font-medium">
                    {record.name || record.email || "Department head"}
                  </p>
                  {record.name && record.email && (
                    <p className="text-sm text-muted">{record.email}</p>
                  )}
                  <p className="text-sm text-muted">
                    {record.department_name || "Department"} ·{" "}
                    {record.displayStatus}
                  </p>
                </div>

                <Button
                  type="button"
                  variant="outline"
                  onClick={async () => {
                    try {
                      if (record.recordType === "invite") {
                        await teamApi.revokeInvite(record.id);
                      } else {
                        await teamApi.remove(record.id);
                      }

                      await queryClient.invalidateQueries({
                        queryKey: ["team-dept-heads"],
                      });
                      toast.success("Team record updated");
                    } catch (error) {
                      toast.error(
                        error.response?.data?.detail ||
                          "Could not update this team record",
                      );
                    }
                  }}
                >
                  {record.recordType === "invite" ? "Revoke invite" : "Remove"}
                </Button>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
