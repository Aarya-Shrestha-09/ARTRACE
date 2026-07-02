/**
 * Manually-written hooks for endpoints not yet in the OpenAPI spec.
 */
import { useMutation, useQuery } from "@tanstack/react-query";
import type {
  MutationFunction,
  QueryFunction,
  QueryKey,
  UseMutationOptions,
  UseMutationResult,
  UseQueryOptions,
  UseQueryResult,
} from "@tanstack/react-query";
import { customFetch } from "./custom-fetch";
import type { ErrorType } from "./custom-fetch";

// ─── Types ────────────────────────────────────────────────────────────────────

export interface Notification {
  id: number;
  userId: string;
  type: string;
  title: string;
  body: string;
  link: string | null;
  read: boolean;
  createdAt: string;
}

export interface UnreadCount { count: number }

export interface TrustScoreComponent {
  key: string;
  label: string;
  description: string;
  score: number;
  max: number;
  achieved: boolean;
  icon: string;
}

export interface TrustScore {
  total: number;
  maxPossible: number;
  level: string;
  levelColor: string;
  components: TrustScoreComponent[];
}

export interface PublicTrustScore {
  total: number;
  maxPossible: number;
  level: string;
  institutionVerified: boolean;
  identityVerified: boolean;
  completedRentals: number;
  avgRating: number | null;
  reviewCount: number;
}

// ─── Fetchers ─────────────────────────────────────────────────────────────────

const getNotifications = (): Promise<Notification[]> =>
  customFetch("/api/notifications");

const getNotificationsUnreadCount = (): Promise<UnreadCount> =>
  customFetch("/api/notifications/unread-count");

const markNotificationRead = ({ id }: { id: number }): Promise<{ ok: boolean }> =>
  customFetch(`/api/notifications/${id}/read`, { method: "PATCH", body: "{}" });

const markAllNotificationsRead = (_: object): Promise<{ ok: boolean }> =>
  customFetch("/api/notifications/read-all", { method: "PATCH", body: "{}" });

const getMyTrustScore = (): Promise<TrustScore> =>
  customFetch("/api/users/me/trust-score");

const getUserTrustScore = (userId: string): Promise<PublicTrustScore> =>
  customFetch(`/api/users/${userId}/trust-score`);

const getMessagesUnreadCount = (): Promise<UnreadCount> =>
  customFetch("/api/messages/unread-count");

// ─── Query keys ───────────────────────────────────────────────────────────────

export const getGetNotificationsQueryKey = (): QueryKey => ["notifications"];
export const getGetNotificationsUnreadCountQueryKey = (): QueryKey => ["notifications", "unread-count"];
export const getGetMyTrustScoreQueryKey = (): QueryKey => ["users", "me", "trust-score"];
export const getGetUserTrustScoreQueryKey = (userId: string): QueryKey => ["users", userId, "trust-score"];
export const getGetMessagesUnreadCountQueryKey = (): QueryKey => ["messages", "unread-count"];

// ─── Hooks ────────────────────────────────────────────────────────────────────

export function useGetNotifications<TData = Notification[], TError = ErrorType<unknown>>(
  options?: { query?: UseQueryOptions<Notification[], TError, TData> }
): UseQueryResult<TData, TError> {
  const queryKey = getGetNotificationsQueryKey();
  const queryFn: QueryFunction<Notification[]> = () => getNotifications();
  return useQuery({ queryKey, queryFn, ...options?.query }) as UseQueryResult<TData, TError>;
}

export function useGetNotificationsUnreadCount<TData = UnreadCount, TError = ErrorType<unknown>>(
  options?: { query?: UseQueryOptions<UnreadCount, TError, TData> }
): UseQueryResult<TData, TError> {
  const queryKey = getGetNotificationsUnreadCountQueryKey();
  const queryFn: QueryFunction<UnreadCount> = () => getNotificationsUnreadCount();
  return useQuery({ queryKey, queryFn, ...options?.query }) as UseQueryResult<TData, TError>;
}

export function useGetMessagesUnreadCount<TData = UnreadCount, TError = ErrorType<unknown>>(
  options?: { query?: UseQueryOptions<UnreadCount, TError, TData> }
): UseQueryResult<TData, TError> {
  const queryKey = getGetMessagesUnreadCountQueryKey();
  const queryFn: QueryFunction<UnreadCount> = () => getMessagesUnreadCount();
  return useQuery({ queryKey, queryFn, ...options?.query }) as UseQueryResult<TData, TError>;
}

export function useGetMyTrustScore<TData = TrustScore, TError = ErrorType<unknown>>(
  options?: { query?: UseQueryOptions<TrustScore, TError, TData> }
): UseQueryResult<TData, TError> {
  const queryKey = getGetMyTrustScoreQueryKey();
  const queryFn: QueryFunction<TrustScore> = () => getMyTrustScore();
  return useQuery({ queryKey, queryFn, ...options?.query }) as UseQueryResult<TData, TError>;
}

export function useGetUserTrustScore<TData = PublicTrustScore, TError = ErrorType<unknown>>(
  userId: string,
  options?: { query?: UseQueryOptions<PublicTrustScore, TError, TData> }
): UseQueryResult<TData, TError> {
  const queryKey = getGetUserTrustScoreQueryKey(userId);
  const queryFn: QueryFunction<PublicTrustScore> = () => getUserTrustScore(userId);
  return useQuery({ queryKey, queryFn, enabled: !!userId, ...options?.query }) as UseQueryResult<TData, TError>;
}

export function useMarkNotificationRead<TError = ErrorType<unknown>, TContext = unknown>(
  options?: { mutation?: UseMutationOptions<{ ok: boolean }, TError, { id: number }, TContext> }
): UseMutationResult<{ ok: boolean }, TError, { id: number }, TContext> {
  const mutationFn: MutationFunction<{ ok: boolean }, { id: number }> = (vars) =>
    markNotificationRead(vars);
  return useMutation({ mutationFn, ...options?.mutation });
}

export function useMarkAllNotificationsRead<TError = ErrorType<unknown>, TContext = unknown>(
  options?: { mutation?: UseMutationOptions<{ ok: boolean }, TError, object, TContext> }
): UseMutationResult<{ ok: boolean }, TError, object, TContext> {
  const mutationFn: MutationFunction<{ ok: boolean }, object> = (vars) =>
    markAllNotificationsRead(vars);
  return useMutation({ mutationFn, ...options?.mutation });
}

// ── Nearby Equipment (Geospatial Search) ──────────────────────────────────────

export interface NearbyEquipmentItem {
  id: number;
  ownerId: string;
  owner?: any;
  title: string;
  manufacturer: string | null;
  modelNumber: string | null;
  category: string;
  description: string;
  condition: string;
  dailyRate: number;
  weeklyRate: number | null;
  monthlyRate: number | null;
  depositAmount: number;
  shippingAvailable: boolean;
  pickupAvailable: boolean;
  location: string | null;
  latitude: number | null;
  longitude: number | null;
  locationVisibility: string;
  researchDiscipline: string | null;
  availableFrom: string | null;
  availableTo: string | null;
  imageUrls: string[];
  verified: boolean;
  ownershipVerified: boolean;
  safetyCertified: boolean;
  verifiedOwner: boolean;
  avgRating: number | null;
  reviewCount: number;
  distance: number | null;
  estimatedDriveTime: number | null;
  calibrationStatus: string | null;
  createdAt: string;
}

export interface NearbyEquipmentResponse {
  items: NearbyEquipmentItem[];
  total: number;
  hasMore: boolean;
}

export interface NearbyEquipmentParams {
  lat: number;
  lng: number;
  radius?: number;
  category?: string;
  search?: string;
  minPrice?: number;
  maxPrice?: number;
  verified?: boolean;
  shipping?: boolean;
  pickup?: boolean;
  calibrated?: boolean;
  discipline?: string;
  institution?: string;
  sort?: string;
  limit?: number;
  offset?: number;
  bounds?: string;
}

const getNearbyEquipment = (params: NearbyEquipmentParams): Promise<NearbyEquipmentResponse> => {
  const searchParams = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      searchParams.set(key, String(value));
    }
  });
  return customFetch(`/api/equipment/nearby?${searchParams.toString()}`);
};

export const getGetNearbyEquipmentQueryKey = (params: NearbyEquipmentParams): QueryKey =>
  ["equipment", "nearby", params];

export function useNearbyEquipment<TData = NearbyEquipmentResponse, TError = ErrorType<unknown>>(
  params: NearbyEquipmentParams,
  options?: { query?: UseQueryOptions<NearbyEquipmentResponse, TError, TData> }
): UseQueryResult<TData, TError> {
  const queryKey = getGetNearbyEquipmentQueryKey(params);
  const queryFn: QueryFunction<NearbyEquipmentResponse> = () => getNearbyEquipment(params);
  return useQuery({
    queryKey,
    queryFn,
    enabled: !isNaN(params.lat) && !isNaN(params.lng),
    ...options?.query,
  }) as UseQueryResult<TData, TError>;
}
