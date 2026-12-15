import { useCallback, useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import { getDashboardTripDetail } from "../../api/dashboardTripsAPI";

const formatDateTime = (value) => value
  ? new Date(value).toLocaleString([], {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  })
  : "—";

const formatDate = (value) => value
  ? new Date(value).toLocaleDateString([], {
    year: "numeric",
    month: "short",
    day: "numeric",
  })
  : "—";

const formatMinutes = (value) => {
  if (value === null || value === undefined) return "—";
  if (value < 1) return "< 1 min";
  const minutes = Math.round(value);
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  const remainingMinutes = minutes % 60;
  return remainingMinutes ? `${hours} h ${remainingMinutes} min` : `${hours} h`;
};

const displayValue = (value) => value === null || value === undefined || value === "" ? "—" : value;
const titleCase = (value) => value
  ? String(value).replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase())
  : "—";
const formatDistance = (value) => value === null || value === undefined
  ? "—"
  : `${Number(value).toLocaleString([], { maximumFractionDigits: 2 })} km`;
const formatSpeed = (value) => value === null || value === undefined
  ? "—"
  : `${Number(value).toLocaleString([], { maximumFractionDigits: 2 })} km/h`;

function DetailPair({ label, children }) {
  return <div className="flex min-w-0 items-start justify-between gap-4 border-b border-[#e4edf1] py-2 last:border-0">
    <dt className="shrink-0 text-sm text-[#718792]">{label}</dt>
    <dd className="m-0 min-w-0 break-words text-right text-sm font-medium text-[#29485a]">{children}</dd>
  </div>;
}

export default function TripDetailsModal({ tripId, onClose }) {
  const [trip, setTrip] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const requestCounter = useRef(0);
  const dialogRef = useRef(null);

  const loadTrip = useCallback(async () => {
    const requestId = requestCounter.current + 1;
    requestCounter.current = requestId;
    setLoading(true);
    setError(null);
    setTrip(null);

    try {
      const data = await getDashboardTripDetail(tripId);
      if (requestId !== requestCounter.current) return;
      setTrip(data);
    } catch (requestError) {
      if (requestId !== requestCounter.current) return;
      setError(requestError?.status === 404 || requestError?.response?.status === 404 ? "This trip could not be found." : "Could not load trip details.");
    } finally {
      if (requestId === requestCounter.current) setLoading(false);
    }
  }, [tripId]);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadTrip();
    });
    return () => {
      cancelled = true;
      requestCounter.current += 1;
    };
  }, [loadTrip]);

  useEffect(() => {
    const previousActiveElement = document.activeElement;
    dialogRef.current?.focus();
    const handleKeyDown = (event) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      if (previousActiveElement instanceof HTMLElement && previousActiveElement.isConnected) {
        previousActiveElement.focus();
      }
    };
  }, [onClose]);

  return <div
    className="fixed inset-0 z-[100] flex items-center justify-center bg-[#173b4e]/45 p-3 sm:p-5"
    onMouseDown={(event) => event.target === event.currentTarget && onClose()}
  >
    <section
      ref={dialogRef}
      role="dialog"
      aria-modal="true"
      aria-labelledby="trip-details-title"
      tabIndex={-1}
      className="max-h-[92vh] w-full max-w-[760px] overflow-y-auto rounded-xl border border-[#d4e4eb] bg-[#f5fbff] shadow-[0_18px_55px_rgba(10,44,63,0.24)] outline-none"
    >
      <header className="flex items-center justify-between gap-3 border-b border-[#d4e4eb] px-4 py-3 sm:px-5">
        <h2 id="trip-details-title" className="m-0 text-lg font-semibold text-[#173b4e]">Trip details</h2>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close trip details"
          className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-md border-0 bg-transparent text-[#52636b] hover:bg-[#e5f2f7] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#168dff]"
        >
          <X size={19} />
        </button>
      </header>

      <div className="p-4 sm:p-5">
        {loading ? <p role="status" className="m-0 py-8 text-center text-sm text-[#647c87]">Loading trip details…</p> : error ? <div className="py-5 text-center">
          <p role="alert" className="m-0 text-sm text-[#a33a3a]">{error}</p>
          {error !== "This trip could not be found." && <button
            type="button"
            onClick={() => void loadTrip()}
            className="mt-4 inline-flex min-h-9 items-center justify-center rounded-md border border-[#b8d2df] bg-white px-4 text-sm font-medium text-[#17658c] hover:bg-[#eef8ff]"
          >Retry</button>}
        </div> : trip && <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
          <section aria-labelledby="trip-details-trip-heading" className="rounded-lg border border-[#d7e8ef] bg-white px-4 py-3">
            <h3 id="trip-details-trip-heading" className="mb-1 mt-0 text-sm font-semibold text-[#244659]">Trip</h3>
            <dl className="m-0">
              <DetailPair label="Trip ID">{displayValue(trip.trip_id)}</DetailPair>
              <DetailPair label="Vehicle">{`${displayValue(trip.plate_number)} · Body ${displayValue(trip.body_number)}`}</DetailPair>
              <DetailPair label="Route">{`${displayValue(trip.origin_terminal_name)} → ${displayValue(trip.destination_name)}`}</DetailPair>
              <DetailPair label="Status"><span className="inline-flex flex-wrap items-center justify-end gap-2">{titleCase(trip.status)}{trip.auto_ended && <span className="rounded-full border border-[#f2d9a8] bg-[#fff8e8] px-2 py-0.5 text-xs font-medium text-[#8a5b12]">Auto-ended</span>}</span></DetailPair>
              <DetailPair label="Departed">{formatDateTime(trip.time_departed)}</DetailPair>
              <DetailPair label="Arrived">{formatDateTime(trip.time_arrived)}</DetailPair>
              <DetailPair label="Duration">{formatMinutes(trip.duration_minutes)}</DetailPair>
              <DetailPair label="Distance traveled">{formatDistance(trip.distance_traveled_km)}</DetailPair>
              <DetailPair label="Average speed">{formatSpeed(trip.average_speed_km)}</DetailPair>
            </dl>
          </section>

          <section aria-labelledby="trip-details-driver-heading" className="rounded-lg border border-[#d7e8ef] bg-white px-4 py-3">
            <h3 id="trip-details-driver-heading" className="mb-1 mt-0 text-sm font-semibold text-[#244659]">Driver</h3>
            <dl className="m-0">
              <DetailPair label="Name">{displayValue(trip.driver_name)}</DetailPair>
              <DetailPair label="Driver code">{displayValue(trip.driver_code)}</DetailPair>
              <DetailPair label="Contact number">{displayValue(trip.contact_number)}</DetailPair>
              <DetailPair label="Email">{displayValue(trip.email)}</DetailPair>
              <DetailPair label="License number">{displayValue(trip.license_number)}</DetailPair>
              <DetailPair label="License expiry">{formatDate(trip.license_expiry)}</DetailPair>
            </dl>
          </section>
        </div>}
      </div>
    </section>
  </div>;
}
