import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { clientApi, statsApi } from "@/api/endpoints";
import AnalyticsView from "@/components/analytics/AnalyticsView";
import { useAuth } from "@/context/AuthContext";

export default function Analytics() {
  const { user } = useAuth();
  const [departmentId, setDepartmentId] = useState("");

  const clientQuery = useQuery({
    queryKey: ["client-me"],
    queryFn: async () => (await clientApi.me()).data,
    enabled: user?.role === "ClientHead",
  });

  const isClientHead = user?.role === "ClientHead";

  const departmentFilter = isClientHead ? (
    <select
      value={departmentId}
      onChange={(event) => setDepartmentId(event.target.value)}
      className="rounded-lg border border-border bg-surface px-3 py-2 text-sm text-text"
      aria-label="Filter analytics by department"
    >
      <option value="">All departments</option>
      {(clientQuery.data?.departments || []).map((department) => (
        <option key={department.id} value={department.id}>
          {department.name}
        </option>
      ))}
    </select>
  ) : null;

  return (
    <AnalyticsView
      title="Analytics"
      text="Charts and reports for the selected dates."
      queryFn={statsApi.analytics}
      reportFn={statsApi.report}
      extra={{
        params: departmentId ? { department_id: departmentId } : {},
        element: departmentFilter,
      }}
    />
  );
}