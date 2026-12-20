import { useEffect, useMemo, useState } from "react";
import { ChevronDown, ChevronUp, X } from "lucide-react";
import { getDrivers } from "../../api/usersAPI";

const displayName = (person) => person ? `${person.first_name} ${person.last_name}` : "Not assigned";
const humanize = (value) => String(value || "Not recorded").replaceAll("_", " ").replaceAll("-", " ");
const titleCase = (value) => humanize(value).replace(/\b\w/g, (letter) => letter.toUpperCase());
const dateLabel = (value) => value ? new Intl.DateTimeFormat("en-PH", {
  timeZone: "Asia/Manila", year: "numeric", month: "short", day: "numeric",
}).format(new Date(value)) : "Not recorded";

const badgeBase = "inline-flex w-fit items-center whitespace-nowrap rounded-full border px-2 py-0.5 text-[11px] font-medium";
const neutralTone = "border-[#d6e2e8] bg-[#f2f6f8] text-[#486371]";

function conditionTone(value) {
  if (value === "new") return "border-[#b8dcf2] bg-[#eef8ff] text-[#17658c]";
  if (value === "operational") return "border-[#c8e5d4] bg-[#eef9f2] text-[#39734e]";
  if (value === "under_maintenance") return "border-[#f2d9a8] bg-[#fff8e8] text-[#8a5b12]";
  return neutralTone;
}

function activityTone(value) {
  if (value === "active") return "border-[#c8e5d4] bg-[#eef9f2] text-[#39734e]";
  if (value === "loading") return "border-[#f2d9a8] bg-[#fff8e8] text-[#8a5b12]";
  if (value === "on-route") return "border-[#b8dcf2] bg-[#eef8ff] text-[#17658c]";
  return neutralTone;
}

function verificationTone(value) {
  if (value === "verified") return "border-[#c8e5d4] bg-[#eef9f2] text-[#39734e]";
  if (value === "pending") return "border-[#f2d9a8] bg-[#fff8e8] text-[#8a5b12]";
  if (value === "rejected") return "border-[#f4c7c7] bg-[#fff0f0] text-[#a33a3a]";
  return neutralTone;
}

function expiryState(value, isRegistered) {
  if (!value) return { text: "Not recorded", tone: neutralTone };
  const dateOnly = (date) => new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Manila", year: "numeric", month: "2-digit", day: "2-digit",
  }).format(new Date(date));
  const daysLeft = (Date.parse(`${dateOnly(value)}T00:00:00Z`) - Date.parse(`${dateOnly(new Date())}T00:00:00Z`)) / 86400000;
  if (daysLeft < 0) return { text: `Expired · ${dateLabel(value)}`, tone: "border-[#f4c7c7] bg-[#fff0f0] text-[#a33a3a]" };
  if (daysLeft <= 30) return { text: `Expires soon · ${dateLabel(value)}`, tone: "border-[#f2d9a8] bg-[#fff8e8] text-[#8a5b12]" };
  return {
    text: dateLabel(value),
    tone: isRegistered ? "border-[#c8e5d4] bg-[#eef9f2] text-[#39734e]" : neutralTone,
  };
}

function InfoPair({ label, children }) {
  return <div className="flex min-w-0 items-baseline justify-between gap-2 border-b border-[#e4edf1] py-1 last:border-0">
    <dt className="shrink-0 text-[11px] text-[#718792]">{label}</dt>
    <dd className="m-0 min-w-0 truncate text-right text-xs font-medium text-[#29485a]" title={typeof children === "string" ? children : undefined}>{children}</dd>
  </div>;
}

function StatusPair({ label, value, tone = neutralTone }) {
  return <div className="flex min-w-0 items-center justify-between gap-2">
    <span className="text-[11px] text-[#718792]">{label}</span>
    <span className={`${badgeBase} ${tone}`}>{value}</span>
  </div>;
}

function PersonStatus({ value }) {
  const tone = value === "active"
    ? "border-[#c8e5d4] bg-[#eef9f2] text-[#39734e]"
    : value === "suspended"
      ? "border-[#f2d9a8] bg-[#fff8e8] text-[#8a5b12]"
      : value === "disabled"
        ? "border-[#d6e2e8] bg-[#f2f6f8] text-[#647c87]"
        : neutralTone;
  return <span className={`${badgeBase} ${tone}`}>{titleCase(value)}</span>;
}

export default function VehicleDetailsModal({ vehicle, onClose }) {
  const [drivers, setDrivers] = useState([]);
  const [showAllBorrowers, setShowAllBorrowers] = useState(false);

  useEffect(() => {
    let cancelled = false;
    getDrivers().then((rows) => { if (!cancelled) setDrivers(rows); }).catch(() => {});
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    const onKeyDown = (event) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  const driverByUserId = useMemo(() => new Map(drivers.map((driver) => [driver.user_id, driver])), [drivers]);
  const owner = { ...vehicle.owner, ...driverByUserId.get(vehicle.owner?.user_id) };
  const borrowers = (vehicle.borrowers || []).map((borrower) => ({ ...borrower, ...driverByUserId.get(borrower.user_id) }));
  const visibleBorrowers = showAllBorrowers ? borrowers : borrowers.slice(0, 6);
  const expiry = expiryState(vehicle.registry_expiration, vehicle.is_registered);

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-[#173b4e]/45 p-3 sm:p-5" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <section role="dialog" aria-modal="true" aria-labelledby="vehicle-details-title" className="w-full max-w-[700px] rounded-xl border border-[#d4e4eb] bg-[#f5fbff] shadow-[0_18px_55px_rgba(10,44,63,0.24)] max-h-[80vh] overflow-hidden">
        <header className="flex items-center justify-between gap-3 border-b border-[#d4e4eb] px-4 py-2.5 sm:px-5">
          <div className="flex min-w-0 items-baseline gap-2">
            <h2 id="vehicle-details-title" className="m-0 shrink-0 text-lg font-semibold text-[#173b4e]">Vehicle Details</h2>
            <span className="truncate text-sm font-semibold text-[#29485a]">{vehicle.plate_number?.toUpperCase()}</span>
          </div>
          <button type="button" onClick={onClose} aria-label="Close vehicle details" className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-md border-0 bg-transparent text-[#52636b] hover:bg-[#e5f2f7] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#168dff]"><X size={19} /></button>
        </header>

        <div className="px-4 py-3 sm:px-5">
          <div className="grid grid-cols-1 gap-x-8 gap-y-3 sm:grid-cols-2">
            <section aria-labelledby="vehicle-info-heading">
              <h3 id="vehicle-info-heading" className="mb-1 mt-0 text-[15px] font-semibold text-[#244659]">Vehicle information</h3>
              <dl className="m-0">
                <InfoPair label="Plate">{vehicle.plate_number?.toUpperCase() || "Not recorded"}</InfoPair>
                <InfoPair label="Body number">{vehicle.body_number || "Not recorded"}</InfoPair>
                <InfoPair label="Type">{vehicle.vehicle_type || "Not recorded"}</InfoPair>
                <InfoPair label="Body color"><span className="inline-flex items-center gap-1.5"><span className="h-[14px] w-[14px] shrink-0 rounded-sm border border-[#c4d3da]" style={{ backgroundColor: vehicle.body_color || "transparent" }} />{vehicle.body_color || "Not recorded"}</span></InfoPair>
              </dl>
            </section>

            <section className="sm:border-l sm:border-[#d4e4eb] sm:pl-8" aria-labelledby="vehicle-status-heading">
              <h3 id="vehicle-status-heading" className="mb-1 mt-0 text-[15px] font-semibold text-[#244659]">Status</h3>
              <div className="space-y-1.5">
                <StatusPair label="Condition" value={titleCase(vehicle.condition)} tone={conditionTone(vehicle.condition)} />
                <StatusPair label="Activity" value={titleCase(vehicle.activity_status)} tone={activityTone(vehicle.activity_status)} />
                <StatusPair label="Verification" value={titleCase(vehicle.verification_status)} tone={verificationTone(vehicle.verification_status)} />
                <StatusPair label="Registration" value={vehicle.is_registered ? "Registered" : "Not registered"} tone={vehicle.is_registered ? "border-[#c8e5d4] bg-[#eef9f2] text-[#39734e]" : neutralTone} />
                <StatusPair label="Expiry" value={expiry.text} tone={expiry.tone} />
                {vehicle.verification_status === "rejected" && vehicle.rejection_reason && <InfoPair label="Rejection reason">{vehicle.rejection_reason}</InfoPair>}
              </div>
            </section>

            <section className="sm:col-span-2" aria-labelledby="vehicle-ownership-heading">
              <h3 id="vehicle-ownership-heading" className="mb-1.5 mt-0 text-[15px] font-semibold text-[#244659]">Ownership and assigned drivers</h3>
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 rounded-md border border-[#cfe0ee] bg-white px-3 py-2.5">
                <span className="text-sm font-semibold text-[#244659]">{displayName(owner)}</span>
                <span className={`${badgeBase} border-[#b8dcf2] bg-[#eef8ff] text-[#17658c]`}>Owner</span>
                <span className="min-w-0 flex-1 text-xs text-[#647c87]">License {owner.license_num || "—"} · {owner.contact_number || "—"}</span>
                <PersonStatus value={owner.account_status} />
              </div>

              <div className="mt-1.5 grid grid-cols-1 gap-2 sm:grid-cols-3">
                {visibleBorrowers.length ? visibleBorrowers.map((borrower) => <span key={borrower.user_id} className="flex w-full min-w-0 flex-wrap items-center gap-1.5 rounded-md border border-[#dce8ed] bg-white px-2.5 py-1.5">
                  <span className="min-w-0 flex-1 truncate text-xs font-medium text-[#29485a]" title={displayName(borrower)}>{displayName(borrower)}</span>
                  <span className={`${badgeBase} border-[#d6e2e8] bg-[#f2f6f8] text-[#486371]`}>Borrower</span>
                  <PersonStatus value={borrower.account_status} />
                </span>) : <span className="col-span-full text-xs text-[#718792]">No borrowers assigned.</span>}
                {borrowers.length > 6 && <button type="button" onClick={() => setShowAllBorrowers((shown) => !shown)} className="col-span-full inline-flex w-fit items-center justify-self-start gap-1 rounded px-1.5 py-1 text-left text-xs font-medium text-[#0879ac] hover:bg-[#e8f6fc] sm:col-span-3">
                  {showAllBorrowers ? <><ChevronUp size={14} /> Show fewer</> : <><ChevronDown size={14} /> +{borrowers.length - 6} more</>}
                </button>}
              </div>
            </section>
          </div>
        </div>

        <footer className="flex justify-end gap-2 border-t border-[#d4e4eb] bg-white px-4 py-2.5 sm:px-5">
          <button type="button" onClick={onClose} className="inline-flex min-h-9 items-center justify-center rounded-md border border-[#aebfc7] bg-white px-4 text-[13px] font-medium text-[#29485a] hover:bg-[#f4f8fa]">Close</button>
        </footer>
      </section>
    </div>
  );
}
