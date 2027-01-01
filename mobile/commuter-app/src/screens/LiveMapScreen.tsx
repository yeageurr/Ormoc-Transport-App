import { LinearGradient } from 'expo-linear-gradient';
import * as Location from 'expo-location';
import { StatusBar } from 'expo-status-bar';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ActivityIndicator, Animated, AppState, BackHandler, Image, Modal, PanResponder, Pressable, ScrollView, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { joinPassengerQueue, restorePassengerQueue, updatePassengerQueuePresence, type PassengerQueueSession } from '@/api/passengerQueueAPI';
import { getActiveDelayNotices, getCommuterRoutes, getLiveCommuterVehicles, getPublicVehiclePath, getRouteAvailability, getTerminalGeofence, getVehicleDriverProfile, type CommuterDelayNotice, type CommuterRoute, type CommuterVehicle, type CommuterVehicleDriverProfile, type PublicVehiclePathPoint, type RouteAvailability, type TerminalGeofence } from '@/api/publicAPI';
import CommuterLiveMap from '@/components/CommuterLiveMap';
import PassengerQueueFlow from '@/components/PassengerQueueFlow';
import { Ionicons } from '@expo/vector-icons';

const SKY = '#A9E4FF';

function formatCity(city?: string) {
  if (city && /^ormoc(?: city)?$/i.test(city)) return 'Ormoc City';
  return city;
}

function delayNoticeLabel(reason: string) {
  switch (reason) {
    case 'accident': return 'The driver reported an accident causing a delay.';
    case 'road_incident': return 'The driver reported a road incident causing a delay.';
    case 'traffic': return 'The driver reported traffic causing a delay.';
    default: return 'The driver reported a delay on this route.';
  }
}

function formatEta(minutes: number | null) {
  if (minutes == null || !Number.isFinite(minutes)) return 'Updating…';
  if (minutes < 1) return '<1 min';
  return `${Math.round(minutes)} min`;
}

function isPlusCode(value: string) {
  const leadingPart = value.split(',')[0].trim();
  return /^[23456789CFGHJMPQRVWX]{4,8}\+[23456789CFGHJMPQRVWX]{2,3}$/i.test(leadingPart);
}

function distanceMeters(
  first: { latitude: number; longitude: number },
  second: { latitude: number; longitude: number },
) {
  const radians = (degrees: number) => degrees * (Math.PI / 180);
  const earthRadiusMeters = 6_371_000;
  const latitudeDelta = radians(second.latitude - first.latitude);
  const longitudeDelta = radians(second.longitude - first.longitude);
  const haversine = Math.sin(latitudeDelta / 2) ** 2
    + Math.cos(radians(first.latitude)) * Math.cos(radians(second.latitude))
      * Math.sin(longitudeDelta / 2) ** 2;
  return earthRadiusMeters * 2 * Math.atan2(Math.sqrt(haversine), Math.sqrt(1 - haversine));
}

type CommuterPosition = { latitude: number; longitude: number; accuracy: number | null };
type VehicleDistanceSample = { distanceMeters: number; fixTimestamp: number };
type SelectedVehicleDriverProfile = {
  vehicleId: number;
  profile: CommuterVehicleDriverProfile | null;
  loading: boolean;
};

const APPROACH_RADIUS_METERS = 500;
const APPROACH_MIN_CLOSING_DISTANCE_METERS = 20;
const APPROACH_MIN_SPEED_KMH = 2;
const LIVE_POSITION_MAX_AGE_MS = 30_000;
const QUEUE_HEARTBEAT_INTERVAL_MS = 30_000;

type SelectedVehiclePath = {
  vehicleId: number;
  tripDirection: CommuterVehicle['trip_direction'];
  points: PublicVehiclePathPoint[];
  baselineRecordedAtMs: number | null;
};

type VehiclePathLoad = {
  vehicleId: number;
  tripDirection: Exclude<CommuterVehicle['trip_direction'], null>;
  baselineRecordedAtMs: number | null;
  bufferedPositions: PublicVehiclePathPoint[];
};

function mergeVehiclePathPositions(
  loadedPoints: PublicVehiclePathPoint[],
  bufferedPositions: PublicVehiclePathPoint[],
  baselineRecordedAtMs: number | null,
): PublicVehiclePathPoint[] {
  if (!bufferedPositions.length) return loadedPoints;

  const loadedBaseline = loadedPoints.length
    ? Date.parse(loadedPoints[loadedPoints.length - 1].recorded_at)
    : baselineRecordedAtMs;
  const bufferedByTimestamp = new Map<number, PublicVehiclePathPoint>();
  for (const point of bufferedPositions) {
    const timestamp = Date.parse(point.recorded_at);
    if (!Number.isFinite(timestamp) || (loadedBaseline !== null && timestamp <= loadedBaseline)) continue;
    if (!bufferedByTimestamp.has(timestamp)) bufferedByTimestamp.set(timestamp, point);
  }

  return [
    ...loadedPoints,
    ...[...bufferedByTimestamp.entries()]
      .sort(([firstTimestamp], [secondTimestamp]) => firstTimestamp - secondTimestamp)
      .map(([, point]) => point),
  ];
}

function isInsideTerminal(position: CommuterPosition, geofence: TerminalGeofence) {
  return position.latitude >= geofence.min_latitude
    && position.latitude <= geofence.max_latitude
    && position.longitude >= geofence.min_longitude
    && position.longitude <= geofence.max_longitude;
}

async function resolveLocationAddress(latitude: number, longitude: number) {
  const token = process.env.EXPO_PUBLIC_MAPBOX_ACCESS_TOKEN;
  if (token) {
    try {
      const query = new URLSearchParams({
        longitude: String(longitude),
        latitude: String(latitude),
        types: 'address,street,neighborhood,locality,district,place',
        country: 'ph',
        limit: '1',
        access_token: token,
      });
      const response = await fetch(`https://api.mapbox.com/search/geocode/v6/reverse?${query.toString()}`);
      if (response.ok) {
        const data = await response.json() as {
          features?: Array<{
            properties?: {
              name?: string;
              feature_type?: string;
              context?: {
                neighborhood?: { name?: string };
                locality?: { name?: string };
                district?: { name?: string };
                place?: { name?: string };
              };
            };
          }>;
        };
        const properties = data.features?.[0]?.properties;
        const city = formatCity(
          properties?.context?.place?.name
            || (properties?.feature_type === 'place' ? properties.name : undefined),
        );
        const locality = properties?.context?.locality?.name;
        const barangay = [locality, properties?.context?.neighborhood?.name, properties?.context?.district?.name]
          .find((part) => part && part !== city && !isPlusCode(part))
          || (properties?.feature_type === 'locality' && properties.name !== city ? properties.name : undefined);
        if (barangay && city) return `Barangay ${barangay}, ${city}`;
        if (barangay) return `Barangay ${barangay}`;
        if (city) return `Barangay unavailable, ${city}`;
      }
    } catch {
      // Fall back to the device geocoder if Mapbox is temporarily unavailable.
    }
  }

  try {
    const results = await Location.reverseGeocodeAsync({ latitude, longitude });
    const address = results[0];
    if (!address) return '';
    const city = formatCity(address.city?.trim());
    const barangay = address.district?.trim();
    if (barangay && !isPlusCode(barangay)) return `Barangay ${barangay}${city ? `, ${city}` : ''}`;
    return city && !isPlusCode(city) ? `Barangay unavailable, ${city}` : '';
  } catch {
    return '';
  }
}

export default function LiveMapScreen() {
  const insets = useSafeAreaInsets();
  const { height: screenHeight } = useWindowDimensions();
  const [routes, setRoutes] = useState<CommuterRoute[]>([]);
  const [vehicles, setVehicles] = useState<CommuterVehicle[]>([]);
  const [selectedVehicleDriverProfile, setSelectedVehicleDriverProfile] = useState<SelectedVehicleDriverProfile | null>(null);
  const [availability, setAvailability] = useState<Record<number, number> | null>(null);
  const [delayNotices, setDelayNotices] = useState<CommuterDelayNotice[]>([]);
  const [selectedRouteId, setSelectedRouteId] = useState<number | null>(null);
  const [selectedVehicleId, setSelectedVehicleId] = useState<number | null>(null);
  const [selectedVehiclePath, setSelectedVehiclePath] = useState<SelectedVehiclePath | null>(null);
  const [pathTapReloadKey, setPathTapReloadKey] = useState(0);
  const [pathForegroundReloadKey, setPathForegroundReloadKey] = useState(0);
  const [routePickerOpen, setRoutePickerOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [routesLoaded, setRoutesLoaded] = useState(false);
  const [mapReady, setMapReady] = useState(false);
  const [currentLocation, setCurrentLocation] = useState('Finding your current location…');
  const [commuterMapLocation, setCommuterMapLocation] = useState<{ latitude: number; longitude: number } | null>(null);
  const [selectedVehicleLocation, setSelectedVehicleLocation] = useState('');
  const [approachingVehicleIds, setApproachingVehicleIds] = useState<Set<number>>(() => new Set());
  const [queuePromptVisible, setQueuePromptVisible] = useState(false);
  const [queueSession, setQueueSession] = useState<PassengerQueueSession | null>(null);
  const [queueRouteId, setQueueRouteId] = useState<number | null>(null);
  const [error, setError] = useState('');
  const sheetTranslateY = useRef(new Animated.Value(0)).current;
  const routeSheetTranslateY = useRef(new Animated.Value(0)).current;
  const commuterPositionRef = useRef<CommuterPosition | null>(null);
  const vehicleDistanceSamplesRef = useRef(new Map<number, VehicleDistanceSample>());
  const terminalGeofenceRef = useRef<TerminalGeofence | null>(null);
  const queueSessionRef = useRef<PassengerQueueSession | null>(null);
  const vehicleGeocodeRef = useRef<{
    vehicleId: number;
    latitude: number;
    longitude: number;
    requestedAt: number;
  } | null>(null);
  const vehicleGeocodeRequestId = useRef(0);
  const selectedVehicleIdRef = useRef<number | null>(selectedVehicleId);
  const selectedVehiclePathRef = useRef<SelectedVehiclePath | null>(null);
  const vehiclePathLoadRef = useRef<VehiclePathLoad | null>(null);
  const vehiclePathRequestIdRef = useRef(0);
  const liveVehiclesByIdRef = useRef(new Map<number, CommuterVehicle>());
  const appStateRef = useRef(AppState.currentState);
  selectedVehicleIdRef.current = selectedVehicleId;
  const promptDismissedRef = useRef(false);
  const exitHeartbeatSentRef = useRef(false);
  const mapLoading = loading || !routesLoaded || !mapReady;

  const handleMapLoaded = useCallback(() => setMapReady(true), []);

  const publishSelectedVehiclePath = useCallback((path: SelectedVehiclePath | null) => {
    selectedVehiclePathRef.current = path;
    setSelectedVehiclePath(path);
  }, []);

  const loadSelectedVehiclePath = useCallback(async (
    vehicleId: number,
    tripDirection: Exclude<CommuterVehicle['trip_direction'], null>,
    initialLivePosition: PublicVehiclePathPoint,
  ) => {
    const requestId = ++vehiclePathRequestIdRef.current;
    const initialTimestamp = Date.parse(initialLivePosition.recorded_at);
    const baselineRecordedAtMs = Number.isFinite(initialTimestamp) ? initialTimestamp : null;
    const currentPath = selectedVehiclePathRef.current;
    if (!currentPath || currentPath.vehicleId !== vehicleId || currentPath.tripDirection !== tripDirection) {
      publishSelectedVehiclePath(null);
    }
    const pendingLoad: VehiclePathLoad = {
      vehicleId,
      tripDirection,
      baselineRecordedAtMs,
      bufferedPositions: [],
    };
    vehiclePathLoadRef.current = pendingLoad;

    try {
      const response = await getPublicVehiclePath(vehicleId);
      const liveVehicle = liveVehiclesByIdRef.current.get(vehicleId);
      if (
        requestId !== vehiclePathRequestIdRef.current
        || selectedVehicleIdRef.current !== vehicleId
        || !liveVehicle
        || liveVehicle.trip_direction !== tripDirection
      ) return;

      const points = mergeVehiclePathPositions(
        response.points,
        pendingLoad.bufferedPositions,
        baselineRecordedAtMs,
      );
      const lastPointTimestamp = points.length ? Date.parse(points[points.length - 1].recorded_at) : baselineRecordedAtMs;
      publishSelectedVehiclePath({
        vehicleId,
        tripDirection,
        points,
        baselineRecordedAtMs: lastPointTimestamp !== null && Number.isFinite(lastPointTimestamp)
          ? lastPointTimestamp
          : null,
      });
    } catch {
      if (requestId === vehiclePathRequestIdRef.current && selectedVehicleIdRef.current === vehicleId) {
        publishSelectedVehiclePath(null);
      }
    } finally {
      if (requestId === vehiclePathRequestIdRef.current) vehiclePathLoadRef.current = null;
    }
  }, [publishSelectedVehiclePath]);

  const recordSelectedVehiclePosition = useCallback((vehicle: CommuterVehicle) => {
    if (vehicle.vehicle_id !== selectedVehicleIdRef.current || vehicle.trip_direction === null) return;
    const point: PublicVehiclePathPoint = {
      latitude: vehicle.latitude,
      longitude: vehicle.longitude,
      recorded_at: vehicle.recorded_at,
    };
    const pendingLoad = vehiclePathLoadRef.current;
    if (pendingLoad?.vehicleId === vehicle.vehicle_id && pendingLoad.tripDirection === vehicle.trip_direction) {
      pendingLoad.bufferedPositions.push(point);
      return;
    }

    const currentPath = selectedVehiclePathRef.current;
    if (!currentPath || currentPath.vehicleId !== vehicle.vehicle_id || currentPath.tripDirection !== vehicle.trip_direction) return;
    const points = mergeVehiclePathPositions(
      currentPath.points,
      [point],
      currentPath.baselineRecordedAtMs,
    );
    if (points.length !== currentPath.points.length) {
      const lastPointTimestamp = Date.parse(points[points.length - 1].recorded_at);
      publishSelectedVehiclePath({
        ...currentPath,
        points,
        baselineRecordedAtMs: Number.isFinite(lastPointTimestamp) ? lastPointTimestamp : currentPath.baselineRecordedAtMs,
      });
    }
  }, [publishSelectedVehiclePath]);

  useEffect(() => {
    const backSubscription = BackHandler.addEventListener('hardwareBackPress', () => {
      BackHandler.exitApp();
      return true;
    });

    return () => backSubscription.remove();
  }, []);

  const loadRoutes = useCallback(async () => {
    setRoutesLoaded(false);
    try {
      setRoutes(await getCommuterRoutes());
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Could not load routes.');
    } finally {
      setRoutesLoaded(true);
    }
  }, []);

  const loadVehicles = useCallback(async (showLoading = false) => {
    if (showLoading) setLoading(true);
    try {
      const response = await getLiveCommuterVehicles();
      const newestByVehicle = new Map<number, CommuterVehicle>();
      for (const vehicle of response) {
        const previous = newestByVehicle.get(vehicle.vehicle_id);
        if (!previous || Date.parse(vehicle.recorded_at) > Date.parse(previous.recorded_at)) {
          newestByVehicle.set(vehicle.vehicle_id, vehicle);
        }
      }
      const latestVehicles = [...newestByVehicle.values()];
      liveVehiclesByIdRef.current = new Map(latestVehicles.map((vehicle) => [vehicle.vehicle_id, vehicle]));
      const currentSelectedVehicleId = selectedVehicleIdRef.current;
      if (currentSelectedVehicleId !== null) {
        const selectedLiveVehicle = liveVehiclesByIdRef.current.get(currentSelectedVehicleId);
        if (!selectedLiveVehicle) {
          vehiclePathRequestIdRef.current += 1;
          vehiclePathLoadRef.current = null;
          publishSelectedVehiclePath(null);
        } else {
          recordSelectedVehiclePosition(selectedLiveVehicle);
        }
      }
      const now = Date.now();
      const commuterPosition = commuterPositionRef.current;
      const nextApproachingIds = new Set<number>();
      const latestSamples = new Map<number, VehicleDistanceSample>();

      for (const vehicle of latestVehicles) {
        const fixTimestamp = Date.parse(vehicle.recorded_at);
        const isFresh = Number.isFinite(fixTimestamp) && now - fixTimestamp <= LIVE_POSITION_MAX_AGE_MS;
        if (!commuterPosition || !isFresh || commuterPosition.accuracy == null || commuterPosition.accuracy > 100) continue;

        const distance = distanceMeters(commuterPosition, { latitude: vehicle.latitude, longitude: vehicle.longitude });
        const previous = vehicleDistanceSamplesRef.current.get(vehicle.vehicle_id);
        if (
          distance <= APPROACH_RADIUS_METERS
          && vehicle.speed_kmh >= APPROACH_MIN_SPEED_KMH
          && previous
          && fixTimestamp > previous.fixTimestamp
          && previous.distanceMeters - distance >= APPROACH_MIN_CLOSING_DISTANCE_METERS
        ) {
          nextApproachingIds.add(vehicle.vehicle_id);
        }
        latestSamples.set(vehicle.vehicle_id, { distanceMeters: distance, fixTimestamp });
      }

      vehicleDistanceSamplesRef.current = latestSamples;
      setApproachingVehicleIds(nextApproachingIds);
      setVehicles(latestVehicles);
      setError('');
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Could not load live vehicles.');
    } finally {
      if (showLoading) setLoading(false);
    }
  }, [publishSelectedVehiclePath, recordSelectedVehiclePosition]);

  const loadAvailability = useCallback(async () => {
    try {
      const response: RouteAvailability[] = await getRouteAvailability();
      setAvailability(response.reduce<Record<number, number>>((counts, item) => {
        counts[item.route_id] = item.available_count;
        return counts;
      }, {}));
    } catch {
      setAvailability(null);
    }
  }, []);

  const loadDelayNotices = useCallback(async () => {
    try {
      const notices = await getActiveDelayNotices();
      setDelayNotices(notices.filter((notice) => notice.resumed_at == null));
    } catch {
      // Delay notices are secondary to the live map; retry on the next poll.
    }
  }, []);

  useEffect(() => {
    void loadRoutes();
    void loadVehicles(true);
    void loadAvailability();
    void loadDelayNotices();
    const refresh = setInterval(() => {
      void loadVehicles();
      void loadAvailability();
    }, 10_000);
    const noticeRefresh = setInterval(() => void loadDelayNotices(), 10_000);
    return () => { clearInterval(refresh); clearInterval(noticeRefresh); };
  }, [loadAvailability, loadDelayNotices, loadRoutes, loadVehicles]);

  useEffect(() => {
    const subscription = AppState.addEventListener('change', (nextState) => {
      const previousState = appStateRef.current;
      appStateRef.current = nextState;
      const returnedFromBackground = (previousState === 'background' || previousState === 'inactive')
        && nextState === 'active';
      if (returnedFromBackground && selectedVehicleIdRef.current !== null) {
        setPathForegroundReloadKey((key) => key + 1);
      }
    });
    return () => subscription.remove();
  }, []);

  useEffect(() => {
    let isActive = true;
    let locationSubscription: Location.LocationSubscription | undefined;
    let lastGeocodeAt = 0;
    let geocodeRequestId = 0;

    const updateAddress = (location: Location.LocationObject) => {
      const position: CommuterPosition = {
        latitude: location.coords.latitude,
        longitude: location.coords.longitude,
        accuracy: location.coords.accuracy,
      };
      commuterPositionRef.current = position;
      setCommuterMapLocation({ latitude: position.latitude, longitude: position.longitude });
      const geofence = terminalGeofenceRef.current;
      const inside = Boolean(geofence && isInsideTerminal(position, geofence));
      if (inside) {
        exitHeartbeatSentRef.current = false;
        if (!queueSessionRef.current && !promptDismissedRef.current) setQueuePromptVisible(true);
      } else {
        promptDismissedRef.current = false;
        setQueuePromptVisible(false);
        const activeSession = queueSessionRef.current;
        if (activeSession && !exitHeartbeatSentRef.current) {
          exitHeartbeatSentRef.current = true;
          void updatePassengerQueuePresence(position).then((session) => {
            if (!session?.active) {
              queueSessionRef.current = null;
              setQueueSession(null);
              setQueueRouteId(null);
            }
          }).catch(() => undefined);
        }
      }
      if (!isActive || Date.now() - lastGeocodeAt < 30_000) return;
      lastGeocodeAt = Date.now();
      const requestId = ++geocodeRequestId;
      setCurrentLocation('Finding nearby address…');
      void resolveLocationAddress(location.coords.latitude, location.coords.longitude).then((address) => {
        if (isActive && requestId === geocodeRequestId) {
          setCurrentLocation(address || 'Address unavailable');
        }
      });
    };

    const startLocationUpdates = async () => {
      try {
        const [geofence, restoredQueue] = await Promise.all([
          getTerminalGeofence().catch(() => null),
          restorePassengerQueue().catch(() => null),
        ]);
        if (!isActive) return;
        terminalGeofenceRef.current = geofence;
        if (restoredQueue?.active) {
          queueSessionRef.current = restoredQueue;
          setQueueSession(restoredQueue);
          setQueueRouteId(restoredQueue.route_id);
        }

        let permission = await Location.getForegroundPermissionsAsync();
        if (permission.status !== 'granted' && permission.canAskAgain) {
          permission = await Location.requestForegroundPermissionsAsync();
        }
        if (!isActive) return;
        if (permission.status !== 'granted') {
          setCommuterMapLocation(null);
          setCurrentLocation('Allow location access to show your position');
          return;
        }
        if (!await Location.hasServicesEnabledAsync()) {
          setCommuterMapLocation(null);
          setCurrentLocation('Turn on location services');
          return;
        }
        updateAddress(await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced }));
        locationSubscription = await Location.watchPositionAsync(
          { accuracy: Location.Accuracy.Balanced, timeInterval: 10_000, distanceInterval: 10 },
          updateAddress,
        );
      } catch {
        if (isActive) {
          setCommuterMapLocation(null);
          setCurrentLocation('Current location unavailable');
        }
      }
    };

    void startLocationUpdates();
    const heartbeat = setInterval(() => {
      const position = commuterPositionRef.current;
      if (!position || !queueSessionRef.current) return;
      void updatePassengerQueuePresence(position).then((session) => {
        if (!session?.active) {
          queueSessionRef.current = null;
          setQueueSession(null);
          setQueueRouteId(null);
        }
      }).catch(() => undefined);
    }, QUEUE_HEARTBEAT_INTERVAL_MS);
    return () => {
      isActive = false;
      locationSubscription?.remove();
      clearInterval(heartbeat);
    };
  }, []);

  const selectedRoute = routes.find((route) => route.route_id === selectedRouteId) ?? null;
  const selectedVehicle = vehicles.find((vehicle) => vehicle.vehicle_id === selectedVehicleId) ?? null;
  const selectedVehicleIsLive = selectedVehicle !== null;
  const selectedVehicleTripDirection = selectedVehicle?.trip_direction ?? null;
  const pathForMap = useMemo(() => (
    selectedVehicle
      && selectedVehiclePath?.vehicleId === selectedVehicle.vehicle_id
      && selectedVehiclePath.tripDirection === selectedVehicle.trip_direction
      ? selectedVehiclePath
      : null
  ), [selectedVehicle?.trip_direction, selectedVehicle?.vehicle_id, selectedVehiclePath]);
  const currentVehicleDriverProfile = selectedVehicleDriverProfile?.vehicleId === selectedVehicleId
    ? selectedVehicleDriverProfile
    : null;
  useEffect(() => {
    const vehicleId = selectedVehicleId;
    if (vehicleId === null) {
      vehiclePathRequestIdRef.current += 1;
      vehiclePathLoadRef.current = null;
      publishSelectedVehiclePath(null);
      return;
    }

    const liveVehicle = liveVehiclesByIdRef.current.get(vehicleId);
    if (!selectedVehicleIsLive || !liveVehicle || liveVehicle.trip_direction === null) {
      vehiclePathRequestIdRef.current += 1;
      vehiclePathLoadRef.current = null;
      publishSelectedVehiclePath(null);
      return;
    }

    void loadSelectedVehiclePath(
      vehicleId,
      liveVehicle.trip_direction,
      { latitude: liveVehicle.latitude, longitude: liveVehicle.longitude, recorded_at: liveVehicle.recorded_at },
    );
  }, [
    selectedVehicleId,
    selectedVehicleIsLive,
    selectedVehicleTripDirection,
    pathTapReloadKey,
    pathForegroundReloadKey,
    loadSelectedVehiclePath,
    publishSelectedVehiclePath,
  ]);
  useEffect(() => {
    if (selectedVehicleId === null) {
      setSelectedVehicleDriverProfile(null);
      return;
    }

    let ignoreResponse = false;
    const vehicleId = selectedVehicleId;
    setSelectedVehicleDriverProfile({ vehicleId, profile: null, loading: true });
    void getVehicleDriverProfile(vehicleId).then((profile) => {
      if (!ignoreResponse) {
        setSelectedVehicleDriverProfile({ vehicleId, profile, loading: false });
      }
    }).catch(() => {
      if (!ignoreResponse) {
        setSelectedVehicleDriverProfile({ vehicleId, profile: null, loading: false });
      }
    });

    return () => {
      ignoreResponse = true;
    };
  }, [selectedVehicleId]);

  useEffect(() => {
    if (!selectedVehicle) {
      vehicleGeocodeRequestId.current += 1;
      vehicleGeocodeRef.current = null;
      setSelectedVehicleLocation('');
      return;
    }

    const previous = vehicleGeocodeRef.current;
    const movedEnough = !previous
      || previous.vehicleId !== selectedVehicle.vehicle_id
      || distanceMeters(
        { latitude: previous.latitude, longitude: previous.longitude },
        { latitude: selectedVehicle.latitude, longitude: selectedVehicle.longitude },
      ) >= 100;
    const lookupIsOld = !previous || Date.now() - previous.requestedAt >= 30_000;
    if (!movedEnough && !lookupIsOld) return;

    const requestId = ++vehicleGeocodeRequestId.current;
    if (!previous || previous.vehicleId !== selectedVehicle.vehicle_id) {
      setSelectedVehicleLocation('Finding vehicle location…');
    }
    vehicleGeocodeRef.current = {
      vehicleId: selectedVehicle.vehicle_id,
      latitude: selectedVehicle.latitude,
      longitude: selectedVehicle.longitude,
      requestedAt: Date.now(),
    };
    void resolveLocationAddress(selectedVehicle.latitude, selectedVehicle.longitude).then((address) => {
      if (requestId === vehicleGeocodeRequestId.current) {
        setSelectedVehicleLocation(address || 'Vehicle address unavailable');
      }
    });
  }, [selectedVehicle?.vehicle_id, selectedVehicle?.latitude, selectedVehicle?.longitude]);
  const visibleDelayNotices = delayNotices.filter(
    (notice) => notice.resumed_at == null && notice.route_id === (queueRouteId ?? selectedRouteId),
  );
  const routeVehicles = useMemo(
    () => vehicles.filter((vehicle) => vehicle.route_id === selectedRouteId),
    [vehicles, selectedRouteId]
  );
  const closeInfoSheet = useCallback(() => {
    setSelectedVehicleId(null);
    setSelectedRouteId(null);
  }, []);
  const sheetHandlePanResponder = useMemo(() => PanResponder.create({
    onStartShouldSetPanResponder: () => true,
    onMoveShouldSetPanResponder: (_, gesture) => gesture.dy > 3 && gesture.dy > Math.abs(gesture.dx),
    onPanResponderMove: (_, gesture) => {
      sheetTranslateY.setValue(Math.max(0, gesture.dy));
    },
    onPanResponderRelease: (_, gesture) => {
      if (gesture.dy > 90 || gesture.vy > 1.1) {
        Animated.timing(sheetTranslateY, {
          toValue: screenHeight,
          duration: 180,
          useNativeDriver: true,
        }).start(({ finished }) => {
          if (finished) {
            closeInfoSheet();
            sheetTranslateY.setValue(0);
          }
        });
        return;
      }
      if (Math.abs(gesture.dy) < 8) {
        closeInfoSheet();
        return;
      }
      Animated.spring(sheetTranslateY, {
        toValue: 0,
        useNativeDriver: true,
        speed: 22,
        bounciness: 4,
      }).start();
    },
  }), [closeInfoSheet, screenHeight, sheetTranslateY]);

  const routeSheetPanResponder = useMemo(() => PanResponder.create({
    onStartShouldSetPanResponder: () => false,
    onMoveShouldSetPanResponderCapture: (_, gesture) => gesture.dy > 2 && gesture.dy > Math.abs(gesture.dx),
    onMoveShouldSetPanResponder: (_, gesture) => gesture.dy > 2 && gesture.dy > Math.abs(gesture.dx),
    onPanResponderTerminationRequest: () => false,
    onShouldBlockNativeResponder: () => true,
    onPanResponderMove: (_, gesture) => {
      routeSheetTranslateY.setValue(Math.max(0, gesture.dy));
    },
    onPanResponderRelease: (_, gesture) => {
      if (gesture.dy > 100 || gesture.vy > 1.1) {
        Animated.timing(routeSheetTranslateY, {
          toValue: screenHeight,
          duration: 200,
          useNativeDriver: true,
        }).start(({ finished }) => {
          if (finished) {
            setRoutePickerOpen(false);
            routeSheetTranslateY.setValue(0);
          }
        });
        return;
      }
      Animated.spring(routeSheetTranslateY, {
        toValue: 0,
        useNativeDriver: true,
        speed: 22,
        bounciness: 4,
      }).start();
    },
    onPanResponderTerminate: () => {
      Animated.spring(routeSheetTranslateY, { toValue: 0, useNativeDriver: true }).start();
    },
  }), [routeSheetTranslateY, screenHeight]);

  useEffect(() => {
    if (routePickerOpen) routeSheetTranslateY.setValue(0);
  }, [routePickerOpen, routeSheetTranslateY]);

  const chooseRoute = (route: CommuterRoute) => {
    setSelectedRouteId(route.route_id);
    setSelectedVehicleId(null);
    setRoutePickerOpen(false);
  };

  const chooseVehicle = (vehicleId: number) => {
    const vehicle = vehicles.find((item) => item.vehicle_id === vehicleId);
    if (!vehicle) return;
    setSelectedVehicleId(vehicleId);
    setPathTapReloadKey((key) => key + 1);
    if (vehicle.route_id != null) setSelectedRouteId(vehicle.route_id);
  };

  const handleJoinPassengerQueue = async (routeId: number) => {
    const position = commuterPositionRef.current;
    const geofence = terminalGeofenceRef.current;
    if (!position || !geofence || !isInsideTerminal(position, geofence)) {
      throw new Error('You must be inside the terminal area to join the queue.');
    }
    const session = await joinPassengerQueue(routeId, position);
    queueSessionRef.current = session;
    exitHeartbeatSentRef.current = false;
    setQueueSession(session);
    setQueueRouteId(session.route_id);
    promptDismissedRef.current = true;
  };

  const handleNoThanks = () => {
    promptDismissedRef.current = true;
    setQueuePromptVisible(false);
  };

  const handleQueueContinue = () => {
    promptDismissedRef.current = true;
    setQueuePromptVisible(false);
  };

  return (
    <View style={styles.screen}>
      <StatusBar style="dark" />
      <CommuterLiveMap
        routes={routes}
        vehicles={vehicles}
        selectedRouteId={selectedRouteId}
        selectedVehicleId={selectedVehicleId}
        selectedVehiclePath={pathForMap}
        approachingVehicleIds={approachingVehicleIds}
        commuterLocation={commuterMapLocation}
        onSelectRoute={(routeId) => { setSelectedRouteId(routeId); setSelectedVehicleId(null); }}
        onSelectVehicle={chooseVehicle}
        onMapLoaded={handleMapLoaded}
      />

      <View style={[styles.locationHeader, { paddingTop: insets.top + 7 }]}>
        <Text style={styles.locationCaption}>
          <Text style={styles.locationPin}>⌖</Text>  {selectedVehicle ? 'Vehicle’s current location' : 'Your current location'}
        </Text>
        <Text numberOfLines={1} style={styles.locationName}>
          {selectedVehicle ? selectedVehicleLocation || 'Finding vehicle location…' : currentLocation}
        </Text>
      </View>

      {approachingVehicleIds.size > 0 && (
        <View style={[styles.approachingNotice, { top: insets.top + 64 }]} accessibilityLiveRegion="polite">
          <View style={styles.approachingNoticeDot} />
          <Text style={styles.approachingNoticeText}>
            {approachingVehicleIds.size === 1 ? 'A vehicle is approaching nearby' : `${approachingVehicleIds.size} vehicles are approaching nearby`}
          </Text>
        </View>
      )}

      {queueSession?.active && (
        <View style={[styles.passengerQueueNotice, { top: insets.top + 64 }]} accessibilityLiveRegion="polite">
          <Ionicons name="people" size={15} color="#17634E" />
          <Text style={styles.passengerQueueNoticeText}>
            In queue{routes.find((route) => route.route_id === queueRouteId)?.destination_name ? ` for ${routes.find((route) => route.route_id === queueRouteId)?.destination_name}` : ''}
          </Text>
        </View>
      )}

      {visibleDelayNotices.length > 0 && (
        <View style={[styles.delayNotice, { top: insets.top + 105 }]} accessibilityLiveRegion="polite">
          <Ionicons name="alert-circle" size={17} color="#8A4A00" />
          <View style={styles.delayNoticeCopy}>
            <Text style={styles.delayNoticeTitle}>Delay on {visibleDelayNotices[0].route_name} route</Text>
            <Text style={styles.delayNoticeText} numberOfLines={2}>
              {visibleDelayNotices[0].details || delayNoticeLabel(visibleDelayNotices[0].reason)}
            </Text>
          </View>
        </View>
      )}

      <Pressable style={[styles.routesButton, { bottom: Math.max(insets.bottom, 12) + 14 }]} onPress={() => setRoutePickerOpen(true)} accessibilityRole="button" accessibilityLabel="Search routes">
        <View style={styles.routesButtonContent}>
          <View style={styles.routesButtonLabel}>
            <Ionicons name="search-outline" size={21} color="#087D99" />
            <Text numberOfLines={1} style={styles.routesButtonText}>{selectedRoute?.destination_name ?? 'Routes'}</Text>
          </View>
          <Ionicons name="chevron-down" size={19} color="#607681" />
        </View>
      </Pressable>

      {error ? <View style={[styles.errorBanner, { top: insets.top + (visibleDelayNotices.length > 0 ? 164 : 112) }]}><Text style={styles.errorText}>{error}</Text><Pressable onPress={() => { void loadRoutes(); void loadVehicles(true); }}><Text style={styles.retryText}>Retry</Text></Pressable></View> : null}
      {mapLoading && <View style={styles.mapLoadingScreen} accessibilityRole="progressbar" accessibilityLabel="Loading map">
        <View style={styles.loadingMessage}>
          <View style={styles.loadingSpinner}>
            <ActivityIndicator size={54} color="#203F4F" />
          </View>
          <Text style={styles.loadingTitle}>Loading Maps, please wait.</Text>
          <Text style={styles.loadingCaption}>This won't take long...</Text>
        </View>
      </View>}

      {(selectedRoute || selectedVehicle) && (
        <Animated.View style={[styles.sheetWrapper, { transform: [{ translateY: sheetTranslateY }] }]}>
          <LinearGradient colors={['#A8E7FF', '#02A8EA']} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[styles.bottomSheet, { paddingBottom: Math.max(insets.bottom, 12) + 10 }]}>
          <View
            {...sheetHandlePanResponder.panHandlers}
            accessible
            accessibilityRole="button"
            accessibilityLabel="Swipe down or tap to close route details"
            style={styles.sheetHandle}
          >
            <View pointerEvents="none" style={styles.handle} />
          </View>
          {selectedVehicle ? (
            <VehicleCard
              vehicle={selectedVehicle}
              route={routes.find((route) => route.route_id === selectedVehicle.route_id) ?? selectedRoute}
              driverProfile={currentVehicleDriverProfile?.profile ?? null}
              driverProfileLoading={currentVehicleDriverProfile?.loading ?? selectedVehicleId !== null}
              onClose={() => setSelectedVehicleId(null)}
            />
          ) : selectedRoute ? (
            <RouteCard route={selectedRoute} vehicleCount={routeVehicles.length} availableCount={availability?.[selectedRoute.route_id] ?? null} onPress={() => setRoutePickerOpen(true)} />
          ) : null}
          </LinearGradient>
        </Animated.View>
      )}

      <Modal visible={routePickerOpen} transparent animationType="slide" onRequestClose={() => setRoutePickerOpen(false)}>
        <View style={styles.modalBackdrop}>
          <Pressable style={StyleSheet.absoluteFill} onPress={() => setRoutePickerOpen(false)} accessibilityLabel="Close route selector" />
          <Animated.View {...routeSheetPanResponder.panHandlers} style={[styles.routeSheet, { paddingBottom: Math.max(insets.bottom, 14) + 12, transform: [{ translateY: routeSheetTranslateY }] }]}>
            <View style={styles.routeSheetDragArea}><View style={styles.routeSheetHandle} /></View>
            <View style={styles.routeSheetHeading}><View><Text style={styles.routeSheetTitle}>Choose your route</Text><Text style={styles.routeSheetSubtitle}>Select a route to see vehicles on the map.</Text></View><Pressable onPress={() => setRoutePickerOpen(false)} style={styles.closeButton}><Text style={styles.closeText}>×</Text></Pressable></View>
            <ScrollView
              showsVerticalScrollIndicator={false}
              contentContainerStyle={styles.routeList}
            >
              {routes.map((route) => {
                const count = vehicles.filter((vehicle) => vehicle.route_id === route.route_id).length;
                const active = route.route_id === selectedRouteId;
                return <Pressable key={route.route_id} style={[styles.routeOption, active && styles.routeOptionActive]} onPress={() => chooseRoute(route)}>
                  <View style={styles.routeOptionCopy}><Text style={styles.routeOptionTitle}>{route.destination_name}</Text><Text style={styles.routeOptionCaption}>{route.origin_name} · {route.distance_km.toFixed(1)} km</Text></View>
                  <Text style={styles.routeOptionCount}>{count} on route</Text>
                </Pressable>;
              })}
              {!routes.length && <Text style={styles.noRoutes}>{loading ? 'Loading routes…' : 'No active routes are available.'}</Text>}
            </ScrollView>
          </Animated.View>
        </View>
      </Modal>

      <PassengerQueueFlow
        visible={queuePromptVisible}
        routes={routes}
        onJoin={handleJoinPassengerQueue}
        onNoThanks={handleNoThanks}
        onContinue={handleQueueContinue}
      />
    </View>
  );
}

function RouteCard({ route, vehicleCount, availableCount, onPress }: { route: CommuterRoute; vehicleCount: number; availableCount: number | null; onPress: () => void }) {
  const [showAvailabilityInfo, setShowAvailabilityInfo] = useState(false);
  const duration = route.average_travel_duration_minutes == null ? '—' : `${Math.round(route.average_travel_duration_minutes)} min`;
  return <Pressable onPress={onPress} style={styles.routeCard}>
    <View style={styles.routeEndpoints}><Text numberOfLines={1} style={styles.endpointText}>{route.origin_name}</Text><Text style={styles.swapIcon}>⇄</Text><Text numberOfLines={1} style={styles.endpointText}>{route.destination_name}</Text></View>
    <View style={styles.routeMetrics}>
      <View style={[styles.metric, availableCount !== null && styles.metricWithAvailability]}><Text style={styles.metricValue}>{duration}</Text><Text style={styles.metricLabel}>Avg. trip duration</Text></View>
      <View style={styles.metricDivider} />
      <View style={[styles.metric, availableCount !== null && styles.metricWithAvailability]}><Text style={styles.metricValue}>{vehicleCount}</Text><Text style={styles.metricLabel}>Vehicles on route</Text></View>
      {availableCount !== null && <>
        <View style={styles.metricDivider} />
        <View style={[styles.metric, styles.metricWithAvailability]}>
          <Text style={styles.metricValue}>{availableCount}</Text>
          <View style={styles.metricLabelRow}>
            <Text style={styles.metricLabel}>Active Vehicles</Text>
            <Pressable
              onPress={(event) => {
                event.stopPropagation();
                setShowAvailabilityInfo((visible) => !visible);
              }}
              hitSlop={8}
              accessibilityRole="button"
              accessibilityLabel="What does Active Vehicles mean?"
              style={styles.metricInfoButton}
            >
              <Text style={styles.metricInfoText}>?</Text>
            </Pressable>
          </View>
        </View>
      </>}
    </View>
    {availableCount !== null && showAvailabilityInfo && (
      <Text style={styles.availabilityCaption}>Vehicles whose drivers confirmed they will go back to the terminal for another trip.</Text>
    )}
  </Pressable>;
}

function VehicleCard({ vehicle, route, driverProfile, driverProfileLoading, onClose }: { vehicle: CommuterVehicle; route: CommuterRoute | null; driverProfile: CommuterVehicleDriverProfile | null; driverProfileLoading: boolean; onClose: () => void }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 15_000);
    return () => clearInterval(timer);
  }, []);

  const heading = vehicle.heading_to
    || (vehicle.trip_direction === 'returning' ? route?.origin_name : route?.destination_name)
    || 'Route information unavailable';
  const directionCaption = vehicle.trip_direction === 'returning' ? 'Returning to' : 'Heading to';
  const elapsedMinutes = vehicle.trip_started_at
    ? Math.max(0, Math.floor((now - Date.parse(vehicle.trip_started_at)) / 60_000))
    : null;
  const elapsedLabel = elapsedMinutes == null
    ? '—'
    : elapsedMinutes >= 60
      ? `${Math.floor(elapsedMinutes / 60)}h ${elapsedMinutes % 60}m`
      : elapsedMinutes === 0 ? '<1 min' : `${elapsedMinutes} min`;
  const formattedLicenseExpiry = driverProfile ? formatPhilippineDate(driverProfile.license_expiry) : '';
  return <View style={styles.vehicleCard}>
    <View style={styles.vehicleCardHeader}><Text style={styles.vehiclePlate}>▣  {vehicle.plate_number.toUpperCase()}</Text><Text style={styles.vehicleBodyNumber}>▰  {vehicle.body_number}</Text><Pressable onPress={onClose} style={styles.vehicleClose}><Text style={styles.vehicleCloseText}>×</Text></Pressable></View>
    {driverProfileLoading && <View style={styles.driverSection}>
      <Text style={styles.driverSectionTitle}>Driver</Text>
      <View style={styles.driverLoading}><ActivityIndicator size="small" color="#24788B" /><Text style={styles.driverSecondaryText}>Loading driver profile…</Text></View>
    </View>}
    {!driverProfileLoading && driverProfile && <View style={styles.driverSection}>
      <Text style={styles.driverSectionTitle}>Driver</Text>
      <View style={styles.driverProfileRow}>
        {driverProfile.photo_url
          ? <Image source={{ uri: driverProfile.photo_url }} style={styles.driverAvatar} accessibilityLabel={`${driverProfile.driver_name} profile photo`} />
          : <View style={styles.driverAvatarPlaceholder}><Ionicons name="person-outline" size={19} color="#24788B" /></View>}
        <View style={styles.driverProfileCopy}>
          <Text style={styles.driverName}>{driverProfile.driver_name}</Text>
          <Text style={styles.driverSecondaryText}>{driverProfile.license_number_masked}</Text>
          {driverProfile.license_status === 'valid'
            ? <Text style={styles.driverLicenseValid}>License valid until {formattedLicenseExpiry}</Text>
            : <Text style={styles.driverLicenseExpired}>License expired</Text>}
        </View>
      </View>
    </View>}
    <Text style={styles.headingCaption}>{directionCaption}</Text>
    <Text numberOfLines={1} style={styles.headingValue}>{heading}</Text>
    <View style={styles.vehicleMetrics}>
      <View style={styles.vehicleMetric}><Text style={styles.vehicleMetricValue}>{formatEta(vehicle.eta_minutes)}</Text><Text style={styles.vehicleMetricLabel}>ETA</Text></View>
      <View style={styles.vehicleMetricDivider} />
      <View style={styles.vehicleMetric}><Text style={styles.vehicleMetricValue}>{elapsedLabel}</Text><Text style={styles.vehicleMetricLabel}>Elapsed time</Text></View>
      <View style={styles.vehicleMetricDivider} />
      <View style={styles.vehicleMetric}><View style={[styles.colorSwatch, { backgroundColor: vehicle.body_color }]} /><Text style={styles.vehicleMetricLabel}>Body color</Text></View>
    </View>
  </View>;
}

function formatPhilippineDate(value: string) {
  const [year, month, day] = value.split('-').map(Number);
  if (!year || !month || !day) return value;
  return new Intl.DateTimeFormat('en-PH', {
    day: 'numeric',
    month: 'short',
    timeZone: 'Asia/Manila',
    year: 'numeric',
  }).format(new Date(Date.UTC(year, month - 1, day, 12)));
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: '#EAE7E4' },
  locationHeader: { position: 'absolute', top: 0, left: 0, right: 0, alignItems: 'center', paddingHorizontal: 15, paddingBottom: 7, backgroundColor: SKY },
  locationCaption: { color: '#17343D', fontFamily: 'Poppins_400Regular', fontSize: 11 },
  locationPin: { color: '#00A9C7', fontSize: 14 },
  locationName: { color: '#111111', fontFamily: 'Poppins_500Medium', fontSize: 13 },
  approachingNotice: { position: 'absolute', left: 16, right: 16, minHeight: 38, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 9, paddingHorizontal: 12, borderWidth: 1, borderColor: '#B9E7D6', borderRadius: 20, backgroundColor: '#F2FFF9', elevation: 4 },
  approachingNoticeDot: { width: 9, height: 9, borderRadius: 5, backgroundColor: '#0A9D74' },
  approachingNoticeText: { color: '#17634E', fontFamily: 'Poppins_500Medium', fontSize: 11 },
  passengerQueueNotice: { position: 'absolute', left: 16, right: 16, minHeight: 38, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8, paddingHorizontal: 12, borderWidth: 1, borderColor: '#B9E7D6', borderRadius: 20, backgroundColor: '#F2FFF9', elevation: 4 },
  passengerQueueNoticeText: { color: '#17634E', fontFamily: 'Poppins_500Medium', fontSize: 11 },
  delayNotice: { position: 'absolute', left: 12, right: 12, minHeight: 54, flexDirection: 'row', alignItems: 'center', gap: 9, paddingHorizontal: 12, paddingVertical: 8, borderWidth: 1, borderColor: '#F1C27C', borderRadius: 11, backgroundColor: '#FFF8E9', elevation: 4 },
  delayNoticeCopy: { flex: 1 },
  delayNoticeTitle: { color: '#704000', fontFamily: 'Poppins_600SemiBold', fontSize: 11 },
  delayNoticeText: { marginTop: 1, color: '#7F5722', fontFamily: 'Poppins_400Regular', fontSize: 10 },
  routesButton: { position: 'absolute', left: 16, right: 16, height: 48, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 15, borderWidth: 1, borderColor: '#D4E4EB', borderRadius: 12, backgroundColor: '#FFFFFF', elevation: 4 },
  routesButtonContent: { width: '100%', flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  routesButtonLabel: { flex: 1, minWidth: 0, flexDirection: 'row', alignItems: 'center', gap: 10 },
  routesButtonText: { flexShrink: 1, color: '#607681', fontFamily: 'Poppins_400Regular', fontSize: 15 },
  errorBanner: { position: 'absolute', left: 12, right: 12, borderRadius: 10, flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', paddingHorizontal: 12, paddingVertical: 9, backgroundColor: '#FFF3E8', elevation: 3 },
  errorText: { flex: 1, color: '#8E4E00', fontSize: 11 },
  retryText: { marginLeft: 10, color: '#087BA2', fontSize: 11, fontWeight: '600' },
  mapLoadingScreen: { ...StyleSheet.absoluteFill, zIndex: 20, alignItems: 'center', justifyContent: 'center', backgroundColor: SKY },
  loadingMessage: { alignItems: 'center' },
  loadingSpinner: { width: 76, height: 76, alignItems: 'center', justifyContent: 'center' },
  loadingTitle: { marginTop: 5, color: '#23485A', fontFamily: 'Poppins_600SemiBold', fontStyle: 'italic', fontSize: 18 },
  loadingCaption: { marginTop: 12, color: '#183B4C', fontFamily: 'Poppins_400Regular_Italic', fontSize: 11 },
  sheetWrapper: { position: 'absolute', left: 0, right: 0, bottom: 0 },
  bottomSheet: { paddingTop: 8, paddingHorizontal: 14, borderTopLeftRadius: 17, borderTopRightRadius: 17 },
  sheetHandle: { alignItems: 'center', justifyContent: 'center', height: 40, marginTop: -8, marginBottom: -2 },
  handle: { width: 68, height: 5, borderRadius: 4, backgroundColor: '#1B1B1B' },
  routeCard: { minHeight: 86, justifyContent: 'center', paddingHorizontal: 12, paddingVertical: 9, borderRadius: 6, backgroundColor: '#EAE7E4' },
  routeEndpoints: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8 },
  endpointText: { flex: 1, color: '#111111', fontFamily: 'Poppins_500Medium', fontSize: 13, textAlign: 'center' },
  swapIcon: { color: '#385763', fontSize: 16 },
  routeMetrics: { marginTop: 10, flexDirection: 'row', alignItems: 'center', justifyContent: 'center' },
  metric: { width: '45%', alignItems: 'center' },
  metricWithAvailability: { width: '33%' },
  metricValue: { color: '#121212', fontFamily: 'Poppins_500Medium', fontSize: 13 },
  metricLabel: { color: '#4A4A4A', fontFamily: 'Poppins_400Regular', fontSize: 8 },
  metricLabelRow: { flexDirection: 'row', alignItems: 'center', gap: 3 },
  metricInfoButton: { width: 13, height: 13, alignItems: 'center', justifyContent: 'center', borderRadius: 7, backgroundColor: '#D7E5E9' },
  metricInfoText: { color: '#385763', fontFamily: 'Poppins_500Medium', fontSize: 8, lineHeight: 11 },
  availabilityCaption: { marginTop: 6, color: '#4A4A4A', fontFamily: 'Poppins_400Regular', fontSize: 8, textAlign: 'center' },
  metricDivider: { width: 1, height: 26, backgroundColor: '#BEBBB8' },
  vehicleCard: { minHeight: 142, paddingHorizontal: 12, paddingTop: 8, paddingBottom: 10, borderRadius: 6, backgroundColor: '#EAE7E4' },
  vehicleCardHeader: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 6 },
  vehiclePlate: { flex: 1, color: '#172E37', fontFamily: 'Poppins_500Medium', fontSize: 11 },
  vehicleBodyNumber: { color: '#172E37', fontFamily: 'Poppins_500Medium', fontSize: 11 },
  vehicleClose: { width: 24, height: 24, alignItems: 'center', justifyContent: 'center' },
  vehicleCloseText: { color: '#62757C', fontSize: 22, lineHeight: 24 },
  headingCaption: { marginTop: 3, color: '#4A4A4A', fontFamily: 'Poppins_400Regular', fontSize: 9 },
  headingValue: { color: '#101820', fontFamily: 'Poppins_500Medium', fontSize: 21, textAlign: 'center' },
  vehicleMetrics: { marginTop: 6, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-around' },
  vehicleMetric: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  vehicleMetricValue: { color: '#111111', fontFamily: 'Poppins_500Medium', fontSize: 14 },
  vehicleMetricLabel: { color: '#424242', fontFamily: 'Poppins_400Regular', fontSize: 8 },
  vehicleMetricDivider: { width: 1, height: 25, backgroundColor: '#BEBBB8' },
  colorSwatch: { width: 17, height: 17, borderRadius: 4, borderWidth: 1, borderColor: '#888888', marginBottom: 2 },
  driverSection: { marginTop: 7, paddingTop: 6, borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: '#C9D8DB' },
  driverSectionTitle: { color: '#172E37', fontFamily: 'Poppins_500Medium', fontSize: 10 },
  driverLoading: { flexDirection: 'row', alignItems: 'center', gap: 7, marginTop: 5 },
  driverProfileRow: { flexDirection: 'row', alignItems: 'center', gap: 9, marginTop: 5 },
  driverAvatar: { width: 36, height: 36, borderRadius: 18 },
  driverAvatarPlaceholder: { width: 36, height: 36, alignItems: 'center', justifyContent: 'center', borderRadius: 18, backgroundColor: '#D8E9EC' },
  driverProfileCopy: { flex: 1 },
  driverName: { color: '#172E37', fontFamily: 'Poppins_500Medium', fontSize: 11 },
  driverSecondaryText: { color: '#4A4A4A', fontFamily: 'Poppins_400Regular', fontSize: 9 },
  driverLicenseValid: { color: '#267144', fontFamily: 'Poppins_500Medium', fontSize: 9 },
  driverLicenseExpired: { color: '#B42318', fontFamily: 'Poppins_500Medium', fontSize: 9 },
  modalBackdrop: { flex: 1, justifyContent: 'flex-end', backgroundColor: 'rgba(9, 33, 45, 0.34)' },
  routeSheet: { maxHeight: '76%', paddingTop: 8, paddingHorizontal: 18, borderTopLeftRadius: 22, borderTopRightRadius: 22, backgroundColor: '#F8FCFE' },
  routeSheetDragArea: { alignSelf: 'center', width: '100%', height: 28, alignItems: 'center', justifyContent: 'center' },
  routeSheetHandle: { width: 52, height: 5, borderRadius: 4, backgroundColor: '#9FB2B9' },
  routeSheetHeading: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginBottom: 14 },
  routeSheetTitle: { color: '#183B4C', fontFamily: 'Poppins_600SemiBold', fontSize: 17 },
  routeSheetSubtitle: { marginTop: 2, color: '#607681', fontFamily: 'Poppins_400Regular', fontSize: 10 },
  closeButton: { width: 34, height: 34, alignItems: 'center', justifyContent: 'center', borderRadius: 17, backgroundColor: '#E7F1F5' },
  closeText: { color: '#536B75', fontSize: 23, lineHeight: 26 },
  routeList: { paddingBottom: 10, gap: 8 },
  routeOption: { minHeight: 62, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 10, paddingHorizontal: 13, borderWidth: 1, borderColor: '#D2E1E7', borderRadius: 12, backgroundColor: '#FFFFFF' },
  routeOptionActive: { borderColor: '#09A5D2', backgroundColor: '#E9F8FC' },
  routeOptionCopy: { flex: 1 },
  routeOptionTitle: { color: '#193C4B', fontFamily: 'Poppins_500Medium', fontSize: 13 },
  routeOptionCaption: { color: '#657A83', fontFamily: 'Poppins_400Regular', fontSize: 9 },
  routeOptionCount: { color: '#1A758F', fontFamily: 'Poppins_500Medium', fontSize: 9 },
  noRoutes: { padding: 20, color: '#667D86', fontSize: 12, textAlign: 'center' },
});
