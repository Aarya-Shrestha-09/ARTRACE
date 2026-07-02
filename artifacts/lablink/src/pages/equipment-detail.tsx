import { useState } from "react";
import { useParams, useLocation } from "wouter";
import { useGetEquipment, useListEquipmentReviews, useGetEquipmentAvailability, useCreateRental, useAddFavorite, useRemoveFavorite, useListFavorites, getGetEquipmentQueryKey, getListEquipmentReviewsQueryKey, getGetEquipmentAvailabilityQueryKey } from "@workspace/api-client-react";
import { Show, useUser } from "@clerk/react";
import { useQueryClient } from "@tanstack/react-query";
import Navbar from "@/components/Navbar";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/hooks/use-toast";
import { Star, MapPin, Truck, User, Package, ShieldCheck, Heart, ChevronLeft, ChevronRight, Calendar } from "lucide-react";
import { Link } from "wouter";

export default function EquipmentDetail() {
  const { id } = useParams<{ id: string }>();
  const numId = parseInt(id ?? "0");
  const [, navigate] = useLocation();
  const { toast } = useToast();
  const qc = useQueryClient();
  const { user } = useUser();

  const [imgIdx, setImgIdx] = useState(0);
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const { data: equipment, isLoading } = useGetEquipment(numId, { query: { enabled: !!numId, queryKey: getGetEquipmentQueryKey(numId) } });
  const { data: reviews } = useListEquipmentReviews(numId, { query: { enabled: !!numId, queryKey: getListEquipmentReviewsQueryKey(numId) } });
  const { data: blocked } = useGetEquipmentAvailability(numId, { query: { enabled: !!numId, queryKey: getGetEquipmentAvailabilityQueryKey(numId) } });
  const { data: favorites } = useListFavorites();

  const createRental = useCreateRental();
  const addFav = useAddFavorite();
  const removeFav = useRemoveFavorite();

  const isFav = favorites?.some(f => f.id === numId) ?? false;
  const images = equipment?.imageUrls ?? [];
  const totalDays = startDate && endDate
    ? Math.max(1, Math.ceil((new Date(endDate).getTime() - new Date(startDate).getTime()) / 86400000))
    : 0;
  const totalCost = totalDays > 0 && equipment
    ? totalDays * equipment.dailyRate + equipment.depositAmount
    : 0;

  async function handleRent() {
    if (!startDate || !endDate) {
      toast({ title: "Select dates", description: "Please pick a start and end date." });
      return;
    }
    setSubmitting(true);
    try {
      await createRental.mutateAsync({ data: { equipmentId: numId, startDate, endDate, notes } });
      toast({ title: "Rental request sent!", description: "The owner will review your request." });
      navigate("/dashboard");
    } catch {
      toast({ title: "Error", description: "Could not submit rental request.", variant: "destructive" });
    } finally {
      setSubmitting(false);
    }
  }

  async function toggleFav() {
    if (isFav) {
      await removeFav.mutateAsync({ equipmentId: numId });
    } else {
      await addFav.mutateAsync({ equipmentId: numId });
    }
    qc.invalidateQueries({ queryKey: ["listFavorites"] });
  }

  if (isLoading) return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <div className="container mx-auto px-4 py-8 max-w-6xl">
        <Skeleton className="h-96 rounded-2xl mb-6" />
        <div className="grid grid-cols-3 gap-8">
          <div className="col-span-2 space-y-4">
            <Skeleton className="h-8 w-2/3" />
            <Skeleton className="h-4 w-1/3" />
            <Skeleton className="h-32" />
          </div>
          <Skeleton className="h-64 rounded-xl" />
        </div>
      </div>
    </div>
  );

  if (!equipment) return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <div className="container mx-auto px-4 py-24 text-center">
        <h2 className="text-2xl font-bold">Equipment not found</h2>
        <Link href="/browse"><Button className="mt-4">Back to Browse</Button></Link>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <div className="container mx-auto px-4 py-8 max-w-6xl">
        {/* Breadcrumb */}
        <div className="flex items-center gap-2 text-sm text-muted-foreground mb-6">
          <Link href="/browse" className="hover:text-primary">Browse</Link>
          <span>/</span>
          <span className="text-foreground">{equipment.title}</span>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Left: images + details */}
          <div className="lg:col-span-2 space-y-8">
            {/* Image gallery */}
            <div className="relative rounded-2xl overflow-hidden bg-muted aspect-video">
              {images.length > 0 ? (
                <img src={images[imgIdx]} alt={equipment.title} className="w-full h-full object-cover" />
              ) : (
                <div className="flex items-center justify-center h-full text-muted-foreground">
                  <Package className="h-20 w-20 opacity-20" />
                </div>
              )}
              {images.length > 1 && (
                <>
                  <button onClick={() => setImgIdx(i => (i - 1 + images.length) % images.length)}
                    className="absolute left-4 top-1/2 -translate-y-1/2 bg-black/50 text-white rounded-full p-2 hover:bg-black/70">
                    <ChevronLeft className="h-5 w-5" />
                  </button>
                  <button onClick={() => setImgIdx(i => (i + 1) % images.length)}
                    className="absolute right-4 top-1/2 -translate-y-1/2 bg-black/50 text-white rounded-full p-2 hover:bg-black/70">
                    <ChevronRight className="h-5 w-5" />
                  </button>
                  <div className="absolute bottom-4 left-1/2 -translate-x-1/2 flex gap-2">
                    {images.map((_, i) => (
                      <button key={i} onClick={() => setImgIdx(i)}
                        className={`h-2 w-2 rounded-full transition-all ${i === imgIdx ? "bg-white scale-125" : "bg-white/50"}`} />
                    ))}
                  </div>
                </>
              )}
              {equipment.verified && (
                <div className="absolute top-4 left-4 flex items-center gap-1 bg-emerald-600 text-white text-xs font-semibold px-3 py-1 rounded-full">
                  <ShieldCheck className="h-3 w-3" /> Verified
                </div>
              )}
            </div>

            {/* Title & badges */}
            <div>
              <div className="flex items-start justify-between gap-4">
                <div>
                  <Badge variant="secondary" className="mb-2">{equipment.category}</Badge>
                  <h1 className="text-3xl font-bold">{equipment.title}</h1>
                  {equipment.manufacturer && (
                    <p className="text-muted-foreground mt-1">{equipment.manufacturer} {equipment.modelNumber && `· ${equipment.modelNumber}`}</p>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  {equipment.avgRating != null && (
                    <div className="flex items-center gap-1 text-sm font-semibold">
                      <Star className="h-4 w-4 fill-amber-400 text-amber-400" />
                      {equipment.avgRating.toFixed(1)}
                      <span className="text-muted-foreground font-normal">({equipment.reviewCount})</span>
                    </div>
                  )}
                  <Show when="signed-in">
                    <button onClick={toggleFav} className="p-2 rounded-lg hover:bg-muted transition-colors">
                      <Heart className={`h-5 w-5 ${isFav ? "fill-red-500 text-red-500" : "text-muted-foreground"}`} />
                    </button>
                  </Show>
                </div>
              </div>

              <div className="flex flex-wrap gap-4 mt-4 text-sm text-muted-foreground">
                {equipment.location && <span className="flex items-center gap-1"><MapPin className="h-4 w-4" />{equipment.location}</span>}
                {equipment.shippingAvailable && <span className="flex items-center gap-1"><Truck className="h-4 w-4" />Shipping available</span>}
                {equipment.pickupAvailable && <span className="flex items-center gap-1"><Package className="h-4 w-4" />Pickup available</span>}
              </div>
            </div>

            {/* Description */}
            <div className="bg-card border rounded-xl p-6 space-y-4">
              <h2 className="font-bold text-lg">About this equipment</h2>
              <p className="text-muted-foreground leading-relaxed">{equipment.description}</p>
            </div>

            {/* Specs */}
            <div className="bg-card border rounded-xl p-6">
              <h2 className="font-bold text-lg mb-4">Specifications</h2>
              <div className="grid grid-cols-2 gap-4 text-sm">
                {[
                  ["Condition", equipment.condition],
                  ["Purchase Year", equipment.purchaseYear?.toString()],
                  ["Calibration", equipment.calibrationStatus],
                  ["Accessories", equipment.accessories],
                  ["Training Required", equipment.requiredTraining],
                ].filter(([, v]) => v).map(([label, value]) => (
                  <div key={String(label)}>
                    <div className="text-muted-foreground text-xs uppercase tracking-wide font-medium mb-1">{label}</div>
                    <div className="font-medium">{value}</div>
                  </div>
                ))}
              </div>
            </div>

            {/* Owner */}
            {equipment.owner && (
              <div className="bg-card border rounded-xl p-6">
                <h2 className="font-bold text-lg mb-4">About the owner</h2>
                <Link href={`/profile/${equipment.owner.id}`} className="flex items-center gap-4 hover:opacity-80">
                  {equipment.owner.avatarUrl ? (
                    <img src={equipment.owner.avatarUrl} alt={equipment.owner.name} className="h-12 w-12 rounded-full object-cover" />
                  ) : (
                    <div className="h-12 w-12 rounded-full bg-primary/10 flex items-center justify-center">
                      <User className="h-6 w-6 text-primary" />
                    </div>
                  )}
                  <div>
                    <div className="font-semibold flex items-center gap-2">
                      {equipment.owner.name}
                      {equipment.owner.verified && <ShieldCheck className="h-4 w-4 text-emerald-500" />}
                    </div>
                    {equipment.owner.institution && <div className="text-sm text-muted-foreground">{equipment.owner.institution}</div>}
                    <div className="text-sm text-muted-foreground">Rep score: {equipment.owner.reputationScore}/5</div>
                  </div>
                </Link>
              </div>
            )}

            {/* Reviews */}
            {reviews && reviews.length > 0 && (
              <div className="space-y-4">
                <h2 className="font-bold text-lg">Reviews ({reviews.length})</h2>
                <div className="space-y-4">
                  {reviews.map(r => (
                    <div key={r.id} className="bg-card border rounded-xl p-5">
                      <div className="flex items-center gap-3 mb-3">
                        <div className="h-8 w-8 rounded-full bg-primary/10 flex items-center justify-center text-xs font-bold text-primary">
                          {r.reviewer?.name?.[0] ?? "?"}
                        </div>
                        <div>
                          <div className="font-medium text-sm">{r.reviewer?.name ?? "Anonymous"}</div>
                          <div className="flex items-center gap-1">
                            {Array.from({ length: 5 }).map((_, i) => (
                              <Star key={i} className={`h-3 w-3 ${i < r.overallRating ? "fill-amber-400 text-amber-400" : "text-muted-foreground"}`} />
                            ))}
                          </div>
                        </div>
                        <div className="ml-auto text-xs text-muted-foreground">{new Date(r.createdAt).toLocaleDateString()}</div>
                      </div>
                      {r.comment && <p className="text-sm text-muted-foreground">{r.comment}</p>}
                      <div className="grid grid-cols-3 gap-2 mt-3 text-xs text-muted-foreground">
                        <span>Accuracy: {r.accuracyRating}/5</span>
                        <span>Condition: {r.conditionRating}/5</span>
                        <span>Communication: {r.communicationRating}/5</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Right: booking panel */}
          <div className="lg:col-span-1">
            <div className="sticky top-20 bg-card border rounded-2xl p-6 shadow-sm space-y-5">
              {/* Pricing */}
              <div>
                <div className="text-3xl font-bold">${equipment.dailyRate}<span className="text-base font-normal text-muted-foreground">/day</span></div>
                {equipment.weeklyRate && <div className="text-sm text-muted-foreground">${equipment.weeklyRate}/week</div>}
                {equipment.monthlyRate && <div className="text-sm text-muted-foreground">${equipment.monthlyRate}/month</div>}
                <div className="text-sm text-muted-foreground mt-1">+ ${equipment.depositAmount} deposit</div>
              </div>

              <Show when="signed-out">
                <Link href="/sign-in">
                  <Button className="w-full">Sign in to Request Rental</Button>
                </Link>
              </Show>

              <Show when="signed-in">
                <div className="space-y-3">
                  <div>
                    <label className="text-xs font-semibold text-muted-foreground uppercase tracking-wide block mb-1">Start Date</label>
                    <input type="date" value={startDate} onChange={e => setStartDate(e.target.value)}
                      min={new Date().toISOString().split("T")[0]}
                      className="w-full border rounded-lg px-3 py-2 text-sm bg-background focus:outline-none focus:ring-2 focus:ring-primary" />
                  </div>
                  <div>
                    <label className="text-xs font-semibold text-muted-foreground uppercase tracking-wide block mb-1">End Date</label>
                    <input type="date" value={endDate} onChange={e => setEndDate(e.target.value)}
                      min={startDate || new Date().toISOString().split("T")[0]}
                      className="w-full border rounded-lg px-3 py-2 text-sm bg-background focus:outline-none focus:ring-2 focus:ring-primary" />
                  </div>
                  <div>
                    <label className="text-xs font-semibold text-muted-foreground uppercase tracking-wide block mb-1">Notes (optional)</label>
                    <textarea value={notes} onChange={e => setNotes(e.target.value)} rows={2}
                      placeholder="Any questions or special requests..."
                      className="w-full border rounded-lg px-3 py-2 text-sm bg-background focus:outline-none focus:ring-2 focus:ring-primary resize-none" />
                  </div>

                  {totalDays > 0 && (
                    <div className="bg-muted rounded-lg p-3 text-sm space-y-1">
                      <div className="flex justify-between"><span className="text-muted-foreground">{totalDays} days × ${equipment.dailyRate}</span><span>${(totalDays * equipment.dailyRate).toFixed(2)}</span></div>
                      <div className="flex justify-between"><span className="text-muted-foreground">Deposit</span><span>${equipment.depositAmount}</span></div>
                      <div className="flex justify-between font-bold pt-1 border-t"><span>Total</span><span>${totalCost.toFixed(2)}</span></div>
                    </div>
                  )}

                  <Button className="w-full" onClick={handleRent} disabled={submitting}>
                    {submitting ? "Submitting..." : "Request Rental"}
                  </Button>

                  <Show when="signed-in">
                    {equipment.owner?.id !== user?.id && (
                      <Link href={`/messages`}>
                        <Button variant="outline" className="w-full">Message Owner</Button>
                      </Link>
                    )}
                  </Show>
                </div>
              </Show>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
