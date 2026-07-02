import * as React from "react"
import { Slider } from "@/components/ui/slider"
import { cn } from "@/lib/utils"

interface DistanceSliderProps {
  value: number
  onChange: (value: number) => void
  className?: string
}

// Logarithmic-like steps that feel intuitive
export const DISTANCE_STOPS = [
  { value: 5, label: "5" },
  { value: 10, label: "10" },
  { value: 25, label: "25" },
  { value: 50, label: "50" },
  { value: 100, label: "100" },
  { value: 250, label: "250" },
  { value: 10000, label: "Any" },
];

export function DistanceSlider({ value, onChange, className }: DistanceSliderProps) {
  // Find closest index for the slider position
  const currentIndex = DISTANCE_STOPS.findIndex(s => s.value >= value);
  const sliderIndex = currentIndex === -1 ? DISTANCE_STOPS.length - 1 : currentIndex;

  const handleSliderChange = (newValues: number[]) => {
    const newIndex = newValues[0];
    if (newIndex >= 0 && newIndex < DISTANCE_STOPS.length) {
      onChange(DISTANCE_STOPS[newIndex].value);
    }
  };

  const currentLabel = DISTANCE_STOPS[sliderIndex].value === 10000
    ? "Anywhere"
    : `Within ${DISTANCE_STOPS[sliderIndex].value} miles`;

  return (
    <div className={cn("w-full space-y-4", className)}>
      <div className="flex items-center justify-between">
        <label className="text-sm font-semibold">Distance</label>
        <span className="text-sm text-primary font-medium">{currentLabel}</span>
      </div>
      
      <div className="relative pb-6 px-1.5">
        <Slider
          value={[sliderIndex]}
          min={0}
          max={DISTANCE_STOPS.length - 1}
          step={1}
          onValueChange={handleSliderChange}
          className="[&_[role=slider]]:h-5 [&_[role=slider]]:w-5"
        />
        <div className="absolute top-6 left-0 right-0 flex justify-between text-[10px] text-muted-foreground px-1.5">
          {DISTANCE_STOPS.map((stop, i) => (
            <div 
              key={stop.value} 
              className={cn(
                "flex justify-center -ml-2 w-4 cursor-pointer",
                i === sliderIndex && "text-primary font-bold"
              )}
              onClick={() => handleSliderChange([i])}
            >
              {stop.label}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
