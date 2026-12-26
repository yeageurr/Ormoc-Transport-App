import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { Check, X } from "lucide-react";
import {
  approveDriverApplication,
  getDriverApplication,
  getDriverApplicationLicensePhotoUrl,
  getDriverApplicationSelfieUrl,
  rejectDriverApplication,
} from "../../api/driverApplicationsAPI";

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

function InfoPair({ label, value, multiline = false }) {
  return <div className="grid min-w-0 grid-cols-[minmax(100px,0.8fr)_minmax(0,1.2fr)] gap-3 border-b border-[#e4edf1] py-2 last:border-0">
    <dt className="text-xs text-[#718792]">{label}</dt>
    <dd className={`m-0 min-w-0 text-sm font-medium text-[#29485a] ${multiline ? "break-words whitespace-pre-wrap" : "break-words"}`}>{value || "—"}</dd>
  </div>;
}

function statusTone(status) {
  if (status === "pending") return "border-[#f2d9a8] bg-[#fff8e8] text-[#8a5b12]";
  if (status === "approved") return "border-[#c8e5d4] bg-[#eef9f2] text-[#39734e]";
  if (status === "rejected") return "border-[#f4c7c7] bg-[#fff0f0] text-[#a33a3a]";
  return "border-[#d6e2e8] bg-[#f2f6f8] text-[#647c87]";
}

export default function DriverApplicationReviewModal({ userId, onClose, onRefreshList, onSuccess, onNotFound }) {
  const [application, setApplication] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [action, setAction] = useState(null);
  const [actionError, setActionError] = useState("");
  const [reason, setReason] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const requestCounter = useRef(0);
  const photoRequestCounter = useRef(0);
  const photoRequestInFlight = useRef(false);
  const [photo, setPhoto] = useState({ userId, phase: "idle", url: "", message: "" });
  const selfieRequestCounter = useRef(0);
  const selfieRequestInFlight = useRef(false);
  const activeSelfieUserId = useRef(userId);
  const [selfie, setSelfie] = useState({ userId, requestId: 0, phase: "idle", url: "", message: "" });
  const currentPhoto = photo.userId === userId
    ? photo
    : { userId, phase: "idle", url: "", message: "" };
  const currentSelfie = selfie.userId === userId
    ? selfie
    : { userId, requestId: 0, phase: "idle", url: "", message: "" };

  const clearPhoto = useCallback(() => {
    photoRequestCounter.current += 1;
    photoRequestInFlight.current = false;
    setPhoto({ userId, phase: "idle", url: "", message: "" });
  }, [userId]);

  const clearSelfie = useCallback(() => {
    selfieRequestCounter.current += 1;
    selfieRequestInFlight.current = false;
    activeSelfieUserId.current = null;
    setSelfie({ userId, requestId: 0, phase: "idle", url: "", message: "" });
  }, [userId]);

  const closeModal = useCallback(() => {
    clearPhoto();
    clearSelfie();
    onClose();
  }, [clearPhoto, clearSelfie, onClose]);

  useEffect(() => {
    const requestId = ++photoRequestCounter.current;
    photoRequestInFlight.current = false;
    const resetTimer = window.setTimeout(() => {
      if (photoRequestCounter.current === requestId) {
        setPhoto({ userId, phase: "idle", url: "", message: "" });
      }
    }, 0);
    return () => {
      window.clearTimeout(resetTimer);
      photoRequestCounter.current += 1;
      photoRequestInFlight.current = false;
    };
  }, [userId]);

  useLayoutEffect(() => {
    activeSelfieUserId.current = userId;
    const requestId = ++selfieRequestCounter.current;
    selfieRequestInFlight.current = false;
    const resetTimer = window.setTimeout(() => {
      if (selfieRequestCounter.current === requestId && activeSelfieUserId.current === userId) {
        setSelfie({ userId, requestId, phase: "idle", url: "", message: "" });
      }
    }, 0);
    return () => {
      window.clearTimeout(resetTimer);
      selfieRequestCounter.current += 1;
      selfieRequestInFlight.current = false;
      if (activeSelfieUserId.current === userId) activeSelfieUserId.current = null;
    };
  }, [userId]);

  const loadDetail = useCallback(async () => {
    const requestId = requestCounter.current + 1;
    requestCounter.current = requestId;
    setIsLoading(true);
    setLoadError("");
    try {
      const data = await getDriverApplication(userId);
      if (requestCounter.current === requestId) setApplication(data);
    } catch (error) {
      if (requestCounter.current === requestId) setLoadError(error?.message || "Could not load this application.");
    } finally {
      if (requestCounter.current === requestId) setIsLoading(false);
    }
  }, [userId]);

  const requestLicensePhoto = useCallback(async () => {
    if (photoRequestInFlight.current) return;
    photoRequestInFlight.current = true;
    const requestId = photoRequestCounter.current + 1;
    photoRequestCounter.current = requestId;
    setPhoto({ userId, phase: "url-loading", url: "", message: "" });
    try {
      const data = await getDriverApplicationLicensePhotoUrl(userId);
      if (photoRequestCounter.current === requestId) {
        if (typeof data?.url !== "string" || !data.url) {
          setPhoto({
            userId,
            phase: "error",
            url: "",
            message: "Could not load the license photo. Please try again.",
          });
        } else {
          setPhoto({ userId, phase: "image-loading", url: data.url, message: "" });
        }
      }
    } catch (error) {
      if (photoRequestCounter.current === requestId) {
        const message = error?.status === 404
          ? "The license photo is no longer available."
          : error?.status === 503
            ? "License photo storage is temporarily unavailable."
            : "Could not load the license photo. Please try again.";
        setPhoto({ userId, phase: "error", url: "", message });
      }
    } finally {
      if (photoRequestCounter.current === requestId) photoRequestInFlight.current = false;
    }
  }, [userId]);

  const requestSelfie = useCallback(async () => {
    if (selfieRequestInFlight.current || activeSelfieUserId.current !== userId) return;
    selfieRequestInFlight.current = true;
    const requestId = selfieRequestCounter.current + 1;
    selfieRequestCounter.current = requestId;
    setSelfie({ userId, requestId, phase: "url-loading", url: "", message: "" });
    try {
      const data = await getDriverApplicationSelfieUrl(userId);
      if (selfieRequestCounter.current === requestId && activeSelfieUserId.current === userId) {
        if (typeof data?.url !== "string" || !data.url) {
          setSelfie({
            userId,
            requestId,
            phase: "error",
            url: "",
            message: "Could not load the selfie. Please try again.",
          });
        } else {
          setSelfie({ userId, requestId, phase: "image-loading", url: data.url, message: "" });
        }
      }
    } catch (error) {
      if (selfieRequestCounter.current === requestId && activeSelfieUserId.current === userId) {
        const message = error?.status === 404
          ? "The selfie is no longer available."
          : error?.status === 503
            ? "Selfie storage is temporarily unavailable."
            : "Could not load the selfie. Please try again.";
        setSelfie({ userId, requestId, phase: "error", url: "", message });
      }
    } finally {
      if (selfieRequestCounter.current === requestId && activeSelfieUserId.current === userId) {
        selfieRequestInFlight.current = false;
      }
    }
  }, [userId]);

  const handlePhotoLoaded = () => {
    setPhoto((current) => current.userId === userId
      ? { ...current, phase: "loaded" }
      : current);
  };

  const handlePhotoFailed = () => {
    photoRequestCounter.current += 1;
    setPhoto({
      userId,
      phase: "error",
      url: "",
      message: "Could not load the license photo. The link may have expired. Request a new link to try again.",
    });
  };

  const handleSelfieLoaded = (loadedUserId, requestId) => {
    if (activeSelfieUserId.current !== loadedUserId || selfieRequestCounter.current !== requestId) return;
    setSelfie((current) => current.userId === loadedUserId && current.requestId === requestId
      ? { ...current, phase: "loaded" }
      : current);
  };

  const handleSelfieFailed = (failedUserId, requestId) => {
    if (activeSelfieUserId.current !== failedUserId || selfieRequestCounter.current !== requestId) return;
    selfieRequestCounter.current += 1;
    selfieRequestInFlight.current = false;
    setSelfie({
      userId: failedUserId,
      requestId,
      phase: "error",
      url: "",
      message: "Could not load the selfie. The link may have expired. Request a new link to try again.",
    });
  };

  useEffect(() => {
    const timer = window.setTimeout(loadDetail, 0);
    return () => {
      window.clearTimeout(timer);
      requestCounter.current += 1;
    };
  }, [loadDetail]);

  useEffect(() => {
    const handleKeyDown = (event) => { if (event.key === "Escape" && !isSubmitting) closeModal(); };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [closeModal, isSubmitting]);

  const handleAction = async (type) => {
    if (isSubmitting || application?.application_status !== "pending") return;
    setActionError("");
    setIsSubmitting(true);
    try {
      if (type === "approve") {
        await approveDriverApplication(userId);
        setAction(null);
        onSuccess("Driver application approved.");
      } else {
        await rejectDriverApplication(userId, reason.trim());
        setAction(null);
        onSuccess("Driver application rejected.");
      }
    } catch (error) {
      if (error?.status === 409) {
        await Promise.all([onRefreshList(), loadDetail()]);
        setAction(null);
        setActionError("This application is no longer pending.");
      } else if (error?.status === 404) {
        setAction(null);
        onNotFound();
      } else {
        setActionError(error?.message || "Could not update this application.");
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-[#173b4e]/45 p-3 sm:p-5" onMouseDown={(event) => event.target === event.currentTarget && !isSubmitting && closeModal()}>
      <section role="dialog" aria-modal="true" aria-labelledby="driver-application-title" className="max-h-[calc(100dvh-1.5rem)] w-full max-w-6xl overflow-y-auto rounded-xl border border-[#d4e4eb] bg-[#f5fbff] shadow-[0_18px_55px_rgba(10,44,63,0.24)]">
        <header className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-[#d4e4eb] bg-[#f5fbff] px-4 py-3 sm:px-5">
          <div className="min-w-0"><h2 id="driver-application-title" className="m-0 text-lg font-semibold text-[#173b4e]">Driver application</h2>{application?.driver_id && <p className="m-0 mt-0.5 text-sm font-medium text-[#526f7e]">{application.driver_id}</p>}</div>
          <button type="button" onClick={closeModal} disabled={isSubmitting} aria-label="Close driver application" className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-md text-[#52636b] hover:bg-[#e5f2f7] disabled:opacity-50"><X size={19} /></button>
        </header>

        <div className="px-4 py-4 sm:px-5">
          {isLoading ? <p role="status" className="py-8 text-center text-sm text-[#718792]">Loading application details…</p> : loadError ? <div className="py-8 text-center">{actionError && <p role="alert" className="mb-3 text-sm text-rose-700">{actionError}</p>}<p className="mb-3 text-sm text-rose-700">{loadError}</p><button type="button" onClick={loadDetail} className="rounded-md border border-[#aebfc7] bg-white px-4 py-2 text-sm text-[#29485a] hover:bg-[#f4f8fa]">Retry</button></div> : application ? <>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2"><p className="m-0 text-sm font-semibold text-[#244659]">Application details</p><span className={`inline-flex rounded-full border px-2.5 py-1 text-xs font-medium capitalize ${statusTone(application.application_status)}`}>{application.application_status || "Unknown"}</span></div>
            <div className="mt-4 grid grid-cols-1 items-start gap-4 lg:grid-cols-3">
              <dl className="m-0 min-w-0 rounded-md border border-[#dce8ed] bg-white px-3 sm:px-4">
                <InfoPair label="Driver ID" value={application.driver_id} />
                <InfoPair label="Name" value={`${application.first_name || ""} ${application.last_name || ""}`.trim()} />
                <InfoPair label="Contact number" value={application.contact_number} />
                <InfoPair label="Email" value={application.email} />
                <InfoPair label="License number" value={application.license_num} />
                <InfoPair label="License expiry" value={formatDate(application.license_expiry)} />
                <InfoPair label="Submitted" value={formatDateTime(application.submitted_at)} />
                <InfoPair label="Last follow-up" value={formatDateTime(application.last_followup_at)} />
                <InfoPair label="Reviewed" value={formatDateTime(application.reviewed_at)} />
                {application.rejection_reason && <InfoPair label="Rejection reason" value={application.rejection_reason} multiline />}
              </dl>

              <section aria-label="License photo" className="min-w-0 rounded-md border border-[#dce8ed] bg-white p-3 sm:p-4">
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                  <h3 className="m-0 text-sm font-semibold text-[#244659]">License photo</h3>
                  {application.has_license_photo && <button
                    type="button"
                    onClick={requestLicensePhoto}
                    disabled={currentPhoto.phase === "url-loading"}
                    className="rounded-md border border-[#c5d9e2] bg-white px-3 py-1.5 text-xs font-medium text-[#17658c] hover:bg-[#eef8ff] disabled:opacity-50"
                  >{currentPhoto.phase === "idle" ? "View license photo" : currentPhoto.phase === "url-loading" ? "Requesting link…" : "Request a new link"}</button>}
                </div>
                {!application.has_license_photo ? <p className="m-0 text-sm text-[#718792]">No license photo</p> : currentPhoto.phase === "url-loading" ? <p role="status" className="m-0 py-6 text-center text-sm text-[#718792]">Loading photo link…</p> : currentPhoto.phase === "image-loading" || currentPhoto.phase === "loaded" ? <div className="max-h-[30vh] overflow-auto text-center">{currentPhoto.phase === "image-loading" && <p role="status" className="m-0 py-2 text-sm text-[#718792]">Loading license photo…</p>}<img src={currentPhoto.url} alt={`License photo for ${application.driver_id}`} onLoad={handlePhotoLoaded} onError={handlePhotoFailed} className="mx-auto max-h-[30vh] max-w-full rounded border border-[#dce8ed] object-contain" /></div> : currentPhoto.phase === "error" ? <p role="alert" className="m-0 text-sm text-rose-700">{currentPhoto.message}</p> : null}
              </section>

              <section aria-label="Selfie" className="min-w-0 rounded-md border border-[#dce8ed] bg-white p-3 sm:p-4">
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                  <h3 className="m-0 text-sm font-semibold text-[#244659]">Selfie</h3>
                  {application.has_selfie && <button
                    type="button"
                    onClick={requestSelfie}
                    disabled={currentSelfie.phase === "url-loading"}
                    className="rounded-md border border-[#c5d9e2] bg-white px-3 py-1.5 text-xs font-medium text-[#17658c] hover:bg-[#eef8ff] disabled:opacity-50"
                  >{currentSelfie.phase === "idle" ? "View selfie" : currentSelfie.phase === "url-loading" ? "Requesting link…" : "Request a new link"}</button>}
                </div>
                {!application.has_selfie ? <p className="m-0 text-sm text-[#718792]">No selfie submitted</p> : currentSelfie.phase === "url-loading" ? <p role="status" className="m-0 py-6 text-center text-sm text-[#718792]">Loading selfie link…</p> : currentSelfie.phase === "image-loading" || currentSelfie.phase === "loaded" ? <div className="max-h-[30vh] overflow-auto text-center">{currentSelfie.phase === "image-loading" && <p role="status" className="m-0 py-2 text-sm text-[#718792]">Loading selfie…</p>}<img src={currentSelfie.url} alt={`Selfie for ${application.driver_id}`} onLoad={() => handleSelfieLoaded(currentSelfie.userId, currentSelfie.requestId)} onError={() => handleSelfieFailed(currentSelfie.userId, currentSelfie.requestId)} className="mx-auto max-h-[30vh] max-w-full rounded border border-[#dce8ed] object-contain" /></div> : currentSelfie.phase === "error" ? <p role="alert" className="m-0 text-sm text-rose-700">{currentSelfie.message}</p> : null}
              </section>
            </div>

            {actionError && <p role="alert" className="mb-3 mt-4 text-sm text-rose-700">{actionError}</p>}
            {application.application_status === "pending" && <div className="mt-5 border-t border-[#d4e4eb] pt-4">
              {action === "approve" ? <div className="rounded-md border border-[#c8e5d4] bg-[#eef9f2] p-3"><p className="m-0 text-sm font-medium text-[#315f43]">Approve this driver application?</p><div className="sticky bottom-0 z-20 -mx-3 mt-3 flex flex-wrap justify-end gap-2 border-t border-[#d4e4eb] bg-[#f5fbff] px-3 pb-1 pt-3"><button type="button" disabled={isSubmitting} onClick={() => { setAction(null); setActionError(""); }} className="rounded-md border border-[#becbd1] bg-white px-3 py-2 text-xs text-[#34515f] disabled:opacity-50">Cancel</button><button type="button" disabled={isSubmitting} onClick={() => handleAction("approve")} className="inline-flex items-center gap-1.5 rounded-md bg-[#16864b] px-3 py-2 text-xs font-semibold text-white hover:bg-[#116b3c] disabled:opacity-50">{isSubmitting ? "Approving…" : <><Check size={14} />Confirm approval</>}</button></div></div> : action === "reject" ? <form onSubmit={(event) => { event.preventDefault(); handleAction("reject"); }} className="rounded-md border border-[#e7d1d1] bg-white p-3"><label htmlFor="application-rejection-reason" className="mb-1.5 block text-sm font-medium text-[#29485a]">Rejection reason</label><textarea id="application-rejection-reason" value={reason} onChange={(event) => setReason(event.target.value)} maxLength={500} rows={4} disabled={isSubmitting} className="w-full resize-y rounded-md border border-[#becbd1] px-3 py-2 text-sm text-[#243d48] outline-none focus:border-[#168dff] disabled:bg-[#f2f6f8]" /><div className="sticky bottom-0 z-20 -mx-3 mt-1 flex flex-wrap items-center justify-between gap-2 border-t border-[#d4e4eb] bg-[#f5fbff] px-3 pb-1 pt-3"><span className="text-xs text-[#718792]">{reason.length}/500</span><div className="flex flex-wrap gap-2"><button type="button" disabled={isSubmitting} onClick={() => { setAction(null); setActionError(""); }} className="rounded-md border border-[#becbd1] bg-white px-3 py-2 text-xs text-[#34515f] disabled:opacity-50">Cancel</button><button type="submit" disabled={isSubmitting || !reason.trim()} className="rounded-md bg-[#c1363b] px-3 py-2 text-xs font-semibold text-white hover:bg-[#a92d32] disabled:opacity-50">{isSubmitting ? "Rejecting…" : "Submit rejection"}</button></div></div></form> : <div className="sticky bottom-0 z-20 flex flex-wrap justify-end gap-2 border-t border-[#d4e4eb] bg-[#f5fbff] py-3"><button type="button" disabled={isSubmitting} onClick={() => { setReason(""); setActionError(""); setAction("reject"); }} className="rounded-md border border-[#d9b7b7] bg-white px-3 py-2 text-xs font-semibold text-[#a33a3a] hover:bg-[#fff0f0] disabled:opacity-50">Reject</button><button type="button" disabled={isSubmitting} onClick={() => { setActionError(""); setAction("approve"); }} className="rounded-md bg-[#16864b] px-3 py-2 text-xs font-semibold text-white hover:bg-[#116b3c] disabled:opacity-50">Approve</button></div>}
            </div>}
          </> : <p className="py-8 text-center text-sm text-[#718792]">Application details are unavailable.</p>}
        </div>
        <footer className="flex justify-end border-t border-[#d4e4eb] bg-white px-4 py-2.5 sm:px-5"><button type="button" onClick={closeModal} disabled={isSubmitting} className="inline-flex min-h-9 items-center justify-center rounded-md border border-[#aebfc7] bg-white px-4 text-[13px] font-medium text-[#29485a] hover:bg-[#f4f8fa] disabled:opacity-50">Close</button></footer>
      </section>
    </div>
  );
}
