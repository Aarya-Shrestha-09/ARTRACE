import { Link } from "wouter";
import { Star, MapPin, Navigation, Info } from "lucide-react";
import { Badge } from "@/components/ui/badge";

interface EquipmentMapCardProps {
  equipment: any;
}

export function EquipmentMapCard({ equipment }: EquipmentMapCardProps) {
  return (
    <div className="w-[280px] overflow-hidden rounded-xl bg-card shadow-lg flex flex-col pointer-events-auto">
      {/* Image */}
      <div className="relative h-36 bg-muted">
        {equipment.imageUrls?.[0] ? (
          <img
            src={equipment.imageUrls[0]}
            alt={equipment.title}
            className="h-full w-full object-cover"
          />
        ) : (
          <div className="flex h-full w-full items-center justify-center text-3xl opacity-30">
            🔬
          </div>
        )}
        <div className="absolute bottom-2 left-2 flex gap-1">
          {equipment.verified && (
            <Badge className="bg-emerald-500/90 hover:bg-emerald-500 text-white text-[10px] px-1.5 py-0 h-auto">
              Verified
            </Badge>
          )}
        </div>
      </div>

      {/* Info */}
      <div className="p-3 flex flex-col flex-1">
        <div className="flex justify-between items-start gap-2 mb-1">
          <h3 className="font-semibold text-sm leading-snug line-clamp-2">
            {equipment.title}
          </h3>
          {(equipment.avgRating ?? 0) > 0 && (
            <div className="flex items-center gap-1 text-xs whitespace-nowrap shrink-0">
              <Star className="h-3 w-3 fill-amber-400 text-amber-400" />
              <span className="font-medium">{Number(equipment.avgRating).toFixed(1)}</span>
            </div>
          )}
        </div>

        <div className="text-xs text-muted-foreground flex flex-col gap-1 mb-3">
          {equipment.location && (
            <div className="flex items-center gap-1">
              <MapPin className="h-3 w-3 shrink-0" />
              <span className="truncate">{equipment.location}</span>
            </div>
          )}
          {equipment.distance != null && (
            <div className="flex items-center gap-1">
              <Navigation className="h-3 w-3 shrink-0" />
              <span>{equipment.distance} miles away</span>
              {equipment.estimatedDriveTime != null && (
                <span className="text-muted-foreground/60">
                  (~{equipment.estimatedDriveTime} min drive)
                </span>
              )}
            </div>
          )}
        </div>

        <div className="mt-auto flex items-center justify-between border-t pt-2">
          <div>
            <span className="font-bold text-sm">${equipment.dailyRate}</span>
            <span className="text-muted-foreground text-xs">/day</span>
          </div>
          <Link href={`/equipment/${equipment.id}`}>
            <span className="text-xs font-semibold text-primary hover:underline cursor-pointer">
              View details
            </span>
          </Link>
        </div>

        {equipment.locationVisibility !== "exact" && (
          <div className="mt-2 flex items-center gap-1 rounded bg-muted/50 px-2 py-1 text-[10px] text-muted-foreground">
            <Info className="h-3 w-3" /> Approximate location shown
          </div>
        )}
      </div>
    </div>
  );
}
