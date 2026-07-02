import { useState } from "react";
import { useListFeaturedEquipment, useGetPlatformStats, useListCategories } from "@workspace/api-client-react";
import { Link, useLocation } from "wouter";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import Navbar from "@/components/Navbar";
import {
  Search, Star, MapPin, ShieldCheck, Heart,
  Microscope, FlaskConical, Cpu, Waves, Zap,
  Activity, ScanLine, Atom, Thermometer, Wind,
  BarChart3, Bot, Beaker, Dna,
} from "lucide-react";

const CATEGORY_ICONS: Record<string, React.ReactNode> = {
  "Microscopes":         <Microscope className="h-6 w-6" />,
  "Spectrometers":       <Waves className="h-6 w-6" />,
  "PCR Machines":        <Dna className="h-6 w-6" />,
  "Centrifuges":         <Activity className="h-6 w-6" />,
  "3D Printers":         <Bot className="h-6 w-6" />,
  "Laser Equipment":     <Zap className="h-6 w-6" />,
  "Oscilloscopes":       <BarChart3 className="h-6 w-6" />,
  "Robotics":            <Bot className="h-6 w-6" />,
  "Computing Hardware":  <Cpu className="h-6 w-6" />,
  "Environmental Sensors": <Wind className="h-6 w-6" />,
  "Imaging Systems":     <ScanLine className="h-6 w-6" />,
  "Medical Devices":     <Thermometer className="h-6 w-6" />,
  "Chemistry":           <Beaker className="h-6 w-6" />,
  "Biology":             <FlaskConical className="h-6 w-6" />,
  "AI Hardware":         <Cpu className="h-6 w-6" />,
  "Physics":             <Atom className="h-6 w-6" />,
};

const HOW_IT_WORKS = [
  {
    step: "1",
    title: "Search & Discover",
    desc: "Browse thousands of scientific instruments from universities, labs, and research institutions worldwide.",
  },
  {
    step: "2",
    title: "Request a Rental",
    desc: "Select your dates, submit a rental request, and get owner approval — usually within 24 hours.",
  },
  {
    step: "3",
    title: "Run Your Experiment",
    desc: "Pick up or receive the equipment, conduct your research, and return it in the same condition.",
  },
  {
    step: "4",
    title: "Review & Repeat",
    desc: "Leave a review after your rental. Build your reputation and unlock access to premium equipment.",
  },
];

export default function Home() {
  const [, setLocation] = useLocation();
  const [searchQuery, setSearchQuery] = useState("");

  const { data: featured, isLoading: featuredLoading } = useListFeaturedEquipment();
  const { data: stats } = useGetPlatformStats();
  const { data: categories } = useListCategories();

  function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    setLocation(`/browse${searchQuery ? `?search=${encodeURIComponent(searchQuery)}` : ""}`);
  }

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <Navbar />

      <main className="flex-1">
        {/* Hero */}
        <section className="relative bg-gradient-to-br from-primary via-blue-700 to-blue-900 text-white overflow-hidden">
          <div className="absolute inset-0 opacity-10" style={{backgroundImage:"url(\"data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%23ffffff' fill-opacity='1'%3E%3Cpath d='M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E\")"}} />
          <div className="relative container mx-auto px-4 py-28 text-center max-w-4xl">
            <Badge className="mb-6 bg-white/20 text-white border-white/30 text-sm px-4 py-1 font-medium">
              The Research Equipment Marketplace
            </Badge>
            <h1 className="text-5xl md:text-6xl font-extrabold tracking-tight mb-6 leading-tight">
              Rent World-Class<br />Scientific Equipment
            </h1>
            <p className="text-xl text-white/80 mb-10 max-w-2xl mx-auto">
              Access high-end instruments from top universities and research institutions. Monetize idle lab equipment. Advance science together.
            </p>

            {/* Search bar */}
            <form onSubmit={handleSearch} className="bg-white rounded-2xl shadow-2xl p-2 flex items-center gap-2 max-w-2xl mx-auto">
              <div className="flex-1 flex items-center gap-3 px-3">
                <Search className="h-5 w-5 text-muted-foreground shrink-0" />
                <input
                  type="text"
                  placeholder="Search microscopes, spectrometers, PCR machines..."
                  value={searchQuery}
                  onChange={e => setSearchQuery(e.target.value)}
                  className="flex-1 text-foreground placeholder:text-muted-foreground text-sm bg-transparent outline-none py-2"
                />
              </div>
              <Button type="submit" size="lg" className="rounded-xl px-6 shrink-0">
                Search
              </Button>
            </form>

            <p className="mt-5 text-white/60 text-sm">
              Popular: Confocal Microscope · NMR Spectrometer · Flow Cytometer · Electron Microscope
            </p>
          </div>
        </section>

        {/* Stats Bar */}
        <section className="bg-card border-b py-8">
          <div className="container mx-auto px-4">
            <div className="grid grid-cols-3 divide-x text-center">
              {[
                { label: "Active Listings", value: stats?.totalListings ?? "—" },
                { label: "Verified Researchers", value: stats?.totalUsers ?? "—" },
                { label: "Rentals Completed", value: stats?.totalRentals ?? "—" },
              ].map(s => (
                <div key={s.label} className="px-8">
                  <div className="text-3xl font-extrabold text-primary mb-1">{s.value}</div>
                  <div className="text-xs text-muted-foreground uppercase tracking-widest font-semibold">{s.label}</div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Categories */}
        {categories && categories.length > 0 && (
          <section className="py-16 container mx-auto px-4">
            <div className="flex items-end justify-between mb-10">
              <div>
                <p className="text-xs text-primary font-bold uppercase tracking-widest mb-2">Explore by type</p>
                <h2 className="text-3xl font-bold">Equipment Categories</h2>
              </div>
              <Link href="/browse">
                <Button variant="outline" size="sm">Browse all →</Button>
              </Link>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-4">
              {categories.slice(0, 12).map(cat => (
                <Link key={cat.id} href={`/browse?category=${encodeURIComponent(cat.name)}`}>
                  <div className="group flex flex-col items-center gap-3 p-5 rounded-2xl border bg-card hover:border-primary hover:shadow-md transition-all cursor-pointer text-center">
                    <div className="h-12 w-12 rounded-xl bg-primary/10 text-primary flex items-center justify-center group-hover:bg-primary group-hover:text-white transition-colors">
                      {CATEGORY_ICONS[cat.name] ?? <Microscope className="h-6 w-6" />}
                    </div>
                    <span className="text-xs font-semibold leading-tight">{cat.name}</span>
                    {cat.count > 0 && (
                      <span className="text-xs text-muted-foreground">{cat.count} listed</span>
                    )}
                  </div>
                </Link>
              ))}
            </div>
          </section>
        )}

        {/* Featured Equipment */}
        <section className="py-16 bg-slate-50 border-y">
          <div className="container mx-auto px-4">
            <div className="flex items-end justify-between mb-10">
              <div>
                <p className="text-xs text-primary font-bold uppercase tracking-widest mb-2">Hand-picked instruments</p>
                <h2 className="text-3xl font-bold">Featured Equipment</h2>
              </div>
              <Link href="/browse">
                <Button variant="outline" size="sm">View all →</Button>
              </Link>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
              {featuredLoading
                ? Array.from({ length: 3 }).map((_, i) => (
                    <div key={i} className="space-y-3">
                      <Skeleton className="h-56 rounded-2xl" />
                      <Skeleton className="h-4 w-2/3" />
                      <Skeleton className="h-4 w-1/2" />
                    </div>
                  ))
                : featured?.map(item => (
                    <Link key={item.id} href={`/equipment/${item.id}`}>
                      <div className="group bg-card rounded-2xl overflow-hidden border hover:shadow-xl transition-all duration-200 cursor-pointer">
                        <div className="relative h-56 bg-muted overflow-hidden">
                          {item.imageUrls?.[0] ? (
                            <img
                              src={item.imageUrls[0]}
                              alt={item.title}
                              className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                            />
                          ) : (
                            <div className="w-full h-full flex items-center justify-center">
                              <Microscope className="h-16 w-16 text-muted-foreground/30" />
                            </div>
                          )}
                          <button className="absolute top-3 right-3 h-8 w-8 rounded-full bg-white/90 flex items-center justify-center shadow hover:bg-white transition-colors">
                            <Heart className="h-4 w-4 text-muted-foreground" />
                          </button>
                          {item.verifiedOwner && (
                            <div className="absolute bottom-3 left-3">
                              <Badge className="bg-emerald-500 text-white text-xs gap-1">
                                <ShieldCheck className="h-3 w-3" /> Verified
                              </Badge>
                            </div>
                          )}
                        </div>
                        <div className="p-4">
                          <div className="text-xs text-primary font-bold uppercase tracking-wider mb-1">{item.category}</div>
                          <h3 className="font-bold text-base leading-snug mb-1 group-hover:text-primary transition-colors line-clamp-2">
                            {item.title}
                          </h3>
                          {item.location && (
                            <div className="flex items-center gap-1 text-xs text-muted-foreground mb-3">
                              <MapPin className="h-3 w-3" />{item.location}
                            </div>
                          )}
                          <div className="flex items-center justify-between">
                            <div>
                              <span className="font-bold text-base">${item.dailyRate}</span>
                              <span className="text-muted-foreground text-sm"> / day</span>
                            </div>
                            {(item.avgRating ?? 0) > 0 && (
                              <div className="flex items-center gap-1 text-sm">
                                <Star className="h-4 w-4 fill-amber-400 text-amber-400" />
                                <span className="font-semibold">{Number(item.avgRating).toFixed(1)}</span>
                              </div>
                            )}
                          </div>
                        </div>
                      </div>
                    </Link>
                  ))}
            </div>
          </div>
        </section>

        {/* How it works */}
        <section className="py-20 container mx-auto px-4 max-w-5xl">
          <div className="text-center mb-14">
            <p className="text-xs text-primary font-bold uppercase tracking-widest mb-2">Simple process</p>
            <h2 className="text-3xl font-bold">How LabLink Works</h2>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-8">
            {HOW_IT_WORKS.map(step => (
              <div key={step.step} className="text-center">
                <div className="h-14 w-14 rounded-2xl bg-primary text-white text-xl font-black flex items-center justify-center mx-auto mb-5 shadow-lg">
                  {step.step}
                </div>
                <h3 className="font-bold text-base mb-2">{step.title}</h3>
                <p className="text-sm text-muted-foreground leading-relaxed">{step.desc}</p>
              </div>
            ))}
          </div>
        </section>

        {/* CTA Banner */}
        <section className="py-20 bg-primary text-white text-center">
          <div className="container mx-auto px-4 max-w-2xl">
            <h2 className="text-3xl font-extrabold mb-4">Have equipment sitting idle?</h2>
            <p className="text-white/80 mb-8 text-lg">
              List your lab's instruments and earn revenue while advancing other researchers' work.
            </p>
            <div className="flex gap-4 justify-center">
              <Link href="/equipment/new">
                <Button size="lg" variant="secondary" className="font-semibold">
                  List Your Equipment
                </Button>
              </Link>
              <Link href="/browse">
                <Button size="lg" variant="outline" className="bg-transparent border-white text-white hover:bg-white hover:text-primary font-semibold">
                  Browse Equipment
                </Button>
              </Link>
            </div>
          </div>
        </section>
      </main>

      <footer className="bg-slate-900 text-slate-400 py-14">
        <div className="container mx-auto px-4 grid grid-cols-2 md:grid-cols-4 gap-10">
          <div className="col-span-2 md:col-span-1">
            <div className="flex items-center gap-2 text-white font-bold text-xl mb-4">
              <Microscope className="h-5 w-5 text-primary" />
              LabLink
            </div>
            <p className="text-sm leading-relaxed">Advancing science through shared resources and collaborative infrastructure.</p>
          </div>
          <div>
            <h4 className="text-white font-semibold mb-4 text-sm">Platform</h4>
            <ul className="space-y-2.5 text-sm">
              <li><Link href="/browse" className="hover:text-white transition-colors">Browse Equipment</Link></li>
              <li><Link href="/equipment/new" className="hover:text-white transition-colors">List Equipment</Link></li>
              <li><Link href="/dashboard" className="hover:text-white transition-colors">My Rentals</Link></li>
              <li><Link href="/owner-dashboard" className="hover:text-white transition-colors">Owner Dashboard</Link></li>
            </ul>
          </div>
          <div>
            <h4 className="text-white font-semibold mb-4 text-sm">Legal</h4>
            <ul className="space-y-2.5 text-sm">
              <li><a href="#" className="hover:text-white transition-colors">Terms of Service</a></li>
              <li><a href="#" className="hover:text-white transition-colors">Privacy Policy</a></li>
              <li><a href="#" className="hover:text-white transition-colors">Insurance</a></li>
            </ul>
          </div>
          <div>
            <h4 className="text-white font-semibold mb-4 text-sm">Support</h4>
            <ul className="space-y-2.5 text-sm">
              <li><a href="#" className="hover:text-white transition-colors">Help Center</a></li>
              <li><a href="#" className="hover:text-white transition-colors">Contact Us</a></li>
              <li><a href="#" className="hover:text-white transition-colors">Safety</a></li>
            </ul>
          </div>
        </div>
        <div className="container mx-auto px-4 mt-10 pt-6 border-t border-slate-800 text-center text-xs text-slate-600">
          © {new Date().getFullYear()} LabLink. All rights reserved.
        </div>
      </footer>
    </div>
  );
}
