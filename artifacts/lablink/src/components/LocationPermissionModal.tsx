import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { MapPin, Navigation, Crosshair, Map, Info, X } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";

interface LocationPermissionModalProps {
  isOpen: boolean;
  onSharePrecise: () => void;
  onShareApproximate: () => void;
  onManualSearch: (address: string) => void;
  onDecline: () => void;
  isLoading?: boolean;
}

export function LocationPermissionModal({
  isOpen,
  onSharePrecise,
  onShareApproximate,
  onManualSearch,
  onDecline,
  isLoading = false,
}: LocationPermissionModalProps) {
  const [manualAddress, setManualAddress] = useState("");
  const [showManualInput, setShowManualInput] = useState(false);
  const [showInfo, setShowInfo] = useState(false);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm">
      <motion.div
        initial={{ opacity: 0, scale: 0.95, y: 20 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        exit={{ opacity: 0, scale: 0.95, y: 20 }}
        className="w-full max-w-md overflow-hidden rounded-2xl bg-card shadow-2xl"
      >
        <div className="bg-primary/5 p-6 text-center">
          <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-primary/10 text-primary">
            <Map className="h-8 w-8" />
          </div>
          <h2 className="mb-2 text-xl font-bold">Discover Equipment Nearby</h2>
          <p className="text-sm text-muted-foreground">
            Share your location to find research equipment available for rent near you.
          </p>
        </div>

        <div className="p-6 space-y-3">
          {!showManualInput ? (
            <>
              <Button
                variant="outline"
                className="w-full justify-start gap-3 h-auto py-3 px-4 border-primary/20 hover:border-primary/50 hover:bg-primary/5"
                onClick={onSharePrecise}
                disabled={isLoading}
              >
                <Crosshair className="h-5 w-5 text-primary" />
                <div className="text-left">
                  <div className="font-semibold text-sm">Share Precise Location</div>
                  <div className="text-xs text-muted-foreground">Best for finding local pickups</div>
                </div>
              </Button>

              <Button
                variant="outline"
                className="w-full justify-start gap-3 h-auto py-3 px-4"
                onClick={onShareApproximate}
                disabled={isLoading}
              >
                <Navigation className="h-5 w-5 text-muted-foreground" />
                <div className="text-left">
                  <div className="font-semibold text-sm">Share Approximate Location</div>
                  <div className="text-xs text-muted-foreground">City or neighborhood level</div>
                </div>
              </Button>

              <Button
                variant="outline"
                className="w-full justify-start gap-3 h-auto py-3 px-4"
                onClick={() => setShowManualInput(true)}
                disabled={isLoading}
              >
                <MapPin className="h-5 w-5 text-muted-foreground" />
                <div className="text-left">
                  <div className="font-semibold text-sm">Search Manually</div>
                  <div className="text-xs text-muted-foreground">Enter a city, ZIP, or institution</div>
                </div>
              </Button>
            </>
          ) : (
            <div className="space-y-4">
              <div className="flex items-center gap-2">
                <Button variant="ghost" size="icon" onClick={() => setShowManualInput(false)}>
                  <X className="h-4 w-4" />
                </Button>
                <h3 className="font-semibold text-sm">Enter Location</h3>
              </div>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (manualAddress.trim()) onManualSearch(manualAddress);
                }}
                className="flex gap-2"
              >
                <Input
                  autoFocus
                  placeholder="e.g. Cambridge, MA"
                  value={manualAddress}
                  onChange={(e) => setManualAddress(e.target.value)}
                  disabled={isLoading}
                />
                <Button type="submit" disabled={!manualAddress.trim() || isLoading}>
                  Search
                </Button>
              </form>
            </div>
          )}

          <div className="pt-2 flex flex-col gap-2">
            <Button
              variant="ghost"
              className="w-full text-muted-foreground"
              onClick={onDecline}
              disabled={isLoading}
            >
              Skip & Browse All
            </Button>
          </div>

          <div className="mt-4 border-t pt-4">
            <button
              className="flex w-full items-center justify-between text-xs text-muted-foreground hover:text-foreground"
              onClick={() => setShowInfo(!showInfo)}
            >
              <span className="flex items-center gap-1">
                <Info className="h-3 w-3" /> Privacy protected
              </span>
              <span>{showInfo ? "Hide info" : "Learn more"}</span>
            </button>
            <AnimatePresence>
              {showInfo && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: "auto", opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  className="overflow-hidden"
                >
                  <p className="mt-2 text-xs text-muted-foreground leading-relaxed">
                    Your exact location is never shared with equipment owners before a booking is confirmed. We only use your location to calculate distances to available equipment.
                  </p>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </div>
      </motion.div>
    </div>
  );
}
