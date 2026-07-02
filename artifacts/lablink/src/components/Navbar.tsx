import { Link, useLocation } from "wouter";
import { Button } from "@/components/ui/button";
import { Show, UserButton, useUser } from "@clerk/react";
import { Microscope, Bell, MessageSquare, MapPin } from "lucide-react";
import { useGetNotificationsUnreadCount, useGetMessagesUnreadCount } from "@workspace/api-client-react";

function UnreadBadge({ count }: { count: number }) {
  if (count <= 0) return null;
  return (
    <span className="absolute -top-1 -right-1 h-4 min-w-4 px-0.5 rounded-full bg-red-500 text-white text-[10px] font-bold flex items-center justify-center leading-none">
      {count > 9 ? "9+" : count}
    </span>
  );
}

function NavBadges() {
  const { data: notifData } = useGetNotificationsUnreadCount({ query: { refetchInterval: 30000 } });
  const { data: msgData } = useGetMessagesUnreadCount({ query: { refetchInterval: 30000 } });

  return (
    <>
      <Link href="/notifications">
        <button className="relative p-2 rounded-lg hover:bg-muted transition-colors" aria-label="Notifications">
          <Bell className="h-5 w-5 text-muted-foreground" />
          <UnreadBadge count={notifData?.count ?? 0} />
        </button>
      </Link>
      <Link href="/messages">
        <button className="relative p-2 rounded-lg hover:bg-muted transition-colors" aria-label="Messages">
          <MessageSquare className="h-5 w-5 text-muted-foreground" />
          <UnreadBadge count={msgData?.count ?? 0} />
        </button>
      </Link>
    </>
  );
}

export default function Navbar() {
  const [location] = useLocation();

  function navLink(href: string, label: string) {
    const active = location === href;
    return (
      <Link href={href}>
        <button className={`px-3 py-1.5 rounded-md font-medium transition-colors hover:bg-muted text-sm ${active ? "text-primary" : "text-muted-foreground"}`}>
          {label}
        </button>
      </Link>
    );
  }

  return (
    <header className="sticky top-0 z-50 border-b bg-card/95 backdrop-blur-sm">
      <div className="container mx-auto px-4 h-14 flex items-center justify-between gap-4">
        <Link href="/" className="flex items-center gap-2 text-primary font-bold text-lg tracking-tight shrink-0">
          <Microscope className="h-5 w-5" />
          <span>LabLink</span>
        </Link>

        <nav className="hidden md:flex items-center gap-1 text-sm">
          {navLink("/browse", "Browse")}
          <Link href="/explore">
            <button className={`px-3 py-1.5 rounded-md font-medium transition-colors hover:bg-muted text-sm flex items-center gap-1.5 ${location === '/explore' ? "text-primary" : "text-muted-foreground"}`}>
              <MapPin className="h-4 w-4" /> Explore Nearby
            </button>
          </Link>
          <Show when="signed-in">
            {navLink("/dashboard", "My Rentals")}
            {navLink("/owner-dashboard", "My Listings")}
            {navLink("/wallet", "Wallet")}
          </Show>
        </nav>

        <div className="flex items-center gap-2">
          <Show when="signed-in">
            <NavBadges />
            <Link href="/equipment/new">
              <Button size="sm" variant="outline" className="hidden md:flex">List Equipment</Button>
            </Link>
            <UserButton afterSignOutUrl="/" />
          </Show>
          <Show when="signed-out">
            <Link href="/sign-in">
              <Button variant="ghost" size="sm">Sign In</Button>
            </Link>
            <Link href="/sign-up">
              <Button size="sm">Get Started</Button>
            </Link>
          </Show>
        </div>
      </div>
    </header>
  );
}
