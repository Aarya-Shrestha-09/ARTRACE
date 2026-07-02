import { useState, useEffect } from "react";
import { useUser } from "@clerk/react";
import { Link } from "wouter";
import Navbar from "@/components/Navbar";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  DollarSign, TrendingUp, Clock, CheckCircle, Download,
  BarChart3, ArrowUpRight, Wallet as WalletIcon, Receipt,
  RefreshCw, AlertCircle,
} from "lucide-react";
import { apiBase } from "@/lib/api-base";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, LineChart, Line,
} from "recharts";

interface WalletData {
  totalEarned: number;
  pendingBalance: number;
  availableBalance: number;
  platformFeesTotal: number;
  totalTransactions: number;
  monthly: Array<{ month: string; revenue: number; bookings: number }>;
  recentTransactions: Array<{ id: number; rentalId: number; amount: number; status: string; createdAt: string }>;
}

interface Transaction {
  id: number;
  rentalId: number;
  equipmentTitle: string;
  subtotal: number;
  depositAmount: number;
  platformFee: number;
  processingFee: number;
  shippingFee: number;
  taxAmount: number;
  totalAmount: number;
  status: string;
  depositRefunded: boolean;
  refundAmount?: number;
  createdAt: string;
}

function StatCard({ icon: Icon, label, value, sub, color = "primary" }: {
  icon: any; label: string; value: string; sub?: string; color?: string;
}) {
  const colors: Record<string, string> = {
    primary: "bg-primary/10 text-primary",
    green: "bg-green-100 text-green-600",
    amber: "bg-amber-100 text-amber-600",
    purple: "bg-purple-100 text-purple-600",
  };
  return (
    <div className="bg-card border rounded-2xl p-5">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-sm text-muted-foreground">{label}</p>
          <p className="text-2xl font-bold mt-1">{value}</p>
          {sub && <p className="text-xs text-muted-foreground mt-1">{sub}</p>}
        </div>
        <div className={`h-10 w-10 rounded-xl flex items-center justify-center ${colors[color] ?? colors.primary}`}>
          <Icon className="h-5 w-5" />
        </div>
      </div>
    </div>
  );
}

function statusBadge(status: string) {
  const map: Record<string, { label: string; variant: "default" | "secondary" | "destructive" | "outline" }> = {
    pending: { label: "Pending", variant: "secondary" },
    authorized: { label: "Authorized", variant: "secondary" },
    captured: { label: "Captured", variant: "default" },
    escrow: { label: "In Escrow", variant: "outline" },
    released: { label: "Released", variant: "default" },
    refunded: { label: "Refunded", variant: "destructive" },
    partially_refunded: { label: "Partial Refund", variant: "destructive" },
    failed: { label: "Failed", variant: "destructive" },
  };
  const { label, variant } = map[status] ?? { label: status, variant: "outline" };
  return <Badge variant={variant}>{label}</Badge>;
}

async function getAuthHeaders(clerkUser: any) {
  const token = await clerkUser?.getTokens().then((t: any[]) => t?.[0]?.token);
  return token ? { Authorization: `Bearer ${token}`, "Content-Type": "application/json" } : {};
}

export default function Wallet() {
  const { user: clerkUser } = useUser();
  const [wallet, setWallet] = useState<WalletData | null>(null);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [renterTxns, setRenterTxns] = useState<Transaction[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState("overview");

  useEffect(() => {
    if (!clerkUser) return;
    loadAll();
  }, [clerkUser]);

  async function loadAll() {
    setLoading(true);
    try {
      const headers = await getAuthHeaders(clerkUser);
      const [w, ownerTxns, renter] = await Promise.all([
        fetch(`${apiBase}/api/payments/wallet`, { headers }).then(r => r.json()),
        fetch(`${apiBase}/api/payments/transactions?role=owner`, { headers }).then(r => r.json()),
        fetch(`${apiBase}/api/payments/transactions?role=renter`, { headers }).then(r => r.json()),
      ]);
      setWallet(w);
      setTransactions(Array.isArray(ownerTxns) ? ownerTxns : []);
      setRenterTxns(Array.isArray(renter) ? renter : []);
    } finally {
      setLoading(false);
    }
  }

  async function downloadInvoice(txnId: number) {
    const headers = await getAuthHeaders(clerkUser);
    const res = await fetch(`${apiBase}/api/payments/invoice/${txnId}`, { headers });
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `lablink-invoice-${txnId}.pdf`;
    a.click();
    URL.revokeObjectURL(url);
  }

  const monthlyData = wallet?.monthly.map(m => ({
    ...m,
    month: m.month.slice(5), // "2024-06" → "06"
    revenue: Math.round(m.revenue * 100) / 100,
  })) ?? [];

  return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <div className="container mx-auto px-4 py-8 max-w-6xl">
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <WalletIcon className="h-6 w-6 text-primary" />
              Financial Dashboard
            </h1>
            <p className="text-muted-foreground text-sm mt-1">Earnings, payouts, and payment history</p>
          </div>
          <Button variant="outline" size="sm" onClick={loadAll} disabled={loading}>
            <RefreshCw className={`h-4 w-4 mr-2 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
        </div>

        {loading ? (
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {[1,2,3,4].map(i => <div key={i} className="bg-card border rounded-2xl p-5 h-28 animate-pulse" />)}
          </div>
        ) : (
          <>
            {/* Stat cards */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
              <StatCard
                icon={DollarSign}
                label="Total Earned"
                value={`$${(wallet?.totalEarned ?? 0).toFixed(2)}`}
                sub="Lifetime revenue"
                color="green"
              />
              <StatCard
                icon={Clock}
                label="Pending Balance"
                value={`$${(wallet?.pendingBalance ?? 0).toFixed(2)}`}
                sub="Held in escrow"
                color="amber"
              />
              <StatCard
                icon={CheckCircle}
                label="Available Payout"
                value={`$${(wallet?.availableBalance ?? 0).toFixed(2)}`}
                sub="Ready to withdraw"
                color="primary"
              />
              <StatCard
                icon={BarChart3}
                label="Total Bookings"
                value={String(wallet?.totalTransactions ?? 0)}
                sub="All time"
                color="purple"
              />
            </div>

            <Tabs value={activeTab} onValueChange={setActiveTab}>
              <TabsList className="mb-6">
                <TabsTrigger value="overview">Revenue Overview</TabsTrigger>
                <TabsTrigger value="owner">Owner Earnings</TabsTrigger>
                <TabsTrigger value="renter">Payment History</TabsTrigger>
              </TabsList>

              {/* Overview tab */}
              <TabsContent value="overview" className="space-y-6">
                <div className="bg-card border rounded-2xl p-6">
                  <h2 className="font-semibold mb-4 flex items-center gap-2">
                    <TrendingUp className="h-4 w-4 text-primary" />
                    Monthly Revenue (last 6 months)
                  </h2>
                  {monthlyData.length > 0 && monthlyData.some(m => m.revenue > 0) ? (
                    <ResponsiveContainer width="100%" height={240}>
                      <BarChart data={monthlyData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                        <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                        <YAxis tick={{ fontSize: 12 }} tickFormatter={v => `$${v}`} />
                        <Tooltip formatter={(v: number) => [`$${v.toFixed(2)}`, "Revenue"]} />
                        <Bar dataKey="revenue" fill="#2563eb" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  ) : (
                    <div className="h-48 flex flex-col items-center justify-center text-muted-foreground">
                      <BarChart3 className="h-10 w-10 mb-2 opacity-20" />
                      <p className="text-sm">No revenue data yet</p>
                      <p className="text-xs">Start renting out your equipment</p>
                    </div>
                  )}
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                  <div className="bg-card border rounded-2xl p-5">
                    <h3 className="font-semibold mb-3 flex items-center gap-2">
                      <Receipt className="h-4 w-4 text-primary" />
                      Recent Transactions
                    </h3>
                    {wallet?.recentTransactions.length === 0 ? (
                      <p className="text-sm text-muted-foreground">No transactions yet</p>
                    ) : (
                      <div className="space-y-2">
                        {wallet?.recentTransactions.slice(0, 5).map(t => (
                          <div key={t.id} className="flex items-center justify-between py-2 border-b last:border-0">
                            <div>
                              <div className="text-sm font-medium">Rental #{t.rentalId}</div>
                              <div className="text-xs text-muted-foreground">{new Date(t.createdAt).toLocaleDateString()}</div>
                            </div>
                            <div className="flex items-center gap-2">
                              {statusBadge(t.status)}
                              <span className="font-semibold text-sm text-green-600">+${t.amount.toFixed(2)}</span>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  <div className="bg-card border rounded-2xl p-5">
                    <h3 className="font-semibold mb-3">Payout Schedule</h3>
                    <div className="space-y-3">
                      <div className="flex items-start gap-3 p-3 bg-amber-50 rounded-xl">
                        <Clock className="h-4 w-4 text-amber-600 mt-0.5 shrink-0" />
                        <div>
                          <div className="text-sm font-medium text-amber-800">Escrow period</div>
                          <div className="text-xs text-amber-700">Funds held for 48hrs after equipment is returned and confirmed</div>
                        </div>
                      </div>
                      <div className="flex items-start gap-3 p-3 bg-green-50 rounded-xl">
                        <CheckCircle className="h-4 w-4 text-green-600 mt-0.5 shrink-0" />
                        <div>
                          <div className="text-sm font-medium text-green-800">Automatic payout</div>
                          <div className="text-xs text-green-700">Transferred to your bank account within 2-3 business days after release</div>
                        </div>
                      </div>
                      <div className="flex items-start gap-3 p-3 bg-blue-50 rounded-xl">
                        <AlertCircle className="h-4 w-4 text-blue-600 mt-0.5 shrink-0" />
                        <div>
                          <div className="text-sm font-medium text-blue-800">Platform fee</div>
                          <div className="text-xs text-blue-700">5% service fee is deducted before payout. You keep 95%.</div>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </TabsContent>

              {/* Owner earnings */}
              <TabsContent value="owner">
                <div className="bg-card border rounded-2xl overflow-hidden">
                  <div className="p-5 border-b flex items-center justify-between">
                    <h2 className="font-semibold">Owner Earnings</h2>
                    <Badge variant="outline">{transactions.length} transactions</Badge>
                  </div>
                  {transactions.length === 0 ? (
                    <div className="p-10 text-center text-muted-foreground">
                      <DollarSign className="h-10 w-10 mx-auto mb-2 opacity-20" />
                      <p>No earnings yet. List your equipment to start earning.</p>
                      <Link href="/equipment/new">
                        <Button className="mt-4" size="sm">List Equipment</Button>
                      </Link>
                    </div>
                  ) : (
                    <div className="divide-y">
                      {transactions.map(txn => (
                        <div key={txn.id} className="p-4 flex items-center gap-4">
                          <div className="h-10 w-10 rounded-xl bg-green-100 flex items-center justify-center shrink-0">
                            <ArrowUpRight className="h-5 w-5 text-green-600" />
                          </div>
                          <div className="flex-1 min-w-0">
                            <div className="font-medium text-sm truncate">{txn.equipmentTitle}</div>
                            <div className="text-xs text-muted-foreground">
                              Rental #{txn.rentalId} · {new Date(txn.createdAt).toLocaleDateString()}
                            </div>
                          </div>
                          <div className="flex items-center gap-3 shrink-0">
                            {statusBadge(txn.status)}
                            <div className="text-right">
                              <div className="font-semibold text-green-600">
                                +${(txn.subtotal - txn.platformFee).toFixed(2)}
                              </div>
                              <div className="text-xs text-muted-foreground">
                                of ${txn.subtotal.toFixed(2)}
                              </div>
                            </div>
                            <Button size="icon" variant="ghost" onClick={() => downloadInvoice(txn.id)}>
                              <Download className="h-4 w-4" />
                            </Button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </TabsContent>

              {/* Payment history (as renter) */}
              <TabsContent value="renter">
                <div className="bg-card border rounded-2xl overflow-hidden">
                  <div className="p-5 border-b flex items-center justify-between">
                    <h2 className="font-semibold">My Payments</h2>
                    <Badge variant="outline">{renterTxns.length} payments</Badge>
                  </div>
                  {renterTxns.length === 0 ? (
                    <div className="p-10 text-center text-muted-foreground">
                      <Receipt className="h-10 w-10 mx-auto mb-2 opacity-20" />
                      <p>No payments yet.</p>
                      <Link href="/browse">
                        <Button className="mt-4" size="sm">Browse Equipment</Button>
                      </Link>
                    </div>
                  ) : (
                    <div className="divide-y">
                      {renterTxns.map(txn => (
                        <div key={txn.id} className="p-4 flex items-center gap-4">
                          <div className="h-10 w-10 rounded-xl bg-primary/10 flex items-center justify-center shrink-0">
                            <CreditCard className="h-5 w-5 text-primary" />
                          </div>
                          <div className="flex-1 min-w-0">
                            <div className="font-medium text-sm truncate">{txn.equipmentTitle}</div>
                            <div className="text-xs text-muted-foreground">
                              Rental #{txn.rentalId} · {new Date(txn.createdAt).toLocaleDateString()}
                              {txn.depositRefunded && <span className="ml-2 text-green-600">· Deposit refunded</span>}
                              {txn.refundAmount && <span className="ml-2 text-orange-600">· Refunded ${txn.refundAmount.toFixed(2)}</span>}
                            </div>
                          </div>
                          <div className="flex items-center gap-3 shrink-0">
                            {statusBadge(txn.status)}
                            <div className="text-right">
                              <div className="font-semibold">-${txn.totalAmount.toFixed(2)}</div>
                              <div className="text-xs text-muted-foreground">incl. ${txn.depositAmount.toFixed(2)} deposit</div>
                            </div>
                            <Button size="icon" variant="ghost" onClick={() => downloadInvoice(txn.id)}>
                              <Download className="h-4 w-4" />
                            </Button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </TabsContent>
            </Tabs>
          </>
        )}
      </div>
    </div>
  );
}
