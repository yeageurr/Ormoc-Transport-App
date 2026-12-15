import { useCallback, useEffect, useRef, useState } from "react";
import { LoaderCircle } from "lucide-react";
import { askDriverAvailability, getAvailabilityOverview } from "../../api/availabilityAPI";
import { getDashboardTrips } from "../../api/dashboardTripsAPI";
import { getRoutes } from "../../api/routesAPI";
import TripsTable from "../../components/dashboard/TripsTable";
import TripDetailsModal from "../../components/modals/TripDetailsModal";
import PageHeader from "../../components/ui/PageHeader";
import StatCard from "../../components/ui/StatCard";
import Toast from "../../components/ui/Toast";
import setTitle from "../../components/pageTitle";

const REFRESH_INTERVAL_MS = 15000;

function routeLabel(routeId, routeNames) {
  return routeNames[routeId] || `Route ${routeId}`;
}

function relativeTime(value) {
  const seconds = Math.max(0, Math.floor((Date.now() - new Date(value).getTime()) / 1000));
  if (seconds < 60) return `${seconds} s ago`;
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.floor(minutes / 60);
  return `${hours} hr ago`;
}

function statusFor(driver) {
  if (driver.on_trip) return "Trip in progress";
  if (driver.request_status === "pending") return "Request pending";
  if (driver.request_status === "confirmed") {
    const expiry = driver.request_expires_at
      ? new Date(driver.request_expires_at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })
      : "—";
    return `Confirmed until ${expiry}`;
  }
  if (driver.request_status === "declined") return "Declined";
  if (driver.request_status === "expired") return "Request expired";
  if (driver.route_id === null) return "No previous trip";
  return "Available to ask";
}

function blockedReason(reason) {
  if (reason === "trip_in_progress") return "Driver is on a trip";
  if (reason === "no_previous_trip") return "No previous trip to pick a route";
  if (reason === "request_pending") return "Waiting for the driver's answer";
  return "";
}

function statusTone(driver) {
  if (driver.on_trip) return "border-[#b8dcf2] bg-[#eef8ff] text-[#17658c]";
  if (driver.request_status === "pending") return "border-[#f2d9a8] bg-[#fff8e8] text-[#8a5b12]";
  if (driver.request_status === "confirmed") return "border-[#c8e5d4] bg-[#eef9f2] text-[#39734e]";
  if (driver.request_status === "declined" || driver.request_status === "expired") return "border-[#d6e2e8] bg-[#f2f6f8] text-[#647c87]";
  if (driver.route_id === null) return "border-[#f2d9a8] bg-[#fff8e8] text-[#8a5b12]";
  return "border-[#c8e5d4] bg-[#eef9f2] text-[#39734e]";
}

export default function Dashboard() {
  setTitle("Dashboard");
  const [overview, setOverview] = useState(null);
  const [tripData, setTripData] = useState(null);
  const [routeNames, setRouteNames] = useState({});
  const [isLoading, setIsLoading] = useState(true);
  const [isTripsLoading, setIsTripsLoading] = useState(true);
  const [isOverviewRefreshing, setIsOverviewRefreshing] = useState(false);
  const [isTripsRefreshing, setIsTripsRefreshing] = useState(false);
  const [refreshError, setRefreshError] = useState(false);
  const [tripsHasLoadError, setTripsHasLoadError] = useState("");
  const [tripsRefreshError, setTripsRefreshError] = useState(false);
  const [toast, setToast] = useState(null);
  const [selectedTripId, setSelectedTripId] = useState(null);
  const [askingDriverIds, setAskingDriverIds] = useState(() => new Set());
  const requestCounter = useRef(0);
  const hasLoaded = useRef(false);
  const tripsRequestCounter = useRef(0);
  const hasLoadedTrips = useRef(false);

  const refreshOverview = useCallback(async () => {
    const requestId = requestCounter.current + 1;
    requestCounter.current = requestId;
    if (hasLoaded.current) setIsOverviewRefreshing(true);
    setRefreshError(false);

    try {
      const data = await getAvailabilityOverview();
      if (requestId !== requestCounter.current) return;
      setOverview(data);
      hasLoaded.current = true;
      setRefreshError(false);
    } catch {
      if (requestId !== requestCounter.current) return;
      setRefreshError(true);
    } finally {
      if (requestId === requestCounter.current) {
        setIsLoading(false);
        setIsOverviewRefreshing(false);
      }
    }
  }, []);

  const refreshTrips = useCallback(async () => {
    const requestId = tripsRequestCounter.current + 1;
    tripsRequestCounter.current = requestId;
    if (hasLoadedTrips.current) setIsTripsRefreshing(true);
    setTripsRefreshError(false);

    try {
      const data = await getDashboardTrips();
      if (requestId !== tripsRequestCounter.current) return;
      setTripData(data);
      hasLoadedTrips.current = true;
      setTripsHasLoadError("");
      setTripsRefreshError(false);
    } catch (error) {
      if (requestId !== tripsRequestCounter.current) return;
      if (!hasLoadedTrips.current) {
        setTripsHasLoadError(error?.message || "Could not load trip information.");
      } else {
        setTripsRefreshError(true);
      }
    } finally {
      if (requestId === tripsRequestCounter.current) {
        setIsTripsLoading(false);
        setIsTripsRefreshing(false);
      }
    }
  }, []);

  const refreshAll = useCallback(() => {
    refreshOverview();
    refreshTrips();
  }, [refreshOverview, refreshTrips]);

  const closeTripDetails = useCallback(() => setSelectedTripId(null), []);

  useEffect(() => {
    let isMounted = true;
    const initialRefresh = window.setTimeout(refreshAll, 0);

    getRoutes()
      .then((routes) => {
        if (!isMounted || !Array.isArray(routes)) return;
        const names = Object.fromEntries(
          routes
            .filter((route) => route?.route_id !== null && route?.route_id !== undefined && route?.destination?.name)
            .map((route) => [route.route_id, route.destination.name]),
        );
        setRouteNames(names);
      })
      .catch(() => {});

    const interval = window.setInterval(() => {
      if (!document.hidden) refreshAll();
    }, REFRESH_INTERVAL_MS);
    const handleVisibilityChange = () => {
      if (!document.hidden) refreshAll();
    };
    document.addEventListener("visibilitychange", handleVisibilityChange);

    return () => {
      isMounted = false;
      requestCounter.current += 1;
      tripsRequestCounter.current += 1;
      window.clearTimeout(initialRefresh);
      window.clearInterval(interval);
      document.removeEventListener("visibilitychange", handleVisibilityChange);
    };
  }, [refreshAll, refreshOverview]);

  const handleAsk = async (driver) => {
    setAskingDriverIds((current) => new Set(current).add(driver.user_id));
    try {
      await askDriverAvailability(driver.user_id);
      setToast({ type: "success", message: `Availability request sent to ${driver.name}` });
    } catch (error) {
      const message = error?.response?.data?.error?.message || error?.message || "Could not send the request.";
      setToast({ type: "error", message });
    } finally {
      setAskingDriverIds((current) => {
        const next = new Set(current);
        next.delete(driver.user_id);
        return next;
      });
      refreshOverview();
    }
  };

  const drivers = overview?.drivers || [];
  const routes = overview?.routes || [];
  const outgoingTrips = tripData?.outgoing || [];
  const incomingTrips = tripData?.incoming || [];
  const attentionTrips = tripData?.attention || [];
  const recentTrips = tripData?.recent || [];
  const routeCountsById = new Map((tripData?.route_counts || []).map((count) => [count.route_id, count]));
  const showRouteCounts = tripData !== null && !tripsHasLoadError && !tripsRefreshError;
  const isRefreshing = isOverviewRefreshing || isTripsRefreshing;

  return (
    <div className="flex min-h-0 flex-1 flex-col overflow-auto">
      <Toast toast={toast} onDismiss={() => setToast(null)} />
      <div className="[&_h1]:!text-slate-800">
        <PageHeader title="Dashboard" onRefresh={refreshAll} isRefreshing={isRefreshing} />
      </div>

      {routes.length > 0 && (
        <div className="mb-6 grid grid-cols-1 gap-3 [&_span]:!text-slate-800 sm:grid-cols-2 xl:grid-cols-3">
          {routes.map((route) => {
            const routeCount = routeCountsById.get(route.route_id);
            const subtext = showRouteCounts ? <>
              <span>available vehicles</span>
              <br />
              <span>Heading out: {routeCount?.outgoing_count ?? 0} · Returning: {routeCount?.returning_count ?? 0}</span>
            </> : "available vehicles";
            return <StatCard
              key={route.route_id}
              label={routeLabel(route.route_id, routeNames)}
              value={route.available_count}
              subtext={subtext}
            />;
          })}
        </div>
      )}

      <div className="mb-6 grid grid-cols-1 gap-4 xl:grid-cols-2">
        <TripsTable
          title="Outgoing"
          variant="outgoing"
          trips={outgoingTrips}
          emptyMessage="No trips heading out right now."
          isLoading={isTripsLoading}
          hasLoadError={tripsHasLoadError}
          refreshError={tripsRefreshError}
          onViewDetails={(trip) => setSelectedTripId(trip.trip_id)}
        />
        <TripsTable
          title="Incoming"
          variant="incoming"
          trips={incomingTrips}
          emptyMessage={`No vehicles within ${tripData?.incoming_distance_meters} m of the terminal.`}
          isLoading={isTripsLoading}
          hasLoadError={tripsHasLoadError}
          refreshError={tripsRefreshError}
          onViewDetails={(trip) => setSelectedTripId(trip.trip_id)}
        />
      </div>

      <div className="mb-6">
        <TripsTable
          title="Returning, needs attention"
          variant="attention"
          trips={attentionTrips}
          emptyMessage="No returning vehicles need attention."
          isLoading={isTripsLoading}
          hasLoadError={tripsHasLoadError}
          refreshError={tripsRefreshError}
          onViewDetails={(trip) => setSelectedTripId(trip.trip_id)}
        />
      </div>

      <section className="flex flex-col rounded-[5px] border border-[#a8d5e8] bg-white px-[10px] py-[7px]">
        <div className="flex shrink-0 flex-wrap items-start justify-between gap-2 border-b border-[#e3edf1] px-[9px] py-3">
          <div>
            <h2 className="m-0 text-base font-semibold text-[#244659]">Active drivers</h2>
            <p className="mb-0 mt-1 text-xs text-[#647c87]">Only drivers who are active and not on a trip can be asked.</p>
          </div>
          {refreshError && <span role="status" className="text-xs font-medium text-[#a33a3a]">Could not refresh</span>}
        </div>

        {isLoading ? (
          <p className="p-5 text-sm text-[#718792]">Loading active drivers…</p>
        ) : !overview && refreshError ? (
          <p role="alert" className="p-5 text-sm text-[#a33a3a]">Could not load active drivers. Use refresh to try again.</p>
        ) : drivers.length === 0 ? (
          <div className="flex flex-1 flex-col items-center justify-center px-4 py-10 text-center text-[#718792]">
            <p className="m-0 text-base font-semibold text-[#29485a]">No drivers are active right now.</p>
            <p className="mb-0 mt-2 max-w-xl text-sm">A driver counts as active when the driver app was open on the Home screen in the last 2 minutes.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] border-collapse text-left text-[13px] text-[#29485a]">
              <thead className="bg-white">
                <tr>
                  {["Driver", "Route", "Last seen", "Status", "Action"].map((label) => (
                    <th key={label} className="border-b border-[#9daeb7] px-3 py-3 font-semibold">{label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {drivers.map((driver) => {
                  const isAsking = askingDriverIds.has(driver.user_id);
                  const reason = blockedReason(driver.ask_blocked_reason);
                  return (
                    <tr key={driver.user_id} className="border-b border-[#d6e2e8] last:border-b-0 hover:bg-[#f5fbff]">
                      <td className="px-3 py-3">
                        <span className="block font-medium">{driver.name}</span>
                        <span className="mt-1 block text-xs text-[#718792]">{driver.driver_code}</span>
                      </td>
                      <td className="px-3 py-3">{driver.route_id === null ? "-" : routeLabel(driver.route_id, routeNames)}</td>
                      <td className="px-3 py-3 whitespace-nowrap">{relativeTime(driver.last_seen_at)}</td>
                      <td className="px-3 py-3">
                        <span className={`inline-flex max-w-full items-center rounded-full border px-2.5 py-1 text-xs font-medium ${statusTone(driver)}`}>
                          {statusFor(driver)}
                        </span>
                      </td>
                      <td className="px-3 py-2">
                        <div className="flex flex-col items-start gap-1">
                          <button
                            type="button"
                            disabled={!driver.can_ask || isAsking}
                            title={reason || "Ask driver to return to the terminal"}
                            onClick={() => handleAsk(driver)}
                            className="inline-flex min-h-9 items-center justify-center gap-2 rounded-md bg-[#087f5b] px-3 py-1.5 text-sm font-medium text-white transition-colors hover:bg-[#066c4d] disabled:cursor-not-allowed disabled:opacity-50"
                          >
                            {isAsking && <LoaderCircle aria-hidden="true" className="h-4 w-4 animate-spin" />}
                            {isAsking ? "Asking…" : "Ask"}
                          </button>
                          {reason && <span className="text-xs text-[#647c87]">{reason}</span>}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <div className="mt-6">
        <TripsTable
          title="Recent trips"
          variant="recent"
          trips={recentTrips}
          emptyMessage="No completed trips yet."
          isLoading={isTripsLoading}
          hasLoadError={tripsHasLoadError}
          refreshError={tripsRefreshError}
          onViewDetails={(trip) => setSelectedTripId(trip.trip_id)}
        />
      </div>
      {selectedTripId !== null && <TripDetailsModal tripId={selectedTripId} onClose={closeTripDetails} />}
    </div>
  );
}
