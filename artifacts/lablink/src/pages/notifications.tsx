import { useGetNotifications, useMarkNotificationRead, useMarkAllNotificationsRead, getGetNotificationsQueryKey, getGetNotificationsUnreadCountQueryKey } from "@workspace/api-client-react";
import { useQueryClient } from "@tanstack/react-query";
import Navbar from "@/components/Navbar";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Link } from "wouter";
import { Bell, CheckCheck, Package, MessageSquare, ShieldCheck, Star, Calendar, ArrowRight } from "lucide-react";

const TYPE_META: Record<string, { icon: React.ReactNode; color: string }> = {
  new_message:         { icon: <MessageSquare className="h-4 w-4" />, color: "bg-blue-100 text-blue-600" },
  rental_request:      { icon: <Package className="h-4 w-4" />, color: "bg-amber-100 text-amber-600" },
  rental_approved:     { icon: <Calendar className="h-4 w-4" />, color: "bg-emerald-100 text-emerald-600" },
  rental_rejected:     { icon: <Calendar className="h-4 w-4" />, color: "bg-red-100 text-red-600" },
  review_reminder:     { icon: <Star className="h-4 w-4" />, color: "bg-purple-100 text-purple-600" },
  verification_update: { icon: <ShieldCheck className="h-4 w-4" />, color: "bg-emerald-100 text-emerald-600" },
  return_reminder:     { icon: <Calendar className="h-4 w-4" />, color: "bg-orange-100 text-orange-600" },
};

function timeAgo(iso: string) {
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  return `${days}d ago`;
}

export default function Notifications() {
  const qc = useQueryClient();
  const { data: notifications, isLoading } = useGetNotifications();
  const { mutateAsync: markRead } = useMarkNotificationRead();
  const { mutateAsync: markAllRead } = useMarkAllNotificationsRead();

  async function handleMarkRead(id: number) {
    await markRead({ id });
    qc.invalidateQueries({ queryKey: getGetNotificationsQueryKey() });
    qc.invalidateQueries({ queryKey: getGetNotificationsUnreadCountQueryKey() });
  }

  async function handleMarkAllRead() {
    await markAllRead({});
    qc.invalidateQueries({ queryKey: getGetNotificationsQueryKey() });
    qc.invalidateQueries({ queryKey: getGetNotificationsUnreadCountQueryKey() });
  }

  const unreadCount = notifications?.filter(n => !n.read).length ?? 0;

  return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <div className="container mx-auto px-4 py-8 max-w-2xl">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <Bell className="h-6 w-6" /> Notifications
            </h1>
            {unreadCount > 0 && (
              <p className="text-sm text-muted-foreground mt-0.5">{unreadCount} unread</p>
            )}
          </div>
          {unreadCount > 0 && (
            <Button variant="outline" size="sm" onClick={handleMarkAllRead} className="gap-2">
              <CheckCheck className="h-4 w-4" /> Mark all read
            </Button>
          )}
        </div>

        {isLoading ? (
          <div className="space-y-3">
            {Array.from({ length: 5 }).map((_, i) => (
              <div key={i} className="flex gap-4 p-4 border rounded-xl">
                <Skeleton className="h-10 w-10 rounded-full shrink-0" />
                <div className="flex-1 space-y-2">
                  <Skeleton className="h-4 w-1/2" />
                  <Skeleton className="h-3 w-3/4" />
                </div>
              </div>
            ))}
          </div>
        ) : !notifications || notifications.length === 0 ? (
          <div className="text-center py-24 text-muted-foreground">
            <Bell className="h-12 w-12 mx-auto mb-4 opacity-20" />
            <h3 className="font-semibold text-base mb-1">No notifications yet</h3>
            <p className="text-sm">We'll notify you about rental requests, messages, and more.</p>
          </div>
        ) : (
          <div className="space-y-2">
            {notifications.map(n => {
              const meta = TYPE_META[n.type] ?? { icon: <Bell className="h-4 w-4" />, color: "bg-gray-100 text-gray-600" };
              return (
                <div
                  key={n.id}
                  className={`flex items-start gap-4 p-4 rounded-xl border transition-colors cursor-pointer ${!n.read ? "bg-blue-50/50 border-blue-100" : "bg-card hover:bg-muted/50"}`}
                  onClick={() => !n.read && handleMarkRead(n.id)}
                >
                  <div className={`h-10 w-10 rounded-full flex items-center justify-center shrink-0 ${meta.color}`}>
                    {meta.icon}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-start justify-between gap-2">
                      <p className={`text-sm font-semibold leading-snug ${!n.read ? "text-foreground" : "text-muted-foreground"}`}>
                        {n.title}
                      </p>
                      <span className="text-xs text-muted-foreground whitespace-nowrap shrink-0">{timeAgo(n.createdAt)}</span>
                    </div>
                    <p className="text-sm text-muted-foreground mt-0.5 line-clamp-2">{n.body}</p>
                    {n.link && (
                      <Link href={n.link}>
                        <button className="text-xs text-primary font-medium mt-1.5 flex items-center gap-1 hover:underline">
                          View <ArrowRight className="h-3 w-3" />
                        </button>
                      </Link>
                    )}
                  </div>
                  {!n.read && (
                    <div className="h-2.5 w-2.5 rounded-full bg-blue-500 shrink-0 mt-1.5" />
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
