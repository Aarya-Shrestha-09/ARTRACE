import { useState, useEffect } from "react";
import { useListEquipment, useListCategories } from "@workspace/api-client-react";
import { Link, useSearch } from "wouter";
import Navbar from "@/components/Navbar";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Search, Star, MapPin, Truck, Package, ShieldCheck,
  Heart, SlidersHorizontal, X, ChevronDown,
} from "lucide-react";

const PRICE_RANGES = [
  { label: "Any price", min: undefined, max: undefined },
  { label: "Under $50/day", min: undefined, max: 50 },
  { label: "$50–$200/day", min: 50, max: 200 },
  { label: "$200–$500/day", min: 200, max: 500 },
  { label: "$500+/day", min: 500, max: undefined },
];

export default function Browse() {
  const searchStr = useSearch();
  const params = new URLSearchParams(searchStr);

  const [search, setSearch] = useState(params.get("search") ?? "");
  const [draftSearch, setDraftSearch] = useState(params.get("search") ?? "");
  const [category, setCategory] = useState(params.get("category") ?? "");
  const [priceIdx, setPriceIdx] = useState(0);
  const [shippingOnly, setShippingOnly] = useState(false);
  const [verifiedOnly, setVerifiedOnly] = useState(false);
  const [showFilters, setShowFilters] = useState(false);

  useEffect(() => {
    const q = params.get("search") ?? "";
    const cat = params.get("category") ?? "";
    setSearch(q); setDraftSearch(q);
    setCategory(cat);
  }, [searchStr]);

  const selectedPrice = PRICE_RANGES[priceIdx];

  const { data: categories } = useListCategories();
  const { data: equipment, isLoading } = useListEquipment({
    search,
    category,
    minPrice: selectedPrice.min,
    maxPrice: selectedPrice.max,
    shippingAvailable: shippingOnly || undefined,
    verifiedOwner: verifiedOnly || undefined,
  });

  function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    setSearch(draftSearch);
  }

  function clearFilters() {
    setSearch(""); setDraftSearch(""); setCategory("");
    setPriceIdx(0); setShippingOnly(false); setVerifiedOnly(false);
  }

  const hasFilters = search || category || priceIdx !== 0 || shippingOnly || verifiedOnly;

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <Navbar />

      {/* Search bar strip */}
      <div className="border-b bg-card shadow-sm sticky top-14 z-40">
        <div className="container mx-auto px-4 py-3 flex items-center gap-3">
          <form onSubmit={handleSearch} className="flex-1 flex items-center gap-2 bg-muted rounded-xl px-4 py-2 max-w-lg">
            <Search className="h-4 w-4 text-muted-foreground shrink-0" />
            <input
              type="text"
              value={draftSearch}
              onChange={e => setDraftSearch(e.target.value)}
              placeholder="Search equipment, manufacturer, model..."
              className="flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground"
            />
            {draftSearch && (
              <button type="button" onClick={() => { setDraftSearch(""); setSearch(""); }}>
                <X className="h-3.5 w-3.5 text-muted-foreground hover:text-foreground" />
              </button>
            )}
          </form>

          <Button variant="outline" size="sm" className="gap-2 shrink-0" onClick={() => setShowFilters(v => !v)}>
            <SlidersHorizontal className="h-4 w-4" />
            Filters
            {hasFilters && <span className="h-2 w-2 rounded-full bg-primary" />}
          </Button>

          {/* Quick price filter */}
          <div className="relative hidden md:block">
            <select
              value={priceIdx}
              onChange={e => setPriceIdx(Number(e.target.value))}
              className="text-sm border rounded-lg pl-3 pr-8 py-2 bg-card appearance-none cursor-pointer focus:outline-none focus:ring-2 focus:ring-primary"
            >
              {PRICE_RANGES.map((r, i) => <option key={i} value={i}>{r.label}</option>)}
            </select>
            <ChevronDown className="absolute right-2 top-2.5 h-4 w-4 text-muted-foreground pointer-events-none" />
          </div>

          <label className="hidden md:flex items-center gap-2 text-sm cursor-pointer select-none shrink-0">
            <input type="checkbox" checked={shippingOnly} onChange={e => setShippingOnly(e.target.checked)} className="rounded" />
            Shipping
          </label>
          <label className="hidden md:flex items-center gap-2 text-sm cursor-pointer select-none shrink-0">
            <input type="checkbox" checked={verifiedOnly} onChange={e => setVerifiedOnly(e.target.checked)} className="rounded" />
            Verified
          </label>

          {hasFilters && (
            <Button variant="ghost" size="sm" onClick={clearFilters} className="text-muted-foreground gap-1">
              <X className="h-3.5 w-3.5" /> Clear
            </Button>
          )}
        </div>

        {/* Expanded filters panel */}
        {showFilters && (
          <div className="border-t bg-muted/30 py-4">
            <div className="container mx-auto px-4 grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div>
                <label className="text-xs font-semibold uppercase tracking-wide text-muted-foreground block mb-2">Price Range</label>
                <select
                  value={priceIdx}
                  onChange={e => setPriceIdx(Number(e.target.value))}
                  className="w-full text-sm border rounded-lg px-3 py-2 bg-card"
                >
                  {PRICE_RANGES.map((r, i) => <option key={i} value={i}>{r.label}</option>)}
                </select>
              </div>
              <div>
                <label className="text-xs font-semibold uppercase tracking-wide text-muted-foreground block mb-2">Filters</label>
                <div className="space-y-2">
                  <label className="flex items-center gap-2 text-sm cursor-pointer">
                    <input type="checkbox" checked={shippingOnly} onChange={e => setShippingOnly(e.target.checked)} className="rounded" />
                    Shipping available
                  </label>
                  <label className="flex items-center gap-2 text-sm cursor-pointer">
                    <input type="checkbox" checked={verifiedOnly} onChange={e => setVerifiedOnly(e.target.checked)} className="rounded" />
                    Verified owner
                  </label>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      <main className="flex-1 container mx-auto px-4 py-8 grid grid-cols-12 gap-8">
        {/* Sidebar — categories */}
        <aside className="col-span-12 md:col-span-3 lg:col-span-2">
          <h3 className="font-semibold text-sm uppercase tracking-wide text-muted-foreground mb-3">Category</h3>
          <div className="space-y-1">
            <button
              className={`block w-full text-left text-sm px-3 py-2 rounded-lg transition-colors font-medium ${!category ? "bg-primary text-primary-foreground" : "hover:bg-muted text-foreground"}`}
              onClick={() => setCategory("")}
            >
              All Equipment
            </button>
            {categories?.map(c => (
              <button
                key={c.id}
                className={`flex items-center justify-between w-full text-left text-sm px-3 py-2 rounded-lg transition-colors ${category === c.name ? "bg-primary text-primary-foreground font-medium" : "hover:bg-muted text-foreground"}`}
                onClick={() => setCategory(c.name)}
              >
                <span>{c.name}</span>
                <span className={`text-xs rounded-full px-1.5 ${category === c.name ? "bg-white/20 text-white" : "text-muted-foreground"}`}>{c.count}</span>
              </button>
            ))}
          </div>
        </aside>

        {/* Results */}
        <section className="col-span-12 md:col-span-9 lg:col-span-10">
          <div className="flex items-center justify-between mb-6">
            <div>
              <h1 className="text-xl font-bold">
                {category ? category : "All Equipment"}
                {search && <span className="text-muted-foreground font-normal text-base ml-2">for "{search}"</span>}
              </h1>
              {!isLoading && (
                <p className="text-sm text-muted-foreground mt-0.5">{equipment?.length ?? 0} listings available</p>
              )}
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-5">
            {isLoading
              ? Array.from({ length: 8 }).map((_, i) => (
                  <div key={i} className="space-y-3">
                    <Skeleton className="h-48 rounded-2xl" />
                    <Skeleton className="h-4 w-2/3" />
                    <Skeleton className="h-4 w-1/3" />
                    <Skeleton className="h-4 w-1/2" />
                  </div>
                ))
              : equipment?.map(item => (
                  <Link key={item.id} href={`/equipment/${item.id}`}>
                    <div className="group bg-card rounded-2xl overflow-hidden border hover:shadow-lg transition-all duration-200 cursor-pointer flex flex-col h-full">
                      {/* Image */}
                      <div className="relative h-48 bg-muted overflow-hidden">
                        {item.imageUrls?.[0] ? (
                          <img
                            src={item.imageUrls[0]}
                            alt={item.title}
                            className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                          />
                        ) : (
                          <div className="w-full h-full flex items-center justify-center text-muted-foreground/30 text-5xl select-none">
                            🔬
                          </div>
                        )}
                        {/* Heart */}
                        <button
                          className="absolute top-3 right-3 h-8 w-8 rounded-full bg-white/90 shadow flex items-center justify-center hover:bg-white transition-colors z-10"
                          onClick={e => e.preventDefault()}
                        >
                          <Heart className="h-4 w-4 text-muted-foreground" />
                        </button>
                        {/* Badges */}
                        <div className="absolute bottom-3 left-3 flex gap-1.5">
                          {item.verifiedOwner && (
                            <Badge className="bg-emerald-500 text-white text-[10px] px-1.5 py-0.5 gap-1 h-auto">
                              <ShieldCheck className="h-2.5 w-2.5" />Verified
                            </Badge>
                          )}
                          {item.shippingAvailable && (
                            <Badge variant="secondary" className="text-[10px] px-1.5 py-0.5 gap-1 h-auto">
                              <Truck className="h-2.5 w-2.5" />Ships
                            </Badge>
                          )}
                          {item.pickupAvailable && (
                            <Badge variant="secondary" className="text-[10px] px-1.5 py-0.5 gap-1 h-auto">
                              <Package className="h-2.5 w-2.5" />Pickup
                            </Badge>
                          )}
                        </div>
                      </div>

                      {/* Info */}
                      <div className="p-4 flex flex-col flex-1">
                        <div className="text-[10px] text-primary font-bold uppercase tracking-widest mb-1">{item.category}</div>
                        <h3 className="font-semibold text-sm leading-snug mb-1 line-clamp-2 group-hover:text-primary transition-colors">
                          {item.title}
                        </h3>
                        {item.location && (
                          <div className="flex items-center gap-1 text-xs text-muted-foreground mb-2">
                            <MapPin className="h-3 w-3" />{item.location}
                          </div>
                        )}
                        <div className="mt-auto flex items-center justify-between pt-2">
                          <div>
                            <span className="font-bold">${item.dailyRate}</span>
                            <span className="text-muted-foreground text-xs"> / day</span>
                          </div>
                          {(item.avgRating ?? 0) > 0 && (
                            <div className="flex items-center gap-1 text-xs text-muted-foreground">
                              <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
                              <span className="font-semibold text-foreground">{Number(item.avgRating).toFixed(1)}</span>
                              <span>({item.reviewCount})</span>
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  </Link>
                ))}
          </div>

          {!isLoading && equipment?.length === 0 && (
            <div className="text-center py-32">
              <div className="text-5xl mb-4">🔬</div>
              <h3 className="text-lg font-bold mb-2">No equipment found</h3>
              <p className="text-muted-foreground text-sm mb-6">Try broadening your search or adjusting filters.</p>
              <Button variant="outline" onClick={clearFilters}>Clear all filters</Button>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
