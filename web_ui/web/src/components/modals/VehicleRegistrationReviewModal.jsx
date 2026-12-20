import { useCallback, useEffect, useRef, useState } from "react";
import { Check, ImageOff, RotateCw, X } from "lucide-react";
import {
  approveVehicleRegistration,
  getVehicleRegistration,
  getVehicleRegistrationDocument,
  rejectVehicleRegistration,
} from "../../api/vehicleRegistrationsAPI";

function formatDateTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("en-PH", {
    timeZone: "Asia/Manila",
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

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

function statusTone(status) {
  if (status === "pending") return "border-[#f2d9a8] bg-[#fff8e8] text-[#8a5b12]";
  if (status === "verified") return "border-[#c8e5d4] bg-[#eef9f2] text-[#39734e]";
  if (status === "rejected") return "border-[#f4c7c7] bg-[#fff0f0] text-[#a33a3a]";
  return "border-[#d6e2e8] bg-[#f2f6f8] text-[#647c87]";
}

function InfoPair({ label, value, children }) {
  return <div className="grid min-w-0 grid-cols-[minmax(115px,0.8fr)_minmax(0,1.2fr)] gap-3 border-b border-[#e4edf1] py-2 last:border-0">
    <dt className="text-xs text-[#718792]">{label}</dt>
    <dd className="m-0 min-w-0 break-words text-sm font-medium text-[#29485a]">{children ?? value ?? "—"}</dd>
  </div>;
}

export default function VehicleRegistrationReviewModal({ vehicleId, onClose, onRefreshList, onSuccess, onNotFound }) {
  const [vehicle, setVehicle] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [documentUrl, setDocumentUrl] = useState("");
  const [documentState, setDocumentState] = useState("loading");
  const [action, setAction] = useState(null);
  const [reason, setReason] = useState("");
  const [reasonError, setReasonError] = useState("");
  const [actionError, setActionError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const detailRequestId = useRef(0);
  const documentRequestId = useRef(0);
  const submittingRef = useRef(false);
  const imageRetryUsed = useRef(false);

  const loadDocument = useCallback(async () => {
    const requestId = documentRequestId.current + 1;
    documentRequestId.current = requestId;
    setDocumentUrl("");
    setDocumentState("loading");
    try {
      const data = await getVehicleRegistrationDocument(vehicleId);
      if (documentRequestId.current === requestId) {
        setDocumentUrl(data.url);
        setDocumentState(data.url ? "ready" : "error");
      }
    } catch {
      if (documentRequestId.current === requestId) setDocumentState("error");
    }
  }, [vehicleId]);

  const loadDetail = useCallback(async () => {
    const requestId = detailRequestId.current + 1;
    detailRequestId.current = requestId;
    setIsLoading(true);
    setLoadError("");
    try {
      const data = await getVehicleRegistration(vehicleId);
      if (detailRequestId.current !== requestId) return;
      setVehicle(data);
      if (data.has_document) {
        imageRetryUsed.current = false;
        await loadDocument();
      } else {
        documentRequestId.current += 1;
        setDocumentUrl("");
        setDocumentState("none");
      }
    } catch (error) {
      if (detailRequestId.current === requestId) setLoadError(error?.message || "Could not load this vehicle registration.");
    } finally {
      if (detailRequestId.current === requestId) setIsLoading(false);
    }
  }, [loadDocument, vehicleId]);

  useEffect(() => {
    const timer = window.setTimeout(loadDetail, 0);
    return () => {
      window.clearTimeout(timer);
      detailRequestId.current += 1;
      documentRequestId.current += 1;
    };
  }, [loadDetail]);

  useEffect(() => {
    const handleKeyDown = (event) => { if (event.key === "Escape" && !isSubmitting) onClose(); };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isSubmitting, onClose]);

  const handleImageError = () => {
    if (!imageRetryUsed.current) {
      imageRetryUsed.current = true;
      loadDocument();
    } else {
      setDocumentState("error");
    }
  };

  const handleAction = async (type) => {
    if (submittingRef.current || vehicle?.verification_status !== "pending") return;
    submittingRef.current = true;
    setActionError("");
    setReasonError("");
    setIsSubmitting(true);
    try {
      if (type === "approve") {
        await approveVehicleRegistration(vehicleId);
        setAction(null);
        onSuccess("Vehicle registration approved.");
      } else {
        await rejectVehicleRegistration(vehicleId, reason.trim());
        setAction(null);
        onSuccess("Vehicle registration rejected.");
      }
    } catch (error) {
      if (error?.status === 409) {
        await Promise.all([onRefreshList(), loadDetail()]);
        setAction(null);
        setActionError(error?.message || "Only pending vehicle registrations can be reviewed.");
      } else if (error?.status === 404) {
        setAction(null);
        onNotFound();
      } else if (error?.status === 422) {
        const reasonDetail = Array.isArray(error?.details)
          ? error.details.find((detail) => detail.field === "reason" || detail.field === "body.reason")
          : null;
        if (reasonDetail) setReasonError(reasonDetail.message || "Enter a valid rejection reason.");
        else setActionError(error?.message || "Could not update this vehicle registration.");
      } else {
        setActionError("Could not update this vehicle registration.");
      }
    } finally {
      submittingRef.current = false;
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-[#173b4e]/45 p-3 sm:p-5" onMouseDown={(event) => event.target === event.currentTarget && !isSubmitting && onClose()}>
      <section role="dialog" aria-modal="true" aria-labelledby="vehicle-registration-title" className="max-h-[90vh] w-full max-w-[780px] overflow-y-auto rounded-xl border border-[#d4e4eb] bg-[#f5fbff] shadow-[0_18px_55px_rgba(10,44,63,0.24)]">
        <header className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-[#d4e4eb] bg-[#f5fbff] px-4 py-3 sm:px-5">
          <div className="min-w-0"><h2 id="vehicle-registration-title" className="m-0 text-lg font-semibold text-[#173b4e]">Vehicle registration review</h2>{vehicle?.plate_number && <p className="m-0 mt-0.5 text-sm font-medium text-[#526f7e]">{vehicle.plate_number}</p>}</div>
          <button type="button" onClick={onClose} disabled={isSubmitting} aria-label="Close vehicle registration" className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-md text-[#52636b] hover:bg-[#e5f2f7] disabled:opacity-50"><X size={19} /></button>
        </header>

        <div className="px-4 py-4 sm:px-5">
          {isLoading ? <p role="status" className="py-8 text-center text-sm text-[#718792]">Loading vehicle registration…</p> : loadError ? <div className="py-8 text-center"><p role="alert" className="mb-3 text-sm text-rose-700">{loadError}</p><button type="button" onClick={loadDetail} className="rounded-md border border-[#aebfc7] bg-white px-4 py-2 text-sm text-[#29485a] hover:bg-[#f4f8fa]">Retry</button></div> : vehicle ? <>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2"><p className="m-0 text-sm font-semibold text-[#244659]">Vehicle and owner details</p><span className={`inline-flex rounded-full border px-2.5 py-1 text-xs font-medium capitalize ${statusTone(vehicle.verification_status)}`}>{vehicle.verification_status || "Unknown"}</span></div>
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
              <dl className="m-0 rounded-md border border-[#dce8ed] bg-white px-3 sm:px-4">
                <InfoPair label="Vehicle ID" value={vehicle.vehicle_id} />
                <InfoPair label="Plate number" value={vehicle.plate_number} />
                <InfoPair label="Body number" value={vehicle.body_number} />
                <InfoPair label="Body color"><span className="inline-flex items-center gap-2"><span className="h-5 w-5 rounded border border-[#c4d3da]" style={{ backgroundColor: vehicle.body_color || "transparent" }} />{vehicle.body_color || "—"}</span></InfoPair>
                <InfoPair label="Vehicle type" value={vehicle.vehicle_type} />
                <InfoPair label="Registry expiry" value={formatDate(vehicle.registry_expiration)} />
                <InfoPair label="Submitted" value={formatDateTime(vehicle.created_on)} />
                <InfoPair label="Reviewed" value={formatDateTime(vehicle.reviewed_at)} />
                {vehicle.verification_status === "rejected" && <InfoPair label="Rejection reason" value={vehicle.rejection_reason} />}
              </dl>

              <section aria-label="Owner details" className="rounded-md border border-[#dce8ed] bg-white px-3 sm:px-4">
                <h3 className="mb-1 mt-2 text-sm font-semibold text-[#244659]">Owner</h3>
                <dl className="m-0">
                  <InfoPair label="User ID" value={vehicle.owner?.user_id} />
                  <InfoPair label="Driver ID" value={vehicle.owner?.driver_id} />
                  <InfoPair label="Name" value={`${vehicle.owner?.first_name || ""} ${vehicle.owner?.last_name || ""}`.trim()} />
                  <InfoPair label="Contact number" value={vehicle.owner?.contact_number} />
                  <InfoPair label="Email" value={vehicle.owner?.email} />
                  <InfoPair label="License number" value={vehicle.owner?.license_num} />
                  <InfoPair label="License expiry" value={formatDate(vehicle.owner?.license_expiry)} />
                  <InfoPair label="Application status" value={vehicle.owner?.application_status} />
                  <InfoPair label="Owner submitted" value={formatDateTime(vehicle.owner?.submitted_at)} />
                  <InfoPair label="Owner reviewed" value={formatDateTime(vehicle.owner?.reviewed_at)} />
                  {vehicle.owner?.rejection_reason && <InfoPair label="Owner rejection reason" value={vehicle.owner.rejection_reason} />}
                </dl>
              </section>
            </div>

            <section aria-labelledby="registration-document-title" className="mt-4 rounded-md border border-[#dce8ed] bg-white p-3 sm:p-4">
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2"><h3 id="registration-document-title" className="m-0 text-sm font-semibold text-[#244659]">OR/CR document</h3>{vehicle.has_document && <button type="button" onClick={() => { imageRetryUsed.current = false; loadDocument(); }} disabled={documentState === "loading"} className="inline-flex items-center gap-1 rounded border border-[#c5d9e2] px-2.5 py-1.5 text-xs font-medium text-[#17658c] hover:bg-[#eef8ff] disabled:opacity-50"><RotateCw size={13} />Reload image</button>}</div>
              {!vehicle.has_document || documentState === "none" ? <p className="m-0 text-sm text-[#718792]">No registration document was uploaded.</p> : documentState === "loading" ? <p role="status" className="m-0 py-8 text-center text-sm text-[#718792]">Loading document…</p> : documentState === "error" ? <div role="status" className="flex flex-col items-center gap-2 py-5 text-sm text-[#718792]"><ImageOff size={24} /><span>Could not load the OR/CR image. Reload to request a fresh link.</span></div> : <>
                <a href={documentUrl} target="_blank" rel="noopener noreferrer" className="mb-2 inline-block text-xs font-medium text-[#0879ac] underline">Open document in a new tab</a>
                <img src={documentUrl} alt={`OR/CR document for vehicle ${vehicle.plate_number}`} onError={handleImageError} className="mx-auto max-h-[42vh] max-w-full rounded border border-[#dce8ed] object-contain" />
              </>}
            </section>

            {actionError && <p role="alert" className="mb-3 mt-4 text-sm text-rose-700">{actionError}</p>}
            {vehicle.verification_status === "pending" && <div className="mt-5 border-t border-[#d4e4eb] pt-4">
              {action === "approve" ? <div className="rounded-md border border-[#c8e5d4] bg-[#eef9f2] p-3"><p className="m-0 text-sm font-medium text-[#315f43]">Verify this vehicle registration?</p><div className="mt-3 flex justify-end gap-2"><button type="button" disabled={isSubmitting} onClick={() => { setAction(null); setActionError(""); }} className="rounded-md border border-[#becbd1] bg-white px-3 py-2 text-xs text-[#34515f] disabled:opacity-50">Cancel</button><button type="button" disabled={isSubmitting} onClick={() => handleAction("approve")} className="inline-flex items-center gap-1.5 rounded-md bg-[#16864b] px-3 py-2 text-xs font-semibold text-white hover:bg-[#116b3c] disabled:opacity-50">{isSubmitting ? "Approving…" : <><Check size={14} />Confirm approval</>}</button></div></div> : action === "reject" ? <form onSubmit={(event) => { event.preventDefault(); handleAction("reject"); }} className="rounded-md border border-[#e7d1d1] bg-white p-3"><label htmlFor="vehicle-rejection-reason" className="mb-1.5 block text-sm font-medium text-[#29485a]">Rejection reason</label><textarea id="vehicle-rejection-reason" value={reason} onChange={(event) => { setReason(event.target.value); setReasonError(""); }} maxLength={500} rows={4} disabled={isSubmitting} aria-invalid={Boolean(reasonError)} aria-describedby="vehicle-rejection-reason-error" className="w-full resize-y rounded-md border border-[#becbd1] px-3 py-2 text-sm text-[#243d48] outline-none focus:border-[#168dff] disabled:bg-[#f2f6f8]" />{reasonError && <p id="vehicle-rejection-reason-error" role="alert" className="mb-0 mt-1 text-xs text-rose-700">{reasonError}</p>}<div className="mt-1 flex items-center justify-between gap-2"><span className="text-xs text-[#718792]">{reason.length}/500</span><div className="flex gap-2"><button type="button" disabled={isSubmitting} onClick={() => { setAction(null); setReasonError(""); setActionError(""); }} className="rounded-md border border-[#becbd1] bg-white px-3 py-2 text-xs text-[#34515f] disabled:opacity-50">Cancel</button><button type="submit" disabled={isSubmitting || !reason.trim()} className="rounded-md bg-[#c1363b] px-3 py-2 text-xs font-semibold text-white hover:bg-[#a92d32] disabled:opacity-50">{isSubmitting ? "Rejecting…" : "Submit rejection"}</button></div></div></form> : <div className="flex justify-end gap-2"><button type="button" disabled={isSubmitting} onClick={() => { setReason(""); setReasonError(""); setActionError(""); setAction("reject"); }} className="rounded-md border border-[#d9b7b7] bg-white px-3 py-2 text-xs font-semibold text-[#a33a3a] hover:bg-[#fff0f0] disabled:opacity-50">Reject</button><button type="button" disabled={isSubmitting} onClick={() => { setActionError(""); setAction("approve"); }} className="rounded-md bg-[#16864b] px-3 py-2 text-xs font-semibold text-white hover:bg-[#116b3c] disabled:opacity-50">Approve</button></div>}
            </div>}
          </> : <p className="py-8 text-center text-sm text-[#718792]">Vehicle registration details are unavailable.</p>}
        </div>
        <footer className="flex justify-end border-t border-[#d4e4eb] bg-white px-4 py-2.5 sm:px-5"><button type="button" onClick={onClose} disabled={isSubmitting} className="inline-flex min-h-9 items-center justify-center rounded-md border border-[#aebfc7] bg-white px-4 text-[13px] font-medium text-[#29485a] hover:bg-[#f4f8fa] disabled:opacity-50">Close</button></footer>
      </section>
    </div>
  );
}
