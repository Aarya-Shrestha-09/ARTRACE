import { useState, useEffect } from "react";

export type LocationPermissionState = "prompt" | "granted" | "denied" | "unsupported";
export type LocationAccuracy = "precise" | "approximate" | "manual" | null;

export interface GeolocationData {
  latitude: number | null;
  longitude: number | null;
  permissionState: LocationPermissionState;
  accuracy: LocationAccuracy;
  isLoading: boolean;
  error: string | null;
}

const CACHE_KEY = "lablink_user_location";

export function useGeolocation() {
  const [data, setData] = useState<GeolocationData>({
    latitude: null,
    longitude: null,
    permissionState: "prompt",
    accuracy: null,
    isLoading: true, // starts loading to check cache
    error: null,
  });

  useEffect(() => {
    // 1. Check local storage cache on mount
    const cached = localStorage.getItem(CACHE_KEY);
    if (cached) {
      try {
        const parsed = JSON.parse(cached);
        setData(prev => ({ ...prev, ...parsed, isLoading: false }));
        return; // Use cached location immediately
      } catch (e) {
        // invalid cache, ignore
      }
    }

    // 2. If no cache, check if geolocation is supported
    if (!("geolocation" in navigator)) {
      setData(prev => ({
        ...prev,
        permissionState: "unsupported",
        error: "Geolocation is not supported by your browser.",
        isLoading: false,
      }));
      return;
    }

    // 3. We don't automatically request location here. 
    // We wait for the user to initiate the request via the modal.
    // However, we can check the *existing* permission status.
    navigator.permissions?.query({ name: "geolocation" }).then((status) => {
      setData(prev => ({
        ...prev,
        permissionState: status.state as LocationPermissionState,
        isLoading: false,
      }));
    }).catch(() => {
      setData(prev => ({ ...prev, isLoading: false }));
    });
  }, []);

  const saveLocation = (lat: number, lng: number, acc: LocationAccuracy) => {
    const newState = {
      latitude: lat,
      longitude: lng,
      accuracy: acc,
      permissionState: "granted" as LocationPermissionState,
      isLoading: false,
      error: null,
    };
    setData(newState);
    localStorage.setItem(CACHE_KEY, JSON.stringify({
      latitude: lat,
      longitude: lng,
      accuracy: acc,
      permissionState: "granted"
    }));
  };

  const requestPreciseLocation = () => {
    setData(prev => ({ ...prev, isLoading: true, error: null }));
    if (!("geolocation" in navigator)) {
      setData(prev => ({ ...prev, error: "Geolocation not supported", isLoading: false }));
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (position) => {
        saveLocation(position.coords.latitude, position.coords.longitude, "precise");
      },
      (error) => {
        let errMsg = "Unable to retrieve your location";
        if (error.code === error.PERMISSION_DENIED) errMsg = "User denied the request for Geolocation.";
        else if (error.code === error.POSITION_UNAVAILABLE) errMsg = "Location information is unavailable.";
        else if (error.code === error.TIMEOUT) errMsg = "The request to get user location timed out.";
        
        setData(prev => ({
          ...prev,
          permissionState: error.code === error.PERMISSION_DENIED ? "denied" : prev.permissionState,
          error: errMsg,
          isLoading: false,
        }));
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
    );
  };

  const requestApproximateLocation = () => {
    setData(prev => ({ ...prev, isLoading: true, error: null }));
    if (!("geolocation" in navigator)) {
      setData(prev => ({ ...prev, error: "Geolocation not supported", isLoading: false }));
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (position) => {
        saveLocation(position.coords.latitude, position.coords.longitude, "approximate");
      },
      (error) => {
        setData(prev => ({
          ...prev,
          permissionState: error.code === error.PERMISSION_DENIED ? "denied" : prev.permissionState,
          error: "Unable to retrieve approximate location",
          isLoading: false,
        }));
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 60000 }
    );
  };

  const setManualLocation = async (address: string) => {
    // Free geocoding fallback for manual text input
    setData(prev => ({ ...prev, isLoading: true, error: null }));
    try {
      const res = await fetch(`https://nominatim.openstreetmap.org/search?format=json&q=${encodeURIComponent(address)}`);
      const results = await res.json();
      if (results && results.length > 0) {
        saveLocation(parseFloat(results[0].lat), parseFloat(results[0].lon), "manual");
      } else {
        setData(prev => ({ ...prev, error: "Location not found", isLoading: false }));
      }
    } catch (err) {
      setData(prev => ({ ...prev, error: "Failed to geocode address", isLoading: false }));
    }
  };

  const declineLocation = () => {
    setData(prev => ({ ...prev, permissionState: "denied", accuracy: null }));
    localStorage.removeItem(CACHE_KEY);
  };

  const clearLocation = () => {
    setData({
      latitude: null,
      longitude: null,
      permissionState: "prompt",
      accuracy: null,
      isLoading: false,
      error: null,
    });
    localStorage.removeItem(CACHE_KEY);
  };

  return {
    ...data,
    requestPreciseLocation,
    requestApproximateLocation,
    setManualLocation,
    declineLocation,
    clearLocation,
  };
}
