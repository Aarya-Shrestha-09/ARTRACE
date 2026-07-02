import { useState, useEffect } from "react";
import { useLocation, useRoute } from "wouter";
import { useUser } from "@clerk/react";
import Navbar from "@/components/Navbar";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { useToast } from "@/hooks/use-toast";
import {
  CreditCard, Shield, Lock, CheckCircle, Loader2,
  Calendar, Package, MapPin, ChevronRight, Info,
} from "lucide-react";
import { apiBase } from "@/lib/api-base";

interface PricingBreakdown {
  dailyRate: number;
  totalDays: number;
  subtotal: number;
  weeklyDiscount: number;
  monthlyDiscount: number;
  effectiveRate: number;
  platformFee: number;
  platformFeeRate: number;
  processingFee: number;
  shippingFee: number;
  taxAmount: number;
  taxRate: number;
  depositAmount: number;
  couponDiscount: number;
  total: number;
  ownerReceives: number;
  startDate: string;
  endDate: string;
}

interface Equipment {
  id: number;
  title: string;
  category: string;
  manufacturer: string;
  location: string;
  imageUrls: string[];
  shippingAvailable: boolean;
}

interface Rental {
  id: number;
  equipmentId: number;
  startDate: string;
  endDate: string;
  totalDays: number;
  notes?: string;
  status: string;
}

function PriceRow({ label, value, sub, highlight, savings }: { label: string; value: string; sub?: string; highlight?: boolean; savings?: boolean }) {
  return (
    <div className={`flex items-center justify-between py-1.5 ${highlight ? "font-semibold text-base" : "text-sm"}`}>
      <span className={savings ? "text-green-600" : highlight ? "text-foreground" : "text-muted-foreground"}>
        {label}{sub && <span className="text-xs text-muted-foreground ml-1">({sub})</span>}
      </span>
      <span className={savings ? "text-green-600 font-medium" : highlight ? "text-foreground" : "text-foreground"}>
        {value}
      </span>
    </div>
  );
}

export default function Checkout() {
  const { user: clerkUser } = useUser();
  const [, params] = useRoute("/checkout/:rentalId");
  const [, setLocation] = useLocation();
  const { toast } = useToast();

  const rentalId = params ? parseInt(params.rentalId) : null;

  const [rental, setRental] = useState<Rental | null>(null);
  const [equipment, setEquipment] = useState<Equipment | null>(null);
  const [pricing, setPricing] = useState<PricingBreakdown | null>(null);
  const [loading, setLoading] = useState(true);
  const [paying, setPaying] = useState(false);
  const [paid, setPaid] = useState(false);
  const [shippingRequested, setShippingRequested] = useState(false);
  const [cardNumber, setCardNumber] = useState("4242 4242 4242 4242");
  const [expiry, setExpiry] = useState("12/28");
  const [cvc, setCvc] = useState("123");

  useEffect(() => {
    if (!rentalId) return;
    loadData();
  }, [rentalId]);

  useEffect(() => {
    if (!rental || !equipment) return;
    fetchPricing();
  }, [rental, equipment, shippingRequested]);

  async function loadData() {
    setLoading(true);
    try {
      const token = await clerkUser?.getTokens().then(t => t?.[0]?.token);
      const headers: Record<string, string> = { "Content-Type": "application/json" };
      if (token) headers["Authorization"] = `Bearer ${token}`;

      const [r1, r2] = await Promise.all([
        fetch(`${apiBase}/api/rentals/${rentalId}`, { headers }),
        fetch(`${apiBase}/api/rentals/${rentalId}`, { headers }),
      ]);
      const rentalData = await r1.json();
      setRental(rentalData);

      const equipRes = await fetch(`${apiBase}/api/equipment/${rentalData.equipmentId}`, { headers });
      const equipData = await equipRes.json();
      setEquipment(equipData);
    } catch {
      toast({ title: "Error", description: "Could not load checkout details.", variant: "destructive" });
    } finally {
      setLoading(false);
    }
  }

  async function fetchPricing() {
    if (!rental || !equipment) return;
    try {
      const params = new URLSearchParams({
        equipmentId: String(equipment.id),
        startDate: rental.startDate,
        endDate: rental.endDate,
        shipping: shippingRequested ? "true" : "false",
      });
      const res = await fetch(`${apiBase}/api/pricing/calculate?${params}`);
      const data = await res.json();
      setPricing(data);
    } catch { /* fail silently */ }
  }

  async function handlePay() {
    if (!rentalId) return;
    setPaying(true);
    try {
      const token = await clerkUser?.getTokens().then(t => t?.[0]?.token);
      const res = await fetch(`${apiBase}/api/payments/checkout`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({ rentalId, shippingRequested }),
      });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.error ?? "Payment failed");
      }
      setPaid(true);
      toast({ title: "Booking confirmed!", description: "Your payment was processed successfully." });
      setTimeout(() => setLocation("/dashboard"), 2000);
    } catch (err: any) {
      toast({ title: "Payment failed", description: err.message, variant: "destructive" });
    } finally {
      setPaying(false);
    }
  }

  if (paid) {
    return (
      <div className="min-h-screen bg-background">
        <Navbar />
        <div className="flex flex-col items-center justify-center min-h-[70vh] gap-4">
          <div className="h-20 w-20 rounded-full bg-green-100 flex items-center justify-center">
            <CheckCircle className="h-10 w-10 text-green-600" />
          </div>
          <h1 className="text-2xl font-bold text-foreground">Booking Confirmed!</h1>
          <p className="text-muted-foreground">Redirecting to your dashboard…</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <div className="container mx-auto px-4 py-8 max-w-5xl">
        <div className="flex items-center gap-2 text-sm text-muted-foreground mb-6">
          <span>Browse</span>
          <ChevronRight className="h-3 w-3" />
          <span>Equipment</span>
          <ChevronRight className="h-3 w-3" />
          <span className="text-foreground font-medium">Checkout</span>
        </div>

        <h1 className="text-2xl font-bold mb-8">Complete Your Booking</h1>

        {loading ? (
          <div className="flex items-center justify-center py-20">
            <Loader2 className="h-8 w-8 animate-spin text-primary" />
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-5 gap-8">
            {/* Left: Payment form */}
            <div className="lg:col-span-3 space-y-6">
              {/* Equipment summary */}
              <div className="bg-card border rounded-2xl p-5">
                <h2 className="font-semibold mb-4 flex items-center gap-2">
                  <Package className="h-4 w-4 text-primary" />
                  Equipment
                </h2>
                {equipment && (
                  <div className="flex gap-4">
                    {equipment.imageUrls?.[0] && (
                      <img
                        src={equipment.imageUrls[0]}
                        alt={equipment.title}
                        className="h-20 w-28 object-cover rounded-xl"
                      />
                    )}
                    <div>
                      <div className="font-semibold">{equipment.title}</div>
                      <div className="text-sm text-muted-foreground">{equipment.manufacturer}</div>
                      <div className="flex items-center gap-1 text-xs text-muted-foreground mt-1">
                        <MapPin className="h-3 w-3" />
                        {equipment.location}
                      </div>
                    </div>
                  </div>
                )}
              </div>

              {/* Dates */}
              {rental && (
                <div className="bg-card border rounded-2xl p-5">
                  <h2 className="font-semibold mb-4 flex items-center gap-2">
                    <Calendar className="h-4 w-4 text-primary" />
                    Rental Dates
                  </h2>
                  <div className="grid grid-cols-2 gap-4">
                    <div className="bg-muted rounded-xl p-4">
                      <div className="text-xs text-muted-foreground mb-1">Start</div>
                      <div className="font-semibold">{new Date(rental.startDate).toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric" })}</div>
                    </div>
                    <div className="bg-muted rounded-xl p-4">
                      <div className="text-xs text-muted-foreground mb-1">End</div>
                      <div className="font-semibold">{new Date(rental.endDate).toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric" })}</div>
                    </div>
                  </div>
                  <div className="mt-3 text-sm text-muted-foreground">{rental.totalDays} day rental</div>
                </div>
              )}

              {/* Shipping option */}
              {equipment?.shippingAvailable && (
                <div className="bg-card border rounded-2xl p-5">
                  <h2 className="font-semibold mb-3">Delivery Method</h2>
                  <div className="space-y-2">
                    <label className={`flex items-start gap-3 p-3 rounded-xl border cursor-pointer transition-colors ${!shippingRequested ? "border-primary bg-primary/5" : "border-border"}`}>
                      <input type="radio" checked={!shippingRequested} onChange={() => setShippingRequested(false)} className="mt-0.5" />
                      <div>
                        <div className="font-medium text-sm">Self pickup</div>
                        <div className="text-xs text-muted-foreground">Pick up from {equipment.location}</div>
                      </div>
                    </label>
                    <label className={`flex items-start gap-3 p-3 rounded-xl border cursor-pointer transition-colors ${shippingRequested ? "border-primary bg-primary/5" : "border-border"}`}>
                      <input type="radio" checked={shippingRequested} onChange={() => setShippingRequested(true)} className="mt-0.5" />
                      <div>
                        <div className="font-medium text-sm">Ship to my institution</div>
                        <div className="text-xs text-muted-foreground">+$45 flat rate • Fully insured</div>
                      </div>
                    </label>
                  </div>
                </div>
              )}

              {/* Payment details */}
              <div className="bg-card border rounded-2xl p-5">
                <h2 className="font-semibold mb-4 flex items-center gap-2">
                  <CreditCard className="h-4 w-4 text-primary" />
                  Payment Method
                </h2>
                <div className="space-y-3">
                  <div>
                    <label className="text-sm font-medium block mb-1.5">Card number</label>
                    <input
                      className="w-full border rounded-xl px-3 py-2.5 text-sm bg-background focus:outline-none focus:ring-2 focus:ring-primary"
                      value={cardNumber}
                      onChange={e => setCardNumber(e.target.value)}
                      placeholder="1234 5678 9012 3456"
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="text-sm font-medium block mb-1.5">Expiry</label>
                      <input
                        className="w-full border rounded-xl px-3 py-2.5 text-sm bg-background focus:outline-none focus:ring-2 focus:ring-primary"
                        value={expiry}
                        onChange={e => setExpiry(e.target.value)}
                        placeholder="MM/YY"
                      />
                    </div>
                    <div>
                      <label className="text-sm font-medium block mb-1.5">CVC</label>
                      <input
                        className="w-full border rounded-xl px-3 py-2.5 text-sm bg-background focus:outline-none focus:ring-2 focus:ring-primary"
                        value={cvc}
                        onChange={e => setCvc(e.target.value)}
                        placeholder="123"
                      />
                    </div>
                  </div>
                </div>

                <div className="mt-4 flex items-center gap-2 text-xs text-muted-foreground">
                  <Lock className="h-3 w-3" />
                  <span>256-bit SSL encrypted · Powered by Stripe</span>
                </div>

                <div className="mt-2 bg-amber-50 border border-amber-200 rounded-xl p-3 flex gap-2">
                  <Info className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
                  <p className="text-xs text-amber-700">
                    <strong>Test mode:</strong> This is a demonstration. Connect Stripe in production to process real payments.
                    Use card 4242 4242 4242 4242 to simulate.
                  </p>
                </div>
              </div>

              {/* Trust signals */}
              <div className="grid grid-cols-3 gap-3">
                {[
                  { icon: Shield, text: "Escrow protection" },
                  { icon: Lock, text: "Encrypted payment" },
                  { icon: CheckCircle, text: "Deposit refunded after return" },
                ].map(({ icon: Icon, text }) => (
                  <div key={text} className="bg-card border rounded-xl p-3 flex flex-col items-center gap-2 text-center">
                    <Icon className="h-5 w-5 text-primary" />
                    <span className="text-xs text-muted-foreground">{text}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Right: Price summary */}
            <div className="lg:col-span-2">
              <div className="bg-card border rounded-2xl p-5 sticky top-24">
                <h2 className="font-semibold mb-4">Price Summary</h2>

                {pricing ? (
                  <div className="space-y-1">
                    <PriceRow
                      label={`$${pricing.dailyRate}/day × ${pricing.totalDays} day${pricing.totalDays !== 1 ? "s" : ""}`}
                      value={`$${(pricing.dailyRate * pricing.totalDays).toFixed(2)}`}
                    />
                    {pricing.weeklyDiscount > 0 && (
                      <PriceRow label="Weekly discount" value={`-$${pricing.weeklyDiscount.toFixed(2)}`} savings />
                    )}
                    {pricing.monthlyDiscount > 0 && (
                      <PriceRow label="Monthly discount" value={`-$${pricing.monthlyDiscount.toFixed(2)}`} savings />
                    )}
                    <PriceRow label="Platform service fee" value={`$${pricing.platformFee.toFixed(2)}`} sub="5%" />
                    <PriceRow label="Payment processing" value={`$${pricing.processingFee.toFixed(2)}`} sub="2.9% + $0.30" />
                    {pricing.shippingFee > 0 && (
                      <PriceRow label="Shipping" value={`$${pricing.shippingFee.toFixed(2)}`} />
                    )}
                    {pricing.taxAmount > 0 && (
                      <PriceRow label="Tax" value={`$${pricing.taxAmount.toFixed(2)}`} sub={`${(pricing.taxRate * 100).toFixed(0)}%`} />
                    )}
                    <Separator className="my-3" />
                    <PriceRow label="Security deposit" value={`$${pricing.depositAmount.toFixed(2)}`} />
                    <div className="text-xs text-muted-foreground mt-1 mb-2">
                      Deposit is fully refunded after equipment return
                    </div>
                    <Separator className="my-3" />
                    <PriceRow label="Total charged today" value={`$${pricing.total.toFixed(2)}`} highlight />
                  </div>
                ) : (
                  <div className="space-y-2">
                    {[1,2,3,4].map(i => (
                      <div key={i} className="h-5 bg-muted rounded animate-pulse" />
                    ))}
                  </div>
                )}

                <Button
                  className="w-full mt-6"
                  size="lg"
                  onClick={handlePay}
                  disabled={paying || !pricing}
                >
                  {paying ? (
                    <><Loader2 className="h-4 w-4 mr-2 animate-spin" />Processing…</>
                  ) : (
                    <><Lock className="h-4 w-4 mr-2" />Confirm & Pay {pricing ? `$${pricing.total.toFixed(2)}` : ""}</>
                  )}
                </Button>

                <p className="text-xs text-center text-muted-foreground mt-3">
                  By confirming you agree to LabLink's <span className="underline cursor-pointer">Terms of Service</span> and <span className="underline cursor-pointer">Rental Policy</span>
                </p>

                {pricing && (
                  <div className="mt-4 bg-green-50 border border-green-200 rounded-xl p-3">
                    <div className="text-xs font-medium text-green-800">Owner receives</div>
                    <div className="text-sm font-bold text-green-700">${pricing.ownerReceives.toFixed(2)}</div>
                    <div className="text-xs text-green-600">after platform fees, held in escrow until return</div>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
