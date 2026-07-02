import { useListRentals, useGetOwnerSummary, useGetCurrentUser, useGetUserEquipment, useApproveRental, useRejectRental, getListRentalsQueryKey, getGetOwnerSummaryQueryKey } from "@workspace/api-client-react";
import { useQueryClient } from "@tanstack/react-query";
import { useUser } from "@clerk/react";

import Navbar from "@/components/Navbar";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Link } from "wouter";
import { useToast } from "@/hooks/use-toast";
import { DollarSign, Package, Clock, CheckCircle, Star, PlusCircle } from "lucide-react";

const STATUS_COLORS: Record<string, string> = {
  pending: "bg-amber-100 text-amber-800",
  approved: "bg-blue-100 text-blue-800",
  active: "bg-emerald-100 text-emerald-800",
  completed: "bg-gray-100 text-gray-700",
  cancelled: "bg-red-100 text-red-700",
  rejected: "bg-red-100 text-red-700",
};

export default function OwnerDashboard() {
  const { user: clerkUser } = useUser();
  const { toast } = useToast();
  const qc = useQueryClient();

  const { data: summary, isLoading: summaryLoading } = useGetOwnerSummary();
  const { data: rentals, isLoading: rentalsLoading } = useListRentals({ role: "owner" });
  const { data: currentUser } = useGetCurrentUser();
  const { data: equipment } = useGetUserEquipment(currentUser?.id ?? "", {
    query: { enabled: !!currentUser?.id },
  });

  const approveRental = useApproveRental();
  const rejectRental = useRejectRental();

  const pending = rentals?.filter(r => r.status === "pending") ?? [];
  const active = rentals?.filter(r => ["approved", "active"].includes(r.status)) ?? [];

  async function handleApprove(id: number) {
    try {
      await approveRental.mutateAsync({ id });
      qc.invalidateQueries({ queryKey: getListRentalsQueryKey({ role: "owner" }) });
      qc.invalidateQueries({ queryKey: getGetOwnerSummaryQueryKey() });
      toast({ title: "Rental approved!" });
    } catch {
      toast({ title: "Error", variant: "destructive" });
    }
  }

  async function handleReject(id: number) {
    try {
      await rejectRental.mutateAsync({ id });
      qc.invalidateQueries({ queryKey: getListRentalsQueryKey({ role: "owner" }) });
      qc.invalidateQueries({ queryKey: getGetOwnerSummaryQueryKey() });
      toast({ title: "Rental rejected." });
    } catch {
      toast({ title: "Error", variant: "destructive" });
    }
  }

  return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <div className="container mx-auto px-4 py-8 max-w-5xl">
        <div className="flex items-center justify-between mb-6">
          <h1 className="text-2xl font-bold">Owner Dashboard</h1>
          <Link href="/equipment/new">
            <Button size="sm" className="gap-1.5">
              <PlusCircle className="h-4 w-4" />
              New Listing
            </Button>
          </Link>
        </div>

        {/* Summary */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
          {[
            { label: "Total Earnings", value: summary ? `$${summary.totalEarnings.toFixed(0)}` : null, icon: DollarSign, color: "text-emerald-600" },
            { label: "Listings", value: summary?.totalListings, icon: Package, color: "text-primary" },
            { label: "Pending Requests", value: summary?.pendingRequests, icon: Clock, color: "text-amber-600" },
            { label: "Avg Rating", value: summary?.avgRating != null ? summary.avgRating.toFixed(1) : "N/A", icon: Star, color: "text-amber-500" },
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

        {/* Pending requests */}
        {pending.length > 0 && (
          <section className="mb-8">
            <h2 className="font-semibold text-lg mb-4">Pending Requests <span className="bg-amber-100 text-amber-800 text-xs font-bold px-2 py-0.5 rounded-full ml-2">{pending.length}</span></h2>
            <div className="space-y-3">
              {pending.map(r => (
                <div key={r.id} className="bg-card border-2 border-amber-200 rounded-xl p-5 flex items-center gap-5">
                  <div className="flex-1 min-w-0">
                    <div className="font-semibold">{r.equipment?.title ?? "Equipment"}</div>
                    <div className="text-sm text-muted-foreground">
                      Requested by {r.renter?.name ?? "Unknown"} · {r.startDate} → {r.endDate} ({r.totalDays} days)
                    </div>
                    <div className="text-sm font-semibold text-primary mt-0.5">${r.totalPrice.toFixed(2)}</div>
                    {r.notes && <div className="text-xs text-muted-foreground mt-1 italic">"{r.notes}"</div>}
                  </div>
                  <div className="flex gap-2 shrink-0">
                    <Button size="sm" onClick={() => handleApprove(r.id)} disabled={approveRental.isPending}>Approve</Button>
                    <Button size="sm" variant="outline" onClick={() => handleReject(r.id)} disabled={rejectRental.isPending}>Reject</Button>
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Active rentals */}
        {active.length > 0 && (
          <section className="mb-8">
            <h2 className="font-semibold text-lg mb-4">Active Rentals</h2>
            <div className="space-y-3">
              {active.map(r => (
                <div key={r.id} className="bg-card border rounded-xl p-5 flex items-center gap-5">
                  <div className="flex-1">
                    <div className="font-semibold">{r.equipment?.title ?? "Equipment"}</div>
                    <div className="text-sm text-muted-foreground">
                      Rented by {r.renter?.name ?? "Unknown"} · {r.startDate} → {r.endDate}
                    </div>
                  </div>
                  <span className={`text-xs font-semibold px-2.5 py-1 rounded-full ${STATUS_COLORS[r.status]}`}>
                    {r.status.charAt(0).toUpperCase() + r.status.slice(1)}
                  </span>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* My listings */}
        <section>
          <h2 className="font-semibold text-lg mb-4">My Equipment</h2>
          {!equipment || equipment.length === 0 ? (
            <div className="bg-card border rounded-xl p-8 text-center text-muted-foreground">
              <Package className="h-10 w-10 mx-auto mb-3 opacity-30" />
              <p>No equipment listed yet.</p>
              <Link href="/equipment/new"><Button size="sm" className="mt-3">List Your First Item</Button></Link>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {equipment.map(item => (
                <div key={item.id} className="bg-card border rounded-xl p-5 flex gap-4 items-center">
                  {item.imageUrls?.[0] ? (
                    <img src={item.imageUrls[0]} alt={item.title} className="h-16 w-20 object-cover rounded-lg shrink-0" />
                  ) : (
                    <div className="h-16 w-20 bg-muted rounded-lg shrink-0 flex items-center justify-center">
                      <Package className="h-6 w-6 opacity-30" />
                    </div>
                  )}
                  <div className="flex-1 min-w-0">
                    <div className="font-semibold truncate">{item.title}</div>
                    <div className="text-xs text-muted-foreground">{item.category}</div>
                    <div className="text-sm font-medium">${item.dailyRate}/day</div>
                  </div>
                  <div className="flex flex-col gap-2 shrink-0">
                    <Link href={`/equipment/${item.id}`}>
                      <Button size="sm" variant="outline">View</Button>
                    </Link>
                    <Link href={`/equipment/${item.id}/edit`}>
                      <Button size="sm" variant="ghost">Edit</Button>
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
