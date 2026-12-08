import { useEffect, useMemo, useState } from "react";
import { Eye, Pencil, CarFront } from "lucide-react";
import { getVehicles } from "../../api/vehiclesAPI";
import EditVehicleModal from "../../components/modals/EditVehicleModal";
import VehicleDetailsModal from "../../components/modals/VehicleDetailsModal";
import Toast from "../../components/ui/Toast";
import { AdminSearchField } from "../../components/ui/AdminToolbarControls";
import setTitle from "../../components/pageTitle";

const personName = (person) => person ? `${person.first_name} ${person.last_name}` : "—";
const humanize = (value) => String(value || "Unknown").replaceAll("_", " ").replaceAll("-", " ");
const titleCase = (value) => humanize(value).replace(/\b\w/g, (letter) => letter.toUpperCase());
const dateParts = (value) => new Intl.DateTimeFormat("en-CA", {
  timeZone: "Asia/Manila", year: "numeric", month: "2-digit", day: "2-digit",
}).format(new Date(value));
const dateLabel = (value) => value ? new Intl.DateTimeFormat("en-PH", {
  timeZone: "Asia/Manila", year: "numeric", month: "short", day: "numeric",
}).format(new Date(value)) : "Not recorded";

function registrationStatus(value, isRegistered) {
  if (!value) return { tone: "border-[#d6e2e8] bg-[#f2f6f8] text-[#647c87]", label: "Not recorded" };
  const today = dateParts(new Date());
  const expiry = dateParts(value);
  const remaining = (Date.parse(`${expiry}T00:00:00Z`) - Date.parse(`${today}T00:00:00Z`)) / 86400000;
  if (remaining < 0) return { tone: "border-[#f4c7c7] bg-[#fff0f0] text-[#a33a3a]", label: "Expired" };
  if (remaining <= 30) return { tone: "border-[#f2d9a8] bg-[#fff8e8] text-[#8a5b12]", label: "Expires soon" };
  return { tone: isRegistered ? "border-[#c8e5d4] bg-[#eef9f2] text-[#39734e]" : "border-[#d6e2e8] bg-[#f2f6f8] text-[#647c87]", label: isRegistered ? "Valid" : "Not registered" };
}

function StatusBadge({ value, kind = "neutral" }) {
  const tone = kind === "condition"
    ? value === "new" ? "border-[#b8dcf2] bg-[#eef8ff] text-[#17658c]"
      : value === "operational" ? "border-[#c8e5d4] bg-[#eef9f2] text-[#39734e]"
        : value === "under_maintenance" ? "border-[#f2d9a8] bg-[#fff8e8] text-[#8a5b12]"
          : "border-[#d6e2e8] bg-[#f2f6f8] text-[#486371]"
    : kind === "activity"
      ? value === "active" ? "border-[#c8e5d4] bg-[#eef9f2] text-[#39734e]"
        : value === "loading" ? "border-[#f2d9a8] bg-[#fff8e8] text-[#8a5b12]"
          : value === "on-route" ? "border-[#b8dcf2] bg-[#eef8ff] text-[#17658c]"
            : "border-[#d6e2e8] bg-[#f2f6f8] text-[#486371]"
      : "border-[#d6e2e8] bg-[#f2f6f8] text-[#486371]";
  return <span className={`inline-flex max-w-full items-center rounded-full border px-2.5 py-1 text-xs font-medium ${tone}`}>{titleCase(value)}</span>;
}

function VehicleActions({ vehicle, onDetails, onEdit }) {
  return <div className="flex items-center justify-start gap-1">
    <button type="button" title="View details" aria-label={`View details for ${vehicle.plate_number}`} onClick={onDetails} className="inline-flex h-10 w-10 items-center justify-center rounded-md text-[#0879ac] hover:bg-[#e8f6fc] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#168dff]"><Eye size={18} /></button>
    <button type="button" title="Edit vehicle" aria-label={`Edit vehicle ${vehicle.plate_number}`} onClick={onEdit} className="inline-flex h-10 w-10 items-center justify-center rounded-md text-[#0879ac] hover:bg-[#e8f6fc] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#168dff]"><Pencil size={17} /></button>
  </div>;
}

function BorrowerSummary({ borrowers = [] }) {
  const count = borrowers.length;
  return <span className="font-medium">{count} {count === 1 ? "driver" : "drivers"}</span>;
}

export default function Vehicles() {
  setTitle("Vehicles");
  const [vehicles, setVehicles] = useState([]);
  const [search, setSearch] = useState("");
  const [selectedVehicle, setSelectedVehicle] = useState(null);
  const [detailsVehicle, setDetailsVehicle] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [toast, setToast] = useState(null);

  const loadVehicles = async () => {
    setIsLoading(true);
    setError("");
    try {
      setVehicles(await getVehicles());
    } catch (requestError) {
      setError(requestError?.response?.data?.detail || requestError.message || "Failed to load vehicles.");
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => { loadVehicles(); }, []);

  const filteredVehicles = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return vehicles;
    return vehicles.filter((vehicle) => [
      vehicle.plate_number, vehicle.body_number, vehicle.vehicle_type,
      personName(vehicle.owner), ...(vehicle.borrowers || []).map(personName),
    ].filter(Boolean).join(" ").toLowerCase().includes(query));
  }, [vehicles, search]);

  const openEdit = (vehicle) => {
    setDetailsVehicle(null);
    setSelectedVehicle(vehicle);
  };
  const openDetails = (vehicle) => {
    setSelectedVehicle(null);
    setDetailsVehicle(vehicle);
  };

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <Toast toast={toast} onDismiss={() => setToast(null)} />
      <div className="mb-3 flex shrink-0 flex-wrap items-center justify-between gap-3 px-[5px]"><h1 className="m-0 text-[22px] font-bold text-[#244659]">Vehicles</h1></div>
      <div className="mb-3 flex shrink-0 flex-wrap items-center justify-between gap-2 px-[5px]">
        <AdminSearchField value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search plate or body #" className="!h-11 !w-full sm:!w-[320px] [&>input]:text-sm" />
        <span className="text-sm font-medium text-[#647c87]">{filteredVehicles.length} vehicles</span>
      </div>
      {error && <div role="alert" className="mb-3 shrink-0 rounded-md bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</div>}
      <div className="rounded-[5px] border border-[#a8d5e8] bg-white px-[10px] py-[7px]">
        {isLoading ? <p className="p-5 text-sm text-[#718792]">Loading vehicles…</p> : filteredVehicles.length === 0 ? (
          <div className="flex min-h-0 flex-1 flex-col items-center justify-center gap-2 py-10 text-center text-[#718792]"><CarFront size={48} strokeWidth={1.3} /><p className="m-0 text-xl font-semibold">No vehicles found</p><p className="m-0 text-sm">Try another search.</p></div>
        ) : <>
          <div className="overflow-x-auto"><table className="w-full min-w-[900px] table-fixed border-collapse text-left text-[13px] text-[#29485a]">
            <colgroup><col className="w-[17%]" /><col className="w-[18%]" /><col className="w-[22%]" /><col className="w-[11%]" /><col className="w-[10%]" /><col className="w-[14%]" /><col className="w-[8%]" /></colgroup>
            <thead className="bg-white"><tr>{["Plate", "Primary owner", "Borrowers", "Condition", "Activity", "Registration expiry", "Actions"].map((label) => <th key={label} className="border-b border-[#9daeb7] px-3 py-3 text-[13px] font-semibold leading-tight">{label}</th>)}</tr></thead>
            <tbody>{filteredVehicles.map((vehicle) => {
              const registration = registrationStatus(vehicle.registry_expiration, vehicle.is_registered);
              return <tr key={vehicle.vehicle_id} className="border-b border-[#d6e2e8] last:border-b-0 hover:bg-[#f5fbff]">
              <td className="px-3 py-3.5"><span className="block font-semibold">{vehicle.plate_number?.toUpperCase()}</span><span className="mt-1 block text-xs text-[#647c87]">{vehicle.vehicle_type} · Body {vehicle.body_number}</span></td>
              <td className="px-3 py-3.5"><span className="block truncate font-medium" title={personName(vehicle.owner)}>{personName(vehicle.owner)}</span><span className="mt-1 block text-xs text-[#718792]">Owner · {titleCase(vehicle.owner?.account_status)}</span></td>
              <td className="px-3 py-3.5"><BorrowerSummary borrowers={vehicle.borrowers} /></td>
              <td className="px-3 py-3.5"><StatusBadge value={vehicle.condition} kind="condition" /></td>
              <td className="px-3 py-3.5"><StatusBadge value={vehicle.activity_status} kind="activity" /></td>
              <td className="px-3 py-3.5"><span title={registration.label} className={`inline-flex max-w-full rounded-full border px-2.5 py-1 text-xs font-medium ${registration.tone}`}>{dateLabel(vehicle.registry_expiration)}</span>{registration.label !== "Valid" && registration.label !== "Not recorded" && <span className="mt-1 block text-xs font-medium text-[#647c87]">{registration.label}</span>}</td>
              <td className="px-1 py-2"><VehicleActions vehicle={vehicle} onDetails={() => openDetails(vehicle)} onEdit={() => openEdit(vehicle)} /></td>
            </tr>;
            })}</tbody>
          </table></div>
        </>}
      </div>
      {detailsVehicle && <VehicleDetailsModal vehicle={detailsVehicle} onClose={() => setDetailsVehicle(null)} onEdit={() => openEdit(detailsVehicle)} />}
      {selectedVehicle && <EditVehicleModal
        vehicle={selectedVehicle}
        onClose={() => setSelectedVehicle(null)}
        onSuccess={async (updated) => { setSelectedVehicle(null); await loadVehicles(); setToast({ type: "success", message: updated?.owner?.user_id !== selectedVehicle.owner?.user_id ? "Vehicle ownership transferred." : "Vehicle details updated." }); }}
        onAssignmentSuccess={(updated) => {
          setSelectedVehicle(updated);
          setVehicles((current) => current.map((item) => item.vehicle_id === updated.vehicle_id ? updated : item));
          setToast({ type: "success", message: "Vehicle driver assignments updated." });
        }}
      />}
    </div>
  );
}
