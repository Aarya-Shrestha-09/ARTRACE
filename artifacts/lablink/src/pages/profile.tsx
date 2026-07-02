import { useParams } from "wouter";
import { useGetUser, useGetUserEquipment, useGetUserTrustScore } from "@workspace/api-client-react";
import Navbar from "@/components/Navbar";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Link } from "wouter";
import {
  ShieldCheck, User, Package, Star, Building, Beaker,
  Mail, Award, Clock, MessageCircle, CheckCircle2, XCircle,
  TrendingUp,
} from "lucide-react";

function VerificationBadge({ level, institutionVerified, identityVerified }: {
  level: number; institutionVerified: boolean; identityVerified: boolean;
}) {
  const badges = [];
  badges.push(
    <span key="email" className="flex items-center gap-1 bg-emerald-100 text-emerald-700 text-xs font-semibold px-2.5 py-1 rounded-full">
      <Mail className="h-3 w-3" /> Email Verified
    </span>
  );
  if (institutionVerified) {
    badges.push(
      <span key="inst" className="flex items-center gap-1 bg-blue-100 text-blue-700 text-xs font-semibold px-2.5 py-1 rounded-full">
        <Building className="h-3 w-3" /> Institution Verified
      </span>
    );
  }
  if (identityVerified) {
    badges.push(
      <span key="id" className="flex items-center gap-1 bg-purple-100 text-purple-700 text-xs font-semibold px-2.5 py-1 rounded-full">
        <ShieldCheck className="h-3 w-3" /> Identity Verified
      </span>
    );
  }
  return <div className="flex flex-wrap gap-2">{badges}</div>;
}

const SCORE_ICON: Record<string, React.ReactNode> = {
  email_verified:    <Mail className="h-4 w-4" />,
  institution_verified: <Building className="h-4 w-4" />,
  identity_verified: <ShieldCheck className="h-4 w-4" />,
  completed_rentals: <Package className="h-4 w-4" />,
  positive_reviews:  <Star className="h-4 w-4" />,
  account_age:       <Clock className="h-4 w-4" />,
  response_rate:     <MessageCircle className="h-4 w-4" />,
};

const LEVEL_COLORS: Record<string, string> = {
  "Trusted Expert":         "text-emerald-600 bg-emerald-50 border-emerald-200",
  "Established Researcher": "text-blue-600 bg-blue-50 border-blue-200",
  "Active Member":          "text-amber-600 bg-amber-50 border-amber-200",
  "New Member":             "text-gray-600 bg-gray-50 border-gray-200",
};

const LEVEL_BAR: Record<string, string> = {
  "Trusted Expert":         "bg-emerald-500",
  "Established Researcher": "bg-blue-500",
  "Active Member":          "bg-amber-500",
  "New Member":             "bg-gray-400",
};

export default function Profile() {
  const { id } = useParams<{ id: string }>();
  const { data: user, isLoading } = useGetUser(id ?? "");
  const { data: equipment } = useGetUserEquipment(id ?? "", { query: { enabled: !!id } });
  const { data: trustScore } = useGetUserTrustScore(id ?? "", { query: { enabled: !!id } });

  if (isLoading) return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <div className="container mx-auto px-4 py-8 max-w-4xl space-y-6">
        <div className="flex gap-6">
          <Skeleton className="h-24 w-24 rounded-full" />
          <div className="space-y-3 flex-1">
            <Skeleton className="h-8 w-48" />
            <Skeleton className="h-4 w-64" />
            <Skeleton className="h-4 w-40" />
          </div>
        </div>
        <Skeleton className="h-48 rounded-2xl" />
      </div>
    </div>
  );

  if (!user) return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <div className="container mx-auto px-4 py-24 text-center text-muted-foreground">Profile not found.</div>
    </div>
  );

  const scorePercent = trustScore ? Math.round((trustScore.total / trustScore.maxPossible) * 100) : 0;
  const levelClass = LEVEL_COLORS[trustScore?.level ?? "New Member"] ?? LEVEL_COLORS["New Member"];
  const barClass = LEVEL_BAR[trustScore?.level ?? "New Member"] ?? LEVEL_BAR["New Member"];

  return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <div className="container mx-auto px-4 py-8 max-w-4xl space-y-6">

        {/* Profile header */}
        <div className="bg-card border rounded-2xl p-8">
          <div className="flex items-start gap-6 flex-wrap">
            {user.avatarUrl ? (
              <img src={user.avatarUrl} alt={user.name} className="h-20 w-20 rounded-full object-cover shrink-0 ring-4 ring-primary/10" />
            ) : (
              <div className="h-20 w-20 rounded-full bg-primary/10 flex items-center justify-center shrink-0">
                <User className="h-10 w-10 text-primary" />
              </div>
            )}
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-3 mb-2 flex-wrap">
                <h1 className="text-2xl font-bold">{user.name}</h1>
                {trustScore && (
                  <span className={`flex items-center gap-1.5 text-xs font-bold px-3 py-1 rounded-full border ${levelClass}`}>
                    <Award className="h-3 w-3" />
                    {trustScore.level}
                  </span>
                )}
              </div>

              <div className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-muted-foreground mb-3">
                {user.institution && (
                  <span className="flex items-center gap-1"><Building className="h-4 w-4" />{user.institution}</span>
                )}
                {user.department && <span>{user.department}</span>}
                {user.position && <span>· {user.position}</span>}
              </div>

              {user.researchInterests && (
                <div className="flex items-start gap-2 text-sm mb-4">
                  <Beaker className="h-4 w-4 mt-0.5 text-muted-foreground shrink-0" />
                  <span className="text-muted-foreground">{user.researchInterests}</span>
                </div>
              )}

              <VerificationBadge
                level={user.verificationLevel ?? 0}
                institutionVerified={user.institutionVerified ?? false}
                identityVerified={user.identityVerified ?? false}
              />

              <div className="flex items-center gap-5 mt-4 text-sm">
                <div className="flex items-center gap-1.5">
                  <Star className="h-4 w-4 fill-amber-400 text-amber-400" />
                  <span className="font-semibold">{user.reputationScore.toFixed(1)}</span>
                  <span className="text-muted-foreground">reputation</span>
                </div>
                {user.responseRate != null && (
                  <div className="flex items-center gap-1.5">
                    <MessageCircle className="h-4 w-4 text-muted-foreground" />
                    <span className="font-semibold">{user.responseRate}%</span>
                    <span className="text-muted-foreground">response rate</span>
                  </div>
                )}
                <div className="text-muted-foreground">
                  Member since {new Date(user.createdAt).toLocaleDateString("en-US", { month: "long", year: "numeric" })}
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Trust Score */}
        {trustScore && (
          <div className="bg-card border rounded-2xl p-6">
            <div className="flex items-center justify-between mb-5">
              <div className="flex items-center gap-3">
                <TrendingUp className="h-5 w-5 text-primary" />
                <h2 className="font-bold text-lg">Trust Score</h2>
              </div>
              <div className="text-right">
                <div className="text-3xl font-black text-primary leading-none">{trustScore.total}</div>
                <div className="text-xs text-muted-foreground">out of {trustScore.maxPossible}</div>
              </div>
            </div>

            {/* Progress bar */}
            <div className="h-3 bg-muted rounded-full overflow-hidden mb-6">
              <div
                className={`h-full rounded-full transition-all ${barClass}`}
                style={{ width: `${scorePercent}%` }}
              />
            </div>

            {/* Component breakdown */}
            <div className="space-y-3">
              {trustScore.components?.map((c: any) => (
                <div key={c.key} className="flex items-center gap-3">
                  <div className={`h-7 w-7 rounded-lg flex items-center justify-center shrink-0 ${c.achieved ? "bg-emerald-100 text-emerald-600" : "bg-muted text-muted-foreground"}`}>
                    {SCORE_ICON[c.key] ?? <CheckCircle2 className="h-4 w-4" />}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between text-sm">
                      <span className={`font-medium ${c.achieved ? "" : "text-muted-foreground"}`}>{c.label}</span>
                      <span className="text-xs font-mono text-muted-foreground">{c.score}/{c.max}</span>
                    </div>
                    <div className="text-xs text-muted-foreground truncate">{c.description}</div>
                  </div>
                  <div className="shrink-0">
                    {c.achieved
                      ? <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                      : <XCircle className="h-4 w-4 text-muted-foreground/40" />
                    }
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Equipment listings */}
        <div>
          <h2 className="font-bold text-lg mb-4">Equipment Listed by {user.name}</h2>
          {!equipment || equipment.length === 0 ? (
            <div className="bg-card border rounded-xl p-8 text-center text-muted-foreground">
              <Package className="h-10 w-10 mx-auto mb-3 opacity-30" />
              <p>No equipment listed yet.</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
              {equipment.map(item => (
                <Link key={item.id} href={`/equipment/${item.id}`}>
                  <div className="bg-card border rounded-xl overflow-hidden hover:shadow-md transition-shadow cursor-pointer group">
                    {item.imageUrls?.[0] ? (
                      <img src={item.imageUrls[0]} alt={item.title} className="h-40 w-full object-cover group-hover:scale-105 transition-transform" />
                    ) : (
                      <div className="h-40 bg-muted flex items-center justify-center">
                        <Package className="h-10 w-10 opacity-20" />
                      </div>
                    )}
                    <div className="p-4">
                      <div className="flex items-center gap-2 mb-1">
                        <div className="text-xs text-primary font-semibold uppercase tracking-wide">{item.category}</div>
                        {item.ownershipVerified && (
                          <span className="text-[10px] bg-emerald-100 text-emerald-700 font-semibold px-1.5 py-0.5 rounded-full flex items-center gap-0.5">
                            <ShieldCheck className="h-2.5 w-2.5" />Verified
                          </span>
                        )}
                      </div>
                      <div className="font-semibold text-sm truncate group-hover:text-primary transition-colors">{item.title}</div>
                      <div className="text-sm text-muted-foreground mt-1">${item.dailyRate}/day</div>
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
