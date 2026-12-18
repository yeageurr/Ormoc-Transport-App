import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Eye, Search, Users as UsersIcon, X } from "lucide-react";
import { listDriverApplications } from "../../api/driverApplicationsAPI";
import DriverApplicationReviewModal from "../../components/modals/DriverApplicationReviewModal";
import PageHeader from "../../components/ui/PageHeader";
import Toast from "../../components/ui/Toast";
import { adminFilterClassName } from "../../components/ui/AdminToolbarControls";

const PAGE_LIMIT = 200;
const statusOptions = [
  { value: "all", label: "All statuses" },
  { value: "pending", label: "Pending" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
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

function applicationBadge(status) {
  const tone = {
    pending: "border-[#f2d9a8] bg-[#fff8e8] text-[#8a5b12]",
    approved: "border-[#c8e5d4] bg-[#eef9f2] text-[#39734e]",
    rejected: "border-[#f4c7c7] bg-[#fff0f0] text-[#a33a3a]",
  }[status] || "border-[#d6e2e8] bg-[#f2f6f8] text-[#647c87]";
  return <span className={`inline-flex w-fit items-center rounded-full border px-2 py-0.5 text-[11px] font-medium capitalize ${tone}`}>{status || "Unknown"}</span>;
}

export default function DriverApplications() {
  const [status, setStatus] = useState("pending");
  const [search, setSearch] = useState("");
  const [response, setResponse] = useState({ items: [], total: 0, page: 1, limit: PAGE_LIMIT });
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedUserId, setSelectedUserId] = useState(null);
  const [toast, setToast] = useState(null);
  const requestId = useRef(0);

  const loadApplications = useCallback(async () => {
    const currentRequest = requestId.current + 1;
    requestId.current = currentRequest;
    setIsLoading(true);
    setError("");
    try {
      const data = await listDriverApplications({
        status: status === "all" ? undefined : status,
        page: 1,
        limit: PAGE_LIMIT,
      });
      if (currentRequest === requestId.current) setResponse(data);
    } catch (requestError) {
      if (currentRequest === requestId.current) {
        setResponse({ items: [], total: 0, page: 1, limit: PAGE_LIMIT });
        setError(requestError?.message || "Could not load driver applications.");
      }
    } finally {
      if (currentRequest === requestId.current) setIsLoading(false);
    }
  }, [status]);

  const filteredApplications = useMemo(() => {
    const query = search.trim().toLowerCase();
    return (response.items || []).filter((application) => {
      const fullName = `${application.first_name ?? ""} ${application.last_name ?? ""}`;
      const searchableText = `${fullName} ${application.driver_id ?? ""} ${application.contact_number ?? ""}`.toLowerCase();
      return searchableText.includes(query);
    });
  }, [response.items, search]);

  useEffect(() => {
    const timer = window.setTimeout(loadApplications, 0);
    return () => {
      window.clearTimeout(timer);
      requestId.current += 1;
    };
  }, [loadApplications]);

  const handleStatusChange = (event) => {
    setStatus(event.target.value);
  };

  const refreshAfterAction = useCallback(() => loadApplications(), [loadApplications]);
  const loadedCount = response.items?.length || 0;

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <Toast toast={toast} onDismiss={() => setToast(null)} />
      <PageHeader title="Driver Applications" subtitle="Review driver applications" />

      <div className="mb-3 flex shrink-0 flex-wrap items-center gap-2">
        <select aria-label="Filter by application status" value={status} onChange={handleStatusChange} className={adminFilterClassName}>
          {statusOptions.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
        </select>
        <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2">
          <label className="sr-only" htmlFor="driver-search">Search drivers, Driver ID, phone...</label>
          <div className="relative min-w-[180px] flex-1 sm:max-w-[360px]">
            <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-[#52636b]" />
            <input id="driver-search" aria-label="Search drivers, Driver ID, phone..." value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search drivers, Driver ID, phone..." className="h-[35px] w-full rounded-lg border border-[#becbd1] bg-white pl-9 pr-3 text-[12px] text-[#243d48] outline-none placeholder:text-[#52636b] focus:border-[#168dff] max-[520px]:h-11" />
          </div>
          {search && <button type="button" onClick={() => setSearch("")} aria-label="Clear search" className="inline-flex h-[35px] items-center gap-1 rounded-md border border-[#becbd1] bg-white px-3 text-xs text-[#34515f] hover:bg-[#f4f8fa] max-[520px]:h-11"><X size={14} />Clear</button>}
        </div>
      </div>

      {error && <div className="mb-3 flex shrink-0 items-center justify-between gap-3 rounded-md bg-rose-50 px-3 py-2 text-sm text-rose-700"><span>{error}</span><button type="button" onClick={loadApplications} className="shrink-0 rounded border border-rose-200 px-3 py-1 text-xs font-semibold hover:bg-rose-100">Retry</button></div>}

      <section className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-[5px] border border-[#a8d5e8] bg-white px-[10px] py-[7px]" aria-label="Driver applications">
        <div className="flex shrink-0 flex-wrap items-center justify-between gap-1 border-b border-[#e3edf1] px-[9px] py-2 text-[11px] text-[#647c87]">
          <span>{error ? "—" : `${filteredApplications.length} applications`}</span>
          {!error && response.total > loadedCount && <span className="text-right">Showing the first 200 of {response.total} applications; use the status filter to narrow the list.</span>}
        </div>
        {isLoading ? <p className="p-5 text-sm text-[#718792]">Loading applications…</p> : error ? null : filteredApplications.length ? (
          <div className="min-h-0 flex-1 overflow-auto">
            <table className="w-full min-w-[680px] border-collapse text-left text-xs text-[#29485a]">
              <thead className="sticky top-0 z-10 bg-white"><tr>
                {["Driver ID", "Name", "Contact number", "Submitted", "Application status", ""].map((label, index) => <th key={`${label}-${index}`} className="border-b border-[#9daeb7] px-3 py-2.5 font-semibold">{label}</th>)}
              </tr></thead>
              <tbody>{filteredApplications.map((application) => <tr key={application.user_id} className="border-b border-[#e3edf1] last:border-0 hover:bg-[#f5fbff]">
                <td className="px-3 py-3 font-medium">{application.driver_id || "—"}</td>
                <td className="px-3 py-3">{application.first_name} {application.last_name}</td>
                <td className="px-3 py-3">{application.contact_number || "—"}</td>
                <td className="px-3 py-3">{formatDate(application.submitted_at)}</td>
                <td className="px-3 py-3">{applicationBadge(application.application_status)}</td>
                <td className="px-3 py-3 text-right"><button type="button" onClick={() => setSelectedUserId(application.user_id)} aria-label={`View application for ${application.driver_id || application.user_id}`} className="inline-flex h-8 items-center gap-1.5 rounded-md border border-[#c5d9e2] bg-white px-2.5 text-xs font-medium text-[#17658c] hover:bg-[#eef8ff]"><Eye size={14} />View</button></td>
              </tr>)}</tbody>
            </table>
          </div>
        ) : (
          <div className="flex min-h-0 flex-1 flex-col items-center justify-center gap-2 py-10 text-center text-[#718792]"><UsersIcon size={42} strokeWidth={1.3} /><p className="m-0 text-lg font-semibold">No applications found</p><p className="m-0 text-xs">Try another status or Driver ID.</p></div>
        )}
      </section>

      {selectedUserId !== null && <DriverApplicationReviewModal
        userId={selectedUserId}
        onClose={() => setSelectedUserId(null)}
        onRefreshList={refreshAfterAction}
        onSuccess={(message) => { setSelectedUserId(null); loadApplications(); setToast({ type: "success", message }); }}
        onNotFound={() => { setSelectedUserId(null); loadApplications(); setToast({ type: "error", message: "This application was not found." }); }}
      />}
    </div>
  );
}
