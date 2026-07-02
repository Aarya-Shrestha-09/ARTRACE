import { useState, useEffect, useMemo, useRef, useCallback } from "react";
import { useLocation, useSearch } from "wouter";
import { APIProvider, Map, AdvancedMarker, useMap } from "@vis.gl/react-google-maps";
import { MarkerClusterer } from "@googlemaps/markerclusterer";
import { Search, Map as MapIcon, List, SlidersHorizontal, MapPin } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import Navbar from "@/components/Navbar";
import { useGeolocation } from "../hooks/useGeolocation";
import { useNearbyEquipment, useListCategories, NearbyEquipmentItem } from "@workspace/api-client-react";
import { EquipmentMapCard } from "../components/EquipmentMapCard";
import { ExploreFilters, FilterState } from "../components/ExploreFilters";
import { LocationPermissionModal } from "../components/LocationPermissionModal";

// A hook to handle marker clustering
const useMarkerClusterer = () => {
  const map = useMap();
  const [clusterer, setClusterer] = useState<MarkerClusterer | null>(null);

  useEffect(() => {
    if (!map) return;
    if (!clusterer) {
      setClusterer(new MarkerClusterer({ map }));
    }
  }, [map, clusterer]);

  useEffect(() => {
    return () => {
      if (clusterer) {
        clusterer.clearMarkers();
      }
    };
  }, [clusterer]);

  return clusterer;
};

// Map component wrapper to handle map-specific state (bounds, clustering)
function EquipmentMap({
  items,
  userLocation,
  onBoundsChanged,
  onMarkerClick,
  activeItem,
}: {
  items: NearbyEquipmentItem[];
  userLocation: { lat: number; lng: number } | null;
  onBoundsChanged: (bounds: string | undefined) => void;
  onMarkerClick: (id: number) => void;
  activeItem: number | null;
}) {
  const map = useMap();
  const clusterer = useMarkerClusterer();
  const [markers, setMarkers] = useState<{[key: string]: google.maps.marker.AdvancedMarkerElement}>({});
  const [searchThisAreaVisible, setSearchThisAreaVisible] = useState(false);

  useEffect(() => {
    if (map && userLocation) {
      map.setCenter({ lat: userLocation.lat, lng: userLocation.lng });
      map.setZoom(11); // Initial zoom based on typical radius
    }
  }, [map, userLocation]);

  // Handle clustering
  useEffect(() => {
    if (!clusterer) return;
    clusterer.clearMarkers();
    clusterer.addMarkers(Object.values(markers));
  }, [clusterer, markers]);

  const handleDragEnd = () => {
    setSearchThisAreaVisible(true);
  };

  const handleSearchThisArea = () => {
    if (!map) return;
    const bounds = map.getBounds();
    if (bounds) {
      const sw = bounds.getSouthWest();
      const ne = bounds.getNorthEast();
      onBoundsChanged(`${sw.lat()},${sw.lng()},${ne.lat()},${ne.lng()}`);
      setSearchThisAreaVisible(false);
    }
  };

  return (
    <>
      {items.map((item) => (
        item.latitude && item.longitude ? (
          <AdvancedMarker
            key={item.id}
            position={{ lat: item.latitude, lng: item.longitude }}
            ref={(marker) => {
              if (marker && markers[item.id] !== marker) {
                setMarkers(prev => ({ ...prev, [item.id]: marker }));
              }
            }}
            onClick={() => onMarkerClick(item.id)}
            zIndex={activeItem === item.id ? 100 : 1}
          >
            <div className={`flex items-center justify-center w-8 h-8 rounded-full shadow-md transition-transform ${activeItem === item.id ? 'bg-primary text-primary-foreground scale-110 z-10' : 'bg-card text-foreground hover:scale-110'} border-2 ${item.verified ? 'border-emerald-500' : 'border-primary'}`}>
              <MapPin className="h-4 w-4" />
            </div>
          </AdvancedMarker>
        ) : null
      ))}
      
      {searchThisAreaVisible && (
        <div className="absolute top-4 left-1/2 -translate-x-1/2 z-[10]">
          <Button 
            onClick={handleSearchThisArea} 
            className="rounded-full shadow-lg bg-card text-foreground hover:bg-muted font-semibold"
          >
            Search this area
          </Button>
        </div>
      )}
    </>
  );
}

export default function Explore() {
  const searchStr = useSearch();
  const [locationPath, setLocationPath] = useLocation();
  const searchParams = new URLSearchParams(searchStr);

  const {
    latitude: userLat,
    longitude: userLng,
    permissionState,
    isLoading: isLocationLoading,
    requestPreciseLocation,
    requestApproximateLocation,
    setManualLocation,
    declineLocation
  } = useGeolocation();

  const [viewMode, setViewMode] = useState<"map" | "list">("map");
  const [showFiltersMobile, setShowFiltersMobile] = useState(false);
  const [activeEquipmentId, setActiveEquipmentId] = useState<number | null>(null);
  
  const [filters, setFilters] = useState<FilterState>({
    category: searchParams.get("category") ?? "",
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

  const [mapBounds, setMapBounds] = useState<string | undefined>(undefined);
  const [searchQuery, setSearchQuery] = useState(searchParams.get("search") ?? "");
  const [draftSearch, setDraftSearch] = useState(searchQuery);

  const { data: categoriesData } = useListCategories();
  
  const hasLocation = userLat !== null && userLng !== null;

  // Use the nearby equipment hook if location is available
  const { data: nearbyData, isLoading: isLoadingNearby } = useNearbyEquipment({
    lat: userLat || 0,
    lng: userLng || 0,
    radius: filters.radius,
    category: filters.category,
    search: searchQuery,
    minPrice: filters.minPrice ? Number(filters.minPrice) : undefined,
    maxPrice: filters.maxPrice ? Number(filters.maxPrice) : undefined,
    verified: filters.verified,
    shipping: filters.shipping,
    pickup: filters.pickup,
    calibrated: filters.calibrated,
    discipline: filters.discipline,
    institution: filters.institution,
    bounds: mapBounds,
  }, {
    query: {
      enabled: hasLocation, // Only run if we have a location
    }
  });

  const items = nearbyData?.items || [];
  const isLoading = isLocationLoading || (hasLocation && isLoadingNearby);

  const activeFilterCount = useMemo(() => {
    let count = 0;
    if (filters.category) count++;
    if (filters.discipline) count++;
    if (filters.institution) count++;
    if (filters.minPrice) count++;
    if (filters.maxPrice) count++;
    if (filters.shipping) count++;
    if (filters.pickup) count++;
    if (filters.verified) count++;
    if (filters.calibrated) count++;
    return count;
  }, [filters]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setSearchQuery(draftSearch);
    setMapBounds(undefined); // Clear bounds to search globally within radius again
  };

  // When clicking a marker, we show the card.
  // We'll manage this with standard state, rendering the card fixed over the map,
  // or use an InfoWindow if preferred. For simplicity and styling control,
  // an absolute positioned div over the map works beautifully in a split-pane layout.
  const activeItemData = items.find(i => i.id === activeEquipmentId);

  // Focus a list item on hover
  const handleItemHover = (id: number) => {
    setActiveEquipmentId(id);
  };

  // Effect to sync URL with search/category
  useEffect(() => {
    const p = new URLSearchParams();
    if (searchQuery) p.set("search", searchQuery);
    if (filters.category) p.set("category", filters.category);
    const newSearch = p.toString();
    if (newSearch !== searchStr && (searchQuery || filters.category)) {
      setLocationPath(`/explore?${newSearch}`, { replace: true });
    }
  }, [searchQuery, filters.category, setLocationPath, searchStr]);

  const GOOGLE_MAPS_API_KEY = import.meta.env.VITE_GOOGLE_MAPS_API_KEY || "";

  return (
    <div className="flex flex-col h-screen overflow-hidden bg-background">
      <Navbar />

      <LocationPermissionModal
        isOpen={permissionState === "prompt"}
        onSharePrecise={requestPreciseLocation}
        onShareApproximate={requestApproximateLocation}
        onManualSearch={setManualLocation}
        onDecline={declineLocation}
        isLoading={isLocationLoading}
      />

      {/* Main Split Layout */}
      <div className="flex flex-1 overflow-hidden relative">
        
        {/* Left Sidebar / List View */}
        <div className={`flex flex-col w-full md:w-[45%] lg:w-[40%] xl:w-[35%] bg-background z-10 transition-transform duration-300 ${viewMode === "map" ? "-translate-x-full md:translate-x-0 absolute md:relative h-full" : "translate-x-0 relative h-full"}`}>
          
          {/* Search Header */}
          <div className="p-4 border-b bg-card shadow-sm sticky top-0 z-20">
            <form onSubmit={handleSearch} className="flex gap-2 mb-4">
              <div className="relative flex-1">
                <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
                <input
                  type="text"
                  value={draftSearch}
                  onChange={(e) => setDraftSearch(e.target.value)}
                  placeholder="Search equipment..."
                  className="w-full pl-9 pr-4 py-2 bg-muted rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-primary"
                />
              </div>
              <Button type="button" variant="outline" className="shrink-0 md:hidden" onClick={() => setShowFiltersMobile(true)}>
                <SlidersHorizontal className="h-4 w-4 mr-2" />
                Filters {activeFilterCount > 0 && `(${activeFilterCount})`}
              </Button>
            </form>
          </div>

          <div className="flex flex-1 overflow-hidden">
            {/* Desktop Filters (side-by-side inside the left pane if wide enough, or collapsible) */}
            <div className={`hidden md:block w-64 shrink-0 overflow-y-auto border-r ${showFiltersMobile ? "block absolute inset-0 z-50 bg-background" : ""}`}>
              <ExploreFilters 
                filters={filters} 
                setFilters={setFilters} 
                categories={categoriesData || []} 
                activeCount={activeFilterCount}
                onClose={() => setShowFiltersMobile(false)}
              />
            </div>
            
            {/* Mobile Filters Overlay */}
            {showFiltersMobile && (
              <div className="absolute inset-0 z-50 bg-background md:hidden">
                <ExploreFilters 
                  filters={filters} 
                  setFilters={setFilters} 
                  categories={categoriesData || []} 
                  activeCount={activeFilterCount}
                  onClose={() => setShowFiltersMobile(false)}
                />
              </div>
            )}

            {/* List Content */}
            <div className="flex-1 overflow-y-auto p-4 bg-muted/10 relative">
              {isLoading ? (
                <div className="space-y-4">
                  {[1, 2, 3, 4].map(i => (
                    <Skeleton key={i} className="h-32 w-full rounded-xl" />
                  ))}
                </div>
              ) : items.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-full text-center text-muted-foreground">
                  <div className="text-4xl mb-4">🔬</div>
                  <h3 className="font-semibold text-foreground mb-1">No equipment found nearby</h3>
                  <p className="text-sm max-w-[250px]">Try expanding your search radius or clearing some filters.</p>
                  <Button variant="outline" className="mt-4" onClick={() => setFilters(prev => ({...prev, radius: 250}))}>
                    Expand to 250 miles
                  </Button>
                </div>
              ) : (
                <div className="space-y-4 pb-20 md:pb-4">
                  <div className="text-sm font-semibold text-muted-foreground px-1 pb-2 flex justify-between">
                    <span>{nearbyData?.total || items.length} results</span>
                    {mapBounds && (
                      <button onClick={() => setMapBounds(undefined)} className="text-primary hover:underline">
                        Clear map area
                      </button>
                    )}
                  </div>
                  {items.map(item => (
                    <div 
                      key={item.id} 
                      className={`cursor-pointer transition-all ${activeEquipmentId === item.id ? 'ring-2 ring-primary scale-[1.02]' : ''}`}
                      onMouseEnter={() => handleItemHover(item.id)}
                      onMouseLeave={() => setActiveEquipmentId(null)}
                      onClick={() => setActiveEquipmentId(item.id)}
                    >
                      <EquipmentMapCard equipment={item} />
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Right Map View */}
        <div className={`flex-1 relative bg-muted transition-transform duration-300 ${viewMode === "list" ? "translate-x-full md:translate-x-0 absolute md:relative h-full w-full" : "translate-x-0 absolute md:relative h-full w-full"}`}>
          {GOOGLE_MAPS_API_KEY ? (
            <APIProvider apiKey={GOOGLE_MAPS_API_KEY}>
              <Map
                mapId="lablink-explore-map"
                defaultZoom={10}
                defaultCenter={userLat && userLng ? { lat: userLat, lng: userLng } : { lat: 40.7128, lng: -74.0060 }}
                gestureHandling="greedy"
                disableDefaultUI={true}
                zoomControl={true}
                className="w-full h-full"
              >
                <EquipmentMap 
                  items={items}
                  userLocation={userLat && userLng ? { lat: userLat, lng: userLng } : null}
                  onBoundsChanged={setMapBounds}
                  onMarkerClick={setActiveEquipmentId}
                  activeItem={activeEquipmentId}
                />
              </Map>
            </APIProvider>
          ) : (
            <div className="flex items-center justify-center h-full flex-col p-8 text-center bg-card">
              <MapIcon className="h-12 w-12 text-muted-foreground mb-4 opacity-50" />
              <h3 className="font-semibold text-lg mb-2">Map Unavailable</h3>
              <p className="text-sm text-muted-foreground max-w-md">
                Google Maps API key is missing. Please set VITE_GOOGLE_MAPS_API_KEY in your environment variables to enable the interactive map.
              </p>
            </div>
          )}

          {/* Active Item Popup on Map (for desktop) */}
          {activeItemData && viewMode === "map" && (
            <div className="absolute bottom-6 left-1/2 -translate-x-1/2 z-20 hidden md:block">
              <EquipmentMapCard equipment={activeItemData} />
              <button 
                className="absolute -top-3 -right-3 bg-white rounded-full p-1 shadow-md border"
                onClick={(e) => { e.stopPropagation(); setActiveEquipmentId(null); }}
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          )}
        </div>

        {/* Mobile View Toggle Button (Floating) */}
        <div className="md:hidden absolute bottom-6 left-1/2 -translate-x-1/2 z-40">
          <Button 
            className="rounded-full shadow-lg gap-2 px-6"
            onClick={() => setViewMode(viewMode === "map" ? "list" : "map")}
          >
            {viewMode === "map" ? (
              <><List className="h-4 w-4" /> Show List</>
            ) : (
              <><MapIcon className="h-4 w-4" /> Show Map</>
            )}
          </Button>
        </div>

      </div>
    </div>
  );
}
