import { useListRentals, useGetRenterSummary, useListFavorites } from "@workspace/api-client-react";
import Navbar from "@/components/Navbar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Link } from "wouter";
import { CalendarDays, Package, Heart, DollarSign, Clock, CheckCircle, XCircle } from "lucide-react";

const STATUS_COLORS: Record<string, string> = {
  pending: "bg-amber-100 text-amber-800",
  approved: "bg-blue-100 text-blue-800",
  active: "bg-emerald-100 text-emerald-800",
  completed: "bg-gray-100 text-gray-700",
  cancelled: "bg-red-100 text-red-700",
  rejected: "bg-red-100 text-red-700",
};

export default function Dashboard() {
  const { data: summary, isLoading: summaryLoading } = useGetRenterSummary();
  const { data: rentals, isLoading: rentalsLoading } = useListRentals({ role: "renter" });
  const { data: favorites } = useListFavorites();

  const upcoming = rentals?.filter(r => ["pending", "approved"].includes(r.status)) ?? [];
  const active = rentals?.filter(r => r.status === "active") ?? [];
  const past = rentals?.filter(r => ["completed", "cancelled", "rejected"].includes(r.status)) ?? [];

  return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <div className="container mx-auto px-4 py-8 max-w-5xl">
        <h1 className="text-2xl font-bold mb-6">My Dashboard</h1>

        {/* Summary cards */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
          {[
            { label: "Upcoming", value: summary?.upcomingRentals, icon: CalendarDays, color: "text-blue-600" },
            { label: "Active", value: summary?.activeRentals, icon: Package, color: "text-emerald-600" },
            { label: "Past Rentals", value: summary?.pastRentals, icon: CheckCircle, color: "text-gray-600" },
            { label: "Total Spent", value: summary ? `$${summary.totalSpent.toFixed(0)}` : null, icon: DollarSign, color: "text-primary" },
          ].map(({ label, value, icon: Icon, color }) => (
            <div key={label} className="bg-card border rounded-xl p-5">
              <div className="flex items-center gap-2 mb-2">
                <Icon className={`h-4 w-4 ${color}`} />
                <span className="text-xs text-muted-foreground uppercase tracking-wide font-medium">{label}</span>
              </div>
              {summaryLoading ? <Skeleton className="h-7 w-16" /> : (
                <div className="text-2xl font-bold">{value ?? 0}</div>
              )}
            </div>
          ))}
        </div>

        {/* Upcoming/active rentals */}
        <section className="mb-8">
          <h2 className="font-semibold text-lg mb-4">Upcoming & Active Rentals</h2>
          {rentalsLoading ? (
            <div className="space-y-3">
              {[1,2].map(i => <Skeleton key={i} className="h-24 rounded-xl" />)}
            </div>
          ) : upcoming.concat(active).length === 0 ? (
            <div className="bg-card border rounded-xl p-8 text-center text-muted-foreground">
              <CalendarDays className="h-10 w-10 mx-auto mb-3 opacity-30" />
              <p className="font-medium">No upcoming rentals</p>
              <Link href="/browse"><Button size="sm" className="mt-3">Browse Equipment</Button></Link>
            </div>
          ) : (
            <div className="space-y-3">
              {upcoming.concat(active).map(r => (
                <div key={r.id} className="bg-card border rounded-xl p-5 flex items-center gap-5">
                  {r.equipment?.imageUrls?.[0] ? (
                    <img src={r.equipment.imageUrls[0]} alt={r.equipment.title} className="h-16 w-20 object-cover rounded-lg shrink-0" />
                  ) : (
                    <div className="h-16 w-20 bg-muted rounded-lg shrink-0 flex items-center justify-center">
                      <Package className="h-6 w-6 text-muted-foreground opacity-40" />
                    </div>
                  )}
                  <div className="flex-1 min-w-0">
                    <div className="font-semibold truncate">{r.equipment?.title ?? "Equipment"}</div>
                    <div className="text-sm text-muted-foreground">{r.startDate} → {r.endDate} · {r.totalDays} days</div>
                    <div className="text-sm font-medium mt-0.5">${r.totalPrice.toFixed(2)}</div>
                  </div>
                  <div className="shrink-0">
                    <span className={`inline-block text-xs font-semibold px-2.5 py-1 rounded-full ${STATUS_COLORS[r.status]}`}>
                      {r.status.charAt(0).toUpperCase() + r.status.slice(1)}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Past rentals */}
        {past.length > 0 && (
          <section className="mb-8">
            <h2 className="font-semibold text-lg mb-4">Past Rentals</h2>
            <div className="space-y-3">
              {past.map(r => (
                <div key={r.id} className="bg-card border rounded-xl p-5 flex items-center gap-5 opacity-80">
                  <div className="flex-1 min-w-0">
                    <div className="font-semibold truncate">{r.equipment?.title ?? "Equipment"}</div>
                    <div className="text-sm text-muted-foreground">{r.startDate} → {r.endDate}</div>
                  </div>
                  <span className={`text-xs font-semibold px-2.5 py-1 rounded-full ${STATUS_COLORS[r.status]}`}>
                    {r.status.charAt(0).toUpperCase() + r.status.slice(1)}
                  </span>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Saved equipment */}
        {(favorites?.length ?? 0) > 0 && (
          <section>
            <h2 className="font-semibold text-lg mb-4">Saved Equipment</h2>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {favorites!.map(item => (
                <Link key={item.id} href={`/equipment/${item.id}`}>
                  <div className="bg-card border rounded-xl overflow-hidden hover:shadow-md transition-shadow cursor-pointer">
                    {item.imageUrls?.[0] ? (
                      <img src={item.imageUrls[0]} alt={item.title} className="h-32 w-full object-cover" />
                    ) : (
                      <div className="h-32 bg-muted flex items-center justify-center"><Package className="h-8 w-8 opacity-20" /></div>
                    )}
                    <div className="p-4">
                      <div className="font-medium text-sm truncate">{item.title}</div>
                      <div className="text-xs text-muted-foreground">${item.dailyRate}/day</div>
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          </section>
        )}
      </div>
    </div>
  );
}
