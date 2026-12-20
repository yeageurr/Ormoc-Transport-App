import { useCallback, useEffect, useRef, useState } from "react";
import { Eye, FileCheck2 } from "lucide-react";
import { listVehicleRegistrations } from "../../api/vehicleRegistrationsAPI";
import VehicleRegistrationReviewModal from "../../components/modals/VehicleRegistrationReviewModal";
import PageHeader from "../../components/ui/PageHeader";
import Toast from "../../components/ui/Toast";
import { adminFilterClassName } from "../../components/ui/AdminToolbarControls";

const PAGE_LIMIT = 200;
const statusOptions = [
  { value: "pending", label: "Pending" },
  { value: "verified", label: "Verified" },
  { value: "rejected", label: "Rejected" },
  { value: "all", label: "All statuses" },
];

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString("en-PH", {
    timeZone: "Asia/Manila",
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

function statusBadge(status) {
  const tone = {
    pending: "border-[#f2d9a8] bg-[#fff8e8] text-[#8a5b12]",
    verified: "border-[#c8e5d4] bg-[#eef9f2] text-[#39734e]",
    rejected: "border-[#f4c7c7] bg-[#fff0f0] text-[#a33a3a]",
  }[status] || "border-[#d6e2e8] bg-[#f2f6f8] text-[#647c87]";
  return <span className={`inline-flex w-fit items-center rounded-full border px-2 py-0.5 text-[11px] font-medium capitalize ${tone}`}>{status || "Unknown"}</span>;
}

export default function VehicleRegistrations() {
  const [status, setStatus] = useState("pending");
  const [response, setResponse] = useState({ items: [], total: 0, page: 1, limit: PAGE_LIMIT });
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedVehicleId, setSelectedVehicleId] = useState(null);
  const [toast, setToast] = useState(null);
  const requestId = useRef(0);

  const loadRegistrations = useCallback(async () => {
    const currentRequest = requestId.current + 1;
    requestId.current = currentRequest;
    setIsLoading(true);
    setError("");
    try {
      const data = await listVehicleRegistrations({
        status: status === "all" ? undefined : status,
        page: 1,
        limit: PAGE_LIMIT,
      });
      if (currentRequest === requestId.current) setResponse(data);
    } catch (requestError) {
      if (currentRequest === requestId.current) {
        setResponse({ items: [], total: 0, page: 1, limit: PAGE_LIMIT });
        setError(requestError?.message || "Could not load vehicle registrations.");
      }
    } finally {
      if (currentRequest === requestId.current) setIsLoading(false);
    }
  }, [status]);

  useEffect(() => {
    const timer = window.setTimeout(loadRegistrations, 0);
    return () => {
      window.clearTimeout(timer);
      requestId.current += 1;
    };
  }, [loadRegistrations]);

  const loadedCount = response.items?.length || 0;
  const showSuccess = (message) => {
    setSelectedVehicleId(null);
    loadRegistrations();
    setToast({ type: "success", message });
  };
  const refreshAfterConflict = useCallback(() => loadRegistrations(), [loadRegistrations]);

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <Toast toast={toast} onDismiss={() => setToast(null)} />
      <PageHeader title="Vehicle Registrations" subtitle="Review vehicle registration documents" />

      <div className="mb-3 flex shrink-0 flex-wrap items-center gap-2">
        <select aria-label="Filter by vehicle verification status" value={status} onChange={(event) => setStatus(event.target.value)} className={adminFilterClassName}>
          {statusOptions.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
        </select>
      </div>

      {error && <div className="mb-3 flex shrink-0 items-center justify-between gap-3 rounded-md bg-rose-50 px-3 py-2 text-sm text-rose-700"><span>{error}</span><button type="button" onClick={loadRegistrations} className="shrink-0 rounded border border-rose-200 px-3 py-1 text-xs font-semibold hover:bg-rose-100">Retry</button></div>}

      <section className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-[5px] border border-[#a8d5e8] bg-white px-[10px] py-[7px]" aria-label="Vehicle registrations">
        <div className="flex shrink-0 flex-wrap items-center justify-between gap-1 border-b border-[#e3edf1] px-[9px] py-2 text-[11px] text-[#647c87]">
          <span>{error ? "—" : `${response.total} vehicle registrations`}</span>
          {!error && response.total > loadedCount && <span className="text-right">Showing the first 200 of {response.total} registrations; use the status filter to narrow the list.</span>}
        </div>
        {isLoading ? <p role="status" className="p-5 text-sm text-[#718792]">Loading vehicle registrations…</p> : error ? null : loadedCount ? (
          <div className="min-h-0 flex-1 overflow-auto">
            <table className="w-full min-w-[920px] border-collapse text-left text-xs text-[#29485a]">
              <thead className="sticky top-0 z-10 bg-white"><tr>
                {["Plate", "Body number", "Type", "Owner", "Contact number", "Submitted", "Registry expiry", "Status", ""].map((label, index) => <th key={`${label}-${index}`} className="border-b border-[#9daeb7] px-3 py-2.5 font-semibold">{label}</th>)}
              </tr></thead>
              <tbody>{response.items.map((vehicle) => <tr key={vehicle.vehicle_id} className="border-b border-[#e3edf1] last:border-0 hover:bg-[#f5fbff]">
                <td className="px-3 py-3 font-medium">{vehicle.plate_number || "—"}</td>
                <td className="px-3 py-3">{vehicle.body_number || "—"}</td>
                <td className="px-3 py-3">{vehicle.vehicle_type || "—"}</td>
                <td className="px-3 py-3">{`${vehicle.owner?.first_name || ""} ${vehicle.owner?.last_name || ""}`.trim() || "—"}</td>
                <td className="px-3 py-3">{vehicle.owner?.contact_number || "—"}</td>
                <td className="px-3 py-3">{formatDate(vehicle.created_on)}</td>
                <td className="px-3 py-3">{formatDate(vehicle.registry_expiration)}</td>
                <td className="px-3 py-3">{statusBadge(vehicle.verification_status)}</td>
                <td className="px-3 py-3 text-right"><button type="button" onClick={() => setSelectedVehicleId(vehicle.vehicle_id)} aria-label={`Review vehicle registration for ${vehicle.plate_number || vehicle.vehicle_id}`} className="inline-flex h-8 items-center gap-1.5 rounded-md border border-[#c5d9e2] bg-white px-2.5 text-xs font-medium text-[#17658c] hover:bg-[#eef8ff]"><Eye size={14} />View</button></td>
              </tr>)}</tbody>
            </table>
          </div>
        ) : (
          <div className="flex min-h-0 flex-1 flex-col items-center justify-center gap-2 py-10 text-center text-[#718792]"><FileCheck2 size={42} strokeWidth={1.3} /><p className="m-0 text-lg font-semibold">No vehicle registrations found</p><p className="m-0 text-xs">Try another verification status.</p></div>
        )}
      </section>

      {selectedVehicleId !== null && <VehicleRegistrationReviewModal
        vehicleId={selectedVehicleId}
        onClose={() => setSelectedVehicleId(null)}
        onRefreshList={refreshAfterConflict}
        onSuccess={showSuccess}
        onNotFound={() => { setSelectedVehicleId(null); loadRegistrations(); setToast({ type: "error", message: "This vehicle registration was not found." }); }}
      />}
    </div>
  );
}
