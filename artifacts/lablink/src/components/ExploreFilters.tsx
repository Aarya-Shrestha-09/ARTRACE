import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { X } from "lucide-react";
import { ScrollArea } from "@/components/ui/scroll-area";
import { DistanceSlider } from "./DistanceSlider";

export interface FilterState {
  category: string;
  discipline: string;
  institution: string;
  minPrice: number | "";
  maxPrice: number | "";
  shipping: boolean;
  pickup: boolean;
  verified: boolean;
  calibrated: boolean;
  radius: number;
}

interface ExploreFiltersProps {
  filters: FilterState;
  setFilters: React.Dispatch<React.SetStateAction<FilterState>>;
  categories: { name: string; count: number }[];
  onClose?: () => void;
  activeCount: number;
}

export function ExploreFilters({ filters, setFilters, categories, onClose, activeCount }: ExploreFiltersProps) {
  const updateFilter = (key: keyof FilterState, value: any) => {
    setFilters(prev => ({ ...prev, [key]: value }));
  };

  const clearAll = () => {
    setFilters({
      category: "",
      discipline: "",
      institution: "",
      minPrice: "",
      maxPrice: "",
      shipping: false,
      pickup: false,
      verified: false,
      calibrated: false,
      radius: 25,
    });
  };

  return (
    <div className="flex flex-col h-full bg-card border-r">
      <div className="p-4 border-b flex items-center justify-between sticky top-0 bg-card z-10">
        <div className="flex items-center gap-2">
          <h2 className="font-semibold">Filters</h2>
          {activeCount > 0 && (
            <Badge variant="secondary" className="px-1.5 min-w-[20px] justify-center">{activeCount}</Badge>
          )}
        </div>
        <div className="flex items-center gap-2">
          {activeCount > 0 && (
            <Button variant="ghost" size="sm" onClick={clearAll} className="h-8 text-xs text-muted-foreground">
              Clear all
            </Button>
          )}
          {onClose && (
            <Button variant="ghost" size="icon" onClick={onClose} className="h-8 w-8 md:hidden">
              <X className="h-4 w-4" />
            </Button>
          )}
        </div>
      </div>

      <ScrollArea className="flex-1 p-4">
        <div className="space-y-6 pb-20">
          
          {/* Distance */}
          <div>
            <DistanceSlider 
              value={filters.radius} 
              onChange={(val) => updateFilter("radius", val)} 
            />
          </div>

          <div className="h-px bg-border my-4" />

          {/* Category */}
          <div>
            <label className="text-sm font-semibold mb-3 block">Category</label>
            <div className="space-y-2">
              <label className="flex items-center gap-2 cursor-pointer">
                <Checkbox 
                  checked={filters.category === ""} 
                  onCheckedChange={() => updateFilter("category", "")} 
                />
                <span className="text-sm font-medium">All Categories</span>
              </label>
              {categories.map(c => (
                <label key={c.name} className="flex items-center gap-2 cursor-pointer">
                  <Checkbox 
                    checked={filters.category === c.name} 
                    onCheckedChange={() => updateFilter("category", filters.category === c.name ? "" : c.name)} 
                  />
                  <span className="text-sm text-muted-foreground flex-1">{c.name}</span>
                  <span className="text-xs text-muted-foreground/60">{c.count}</span>
                </label>
              ))}
            </div>
          </div>

          <div className="h-px bg-border my-4" />

          {/* Price Range */}
          <div>
            <label className="text-sm font-semibold mb-3 block">Price Range (/day)</label>
            <div className="flex items-center gap-2">
              <div className="relative flex-1">
                <span className="absolute left-2 top-2.5 text-muted-foreground text-sm">$</span>
                <Input 
                  type="number" 
                  placeholder="Min" 
                  className="pl-6" 
                  value={filters.minPrice}
                  onChange={(e) => updateFilter("minPrice", e.target.value ? Number(e.target.value) : "")}
                />
              </div>
              <span className="text-muted-foreground">-</span>
              <div className="relative flex-1">
                <span className="absolute left-2 top-2.5 text-muted-foreground text-sm">$</span>
                <Input 
                  type="number" 
                  placeholder="Max" 
                  className="pl-6" 
                  value={filters.maxPrice}
                  onChange={(e) => updateFilter("maxPrice", e.target.value ? Number(e.target.value) : "")}
                />
              </div>
            </div>
          </div>

          <div className="h-px bg-border my-4" />

          {/* Logistics & Quality */}
          <div>
            <label className="text-sm font-semibold mb-3 block">Logistics & Quality</label>
            <div className="space-y-3">
              <label className="flex items-start gap-2 cursor-pointer">
                <Checkbox 
                  checked={filters.shipping} 
                  onCheckedChange={(checked) => updateFilter("shipping", !!checked)} 
                  className="mt-0.5"
                />
                <div className="flex flex-col">
                  <span className="text-sm font-medium">Shipping Available</span>
                  <span className="text-xs text-muted-foreground">Owner ships to you</span>
                </div>
              </label>

              <label className="flex items-start gap-2 cursor-pointer">
                <Checkbox 
                  checked={filters.pickup} 
                  onCheckedChange={(checked) => updateFilter("pickup", !!checked)} 
                  className="mt-0.5"
                />
                <div className="flex flex-col">
                  <span className="text-sm font-medium">Local Pickup</span>
                  <span className="text-xs text-muted-foreground">You can pick it up</span>
                </div>
              </label>

              <label className="flex items-start gap-2 cursor-pointer">
                <Checkbox 
                  checked={filters.verified} 
                  onCheckedChange={(checked) => updateFilter("verified", !!checked)} 
                  className="mt-0.5"
                />
                <div className="flex flex-col">
                  <span className="text-sm font-medium text-emerald-600 dark:text-emerald-500">Verified Equipment</span>
                  <span className="text-xs text-muted-foreground">Quality & safety verified</span>
                </div>
              </label>
              
              <label className="flex items-start gap-2 cursor-pointer">
                <Checkbox 
                  checked={filters.calibrated} 
                  onCheckedChange={(checked) => updateFilter("calibrated", !!checked)} 
                  className="mt-0.5"
                />
                <div className="flex flex-col">
                  <span className="text-sm font-medium">Recently Calibrated</span>
                  <span className="text-xs text-muted-foreground">Calibration is up to date</span>
                </div>
              </label>
            </div>
          </div>

          <div className="h-px bg-border my-4" />

          {/* Advanced Search */}
          <div>
            <label className="text-sm font-semibold mb-3 block">Advanced Search</label>
            <div className="space-y-3">
              <div>
                <Label className="text-xs text-muted-foreground mb-1 block">Institution</Label>
                <Input 
                  placeholder="e.g. MIT, Stanford..." 
                  value={filters.institution}
                  onChange={(e) => updateFilter("institution", e.target.value)}
                  className="h-8 text-sm"
                />
              </div>
              <div>
                <Label className="text-xs text-muted-foreground mb-1 block">Research Discipline</Label>
                <Input 
                  placeholder="e.g. Biology, Physics..." 
                  value={filters.discipline}
                  onChange={(e) => updateFilter("discipline", e.target.value)}
                  className="h-8 text-sm"
                />
              </div>
            </div>
          </div>

        </div>
      </ScrollArea>
    </div>
  );
}
