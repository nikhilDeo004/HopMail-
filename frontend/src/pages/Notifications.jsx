import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCheck } from "lucide-react";
import { useNavigate } from "react-router-dom";
import toast from "react-hot-toast";

import { notifApi } from "@/api/endpoints";
import { PageHeader } from "@/components/common/common";
import { Button, Card, Empty, ErrorBox, Spinner } from "@/components/ui/ui";


function formatDate(value) {
  if (!value) return "—";

  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}


export default function Notifications() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const query = useQuery({
    queryKey: ["notifications", "all"],
    queryFn: async () => (await notifApi.list({ limit: 100 })).data,
  });

  const refreshNotifications = () =>
    queryClient.invalidateQueries({ queryKey: ["notifications"] });

  const readMutation = useMutation({
    mutationFn: (id) => notifApi.read(id),
    onSuccess: refreshNotifications,
    onError: () => toast.error("Could not update the notification"),
  });

  const readAllMutation = useMutation({
    mutationFn: () => notifApi.readAll(),
    onSuccess: async () => {
      toast.success("All notifications marked as read");
      await refreshNotifications();
    },
    onError: () => toast.error("Could not mark notifications as read"),
  });

  const openNotification = async (notification) => {
    if (!notification.is_read) {
      try {
        await readMutation.mutateAsync(notification.id);
      } catch {
        return;
      }
    }

    if (notification.link) {
      navigate(notification.link);
    }
  };

  if (query.isLoading) return <Spinner />;

  const items = query.data?.items || [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Notifications"
        text={`${query.data?.unread || 0} unread notification${
          query.data?.unread === 1 ? "" : "s"
        }`}
      />

      <ErrorBox error={query.error || readMutation.error || readAllMutation.error} />

      <div className="flex justify-end">
        <Button
          type="button"
          loading={readAllMutation.isPending}
          disabled={!query.data?.unread}
          onClick={() => readAllMutation.mutate()}
        >
          <CheckCheck className="mr-2 h-4 w-4" />
          Mark all read
        </Button>
      </div>

      {items.length === 0 ? (
        query.data?.inapp_enabled === false ? (
          <Empty
            title="In-app notifications are off"
            text="Turn them on in Settings to see them here."
          />
        ) : (
          <Empty
            title="No notifications yet"
            text="Important and negative mail will show up here."
          />
        )
      ) : (
        <div className="space-y-3">
          {items.map((notification) => (
            <button
              key={notification.id}
              type="button"
              onClick={() => openNotification(notification)}
              className="block w-full text-left"
            >
              <Card
                className={
                  notification.is_read
                    ? "space-y-2 opacity-75"
                    : "space-y-2 border-brand"
                }
              >
                <div className="flex items-start justify-between gap-3">
                  <h2 className="font-medium">{notification.title}</h2>
                  {!notification.is_read && (
                    <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-brand" />
                  )}
                </div>

                {notification.body && (
                  <p className="text-sm text-muted">{notification.body}</p>
                )}

                <p className="text-xs text-muted">
                  {formatDate(notification.created_at)}
                </p>
              </Card>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}