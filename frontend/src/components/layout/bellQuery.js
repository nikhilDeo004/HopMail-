import { notifApi } from "@/api/endpoints";

// Shared by the bell and the browser-tab title, so both read one cached request.
export const bellQuery = {
  queryKey: ["notifications", "bell"],
  queryFn: async () => (await notifApi.list({ limit: 8 })).data,
  refetchInterval: 30000,
};
