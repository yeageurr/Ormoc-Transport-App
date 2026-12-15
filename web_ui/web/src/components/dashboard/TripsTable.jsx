const formatTime = (value) => value
  ? new Date(value).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })
  : "—";

const formatDateTime = (value) => value
  ? new Date(value).toLocaleString([], {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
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

const vehicleCell = (trip) => (
  <>
    <span className="block font-medium">{trip.plate_number}</span>
    <span className="mt-1 block text-xs text-[#647c87]">Body {trip.body_number}</span>
  </>
);

const routeCell = (trip) => `${trip.origin_terminal_name} → ${trip.destination_name}`;

const elapsedCell = (trip) => (
  <span className="inline-flex items-center gap-2 whitespace-nowrap">
    {formatMinutes(trip.elapsed_minutes)}
    {trip.overdue && <span title={`Expected about ${formatMinutes(trip.average_duration_minutes)}`} className="rounded-full border border-[#f2d9a8] bg-[#fff8e8] px-2 py-0.5 text-[11px] font-medium text-[#8a5b12]">Overdue</span>}
    {trip.stationary && <span title="Has not moved for about 10 minutes" className="rounded-full border border-[#b8d2df] bg-[#eef8ff] px-2 py-0.5 text-[11px] font-medium text-[#17658c]">Stationary</span>}
  </span>
);

const columnsByVariant = {
  outgoing: [
    { key: "vehicle", label: "Vehicle", render: vehicleCell },
    { key: "route", label: "Route", render: routeCell },
    { key: "departed", label: "Departed", render: (trip) => formatTime(trip.time_departed) },
    { key: "elapsed", label: "Elapsed", render: elapsedCell },
    {
      key: "eta",
      label: "ETA",
      render: (trip) => trip.eta_minutes === null
        ? <span className="text-[#718792]">ETA unavailable</span>
        : formatMinutes(trip.eta_minutes),
    },
  ],
  incoming: [
    { key: "vehicle", label: "Vehicle", render: vehicleCell },
    { key: "route", label: "Route", render: routeCell },
    { key: "departed", label: "Departed", render: (trip) => formatTime(trip.time_departed) },
    { key: "elapsed", label: "Elapsed", render: elapsedCell },
    {
      key: "eta",
      label: "ETA",
      render: (trip) => trip.eta_minutes === null
        ? <span className="text-[#718792]">ETA unavailable</span>
        : formatMinutes(trip.eta_minutes),
    },
    { key: "distance", label: "Distance", render: (trip) => `~${Math.round(trip.distance_to_terminal_meters)} m` },
  ],
  attention: [
    { key: "vehicle", label: "Vehicle", render: vehicleCell },
    { key: "route", label: "Route", render: routeCell },
    {
      key: "distance",
      label: "Distance to terminal",
      render: (trip) => trip.distance_to_terminal_meters === null || trip.distance_to_terminal_meters === undefined
        ? "Unknown"
        : `~${Math.round(trip.distance_to_terminal_meters)} m`,
    },
    { key: "elapsed", label: "Elapsed", render: elapsedCell },
    {
      key: "eta",
      label: "ETA",
      render: (trip) => trip.eta_minutes === null
        ? <span className="text-[#718792]">ETA unavailable</span>
        : formatMinutes(trip.eta_minutes),
    },
  ],
  recent: [
    { key: "vehicle", label: "Vehicle", render: vehicleCell },
    { key: "route", label: "Route", render: routeCell },
    { key: "departed", label: "Departed", render: (trip) => formatDateTime(trip.time_departed) },
    { key: "arrived", label: "Arrived", render: (trip) => formatDateTime(trip.time_arrived) },
    {
      key: "duration",
      label: "Duration",
      render: (trip) => (
        <span className="inline-flex items-center gap-2">
          {formatMinutes(trip.duration_minutes)}
          {trip.auto_ended && <span className="rounded-full border border-[#f2d9a8] bg-[#fff8e8] px-2 py-0.5 text-xs font-medium text-[#8a5b12]">Auto-ended</span>}
        </span>
      ),
    },
  ],
};

export default function TripsTable({
  title,
  description,
  variant,
  trips,
  emptyMessage,
  isLoading,
  hasLoadError,
  refreshError,
  onViewDetails,
}) {
  const columns = columnsByVariant[variant];

  return (
    <section className="flex min-w-0 flex-col rounded-[5px] border border-[#a8d5e8] bg-white px-[10px] py-[7px]">
      <div className="flex shrink-0 flex-wrap items-start justify-between gap-2 border-b border-[#e3edf1] px-[9px] py-3">
        <div>
          <h2 className="m-0 text-base font-semibold text-[#244659]">{title}</h2>
          {description && <p className="mb-0 mt-1 text-xs text-[#647c87]">{description}</p>}
        </div>
        {refreshError && <span role="status" className="text-xs font-medium text-[#a33a3a]">Could not refresh</span>}
      </div>

      {isLoading ? (
        <p className="p-5 text-sm text-[#718792]">Loading {title.toLowerCase()}…</p>
      ) : hasLoadError ? (
        <p role="alert" className="p-5 text-sm text-[#a33a3a]">{hasLoadError}</p>
      ) : trips.length === 0 ? (
        <p className="m-0 px-4 py-8 text-center text-sm text-[#718792]">{emptyMessage}</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[680px] border-collapse text-left text-[13px] text-[#29485a]">
            <thead className="bg-white">
              <tr>
                {columns.map((column) => (
                  <th key={column.key} className="border-b border-[#9daeb7] px-3 py-3 font-semibold">{column.label}</th>
                ))}
                {onViewDetails && <th className="border-b border-[#9daeb7] px-3 py-3 font-semibold">Details</th>}
              </tr>
            </thead>
            <tbody>
              {trips.map((trip) => (
                <tr key={trip.trip_id} className="border-b border-[#d6e2e8] last:border-b-0 hover:bg-[#f5fbff]">
                  {columns.map((column) => (
                    <td key={column.key} className="px-3 py-3">{column.render(trip)}</td>
                  ))}
                  {onViewDetails && <td className="px-3 py-3">
                    <button
                      type="button"
                      onClick={() => onViewDetails(trip)}
                      aria-label={`View details for trip ${trip.trip_id}`}
                      className="inline-flex min-h-8 items-center justify-center rounded-md border border-[#b8d2df] bg-white px-2.5 py-1 text-xs font-medium text-[#17658c] transition-colors hover:bg-[#eef8ff]"
                    >
                      Details
                    </button>
                  </td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
