import { useEffect, useState } from "react";
import { X } from "lucide-react";
import {
  addVehicleBorrower,
  getEligibleBorrowers,
  getEligibleOwners,
  removeVehicleBorrower,
  transferVehicleOwnership,
  updateVehicle,
} from "../../api/vehiclesAPI";

const inputClass = "mt-1.5 w-full rounded-md border border-[#becbd1] bg-white px-3 py-2.5 text-sm text-[#203f4f] outline-none focus:border-[#168dff]";
const labelClass = "block text-xs font-medium text-[#405f6d]";
const dateValue = (value) => {
  if (!value) return "";
  const parts = new Intl.DateTimeFormat("en", {
    timeZone: "Asia/Manila", year: "numeric", month: "2-digit", day: "2-digit",
  }).formatToParts(new Date(value));
  const part = (type) => parts.find((item) => item.type === type)?.value;
  return `${part("year")}-${part("month")}-${part("day")}`;
};
const displayName = (person) => person ? `${person.first_name} ${person.last_name}` : "None";

export default function EditVehicleModal({ vehicle, onClose, onSuccess, onAssignmentSuccess }) {
  const [form, setForm] = useState({
    plate_number: vehicle.plate_number ?? "",
    body_number: vehicle.body_number ?? "",
    body_color: vehicle.body_color ?? "#2684A8",
    condition: vehicle.condition ?? "operational",
    registry_expiration: dateValue(vehicle.registry_expiration),
    is_registered: Boolean(vehicle.is_registered),
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [owners, setOwners] = useState([]);
  const [borrowerCandidates, setBorrowerCandidates] = useState([]);
  const [assignmentLoading, setAssignmentLoading] = useState(true);
  const [selectedOwnerId, setSelectedOwnerId] = useState("");
  const [keepPreviousOwner, setKeepPreviousOwner] = useState(false);
  const [transferReview, setTransferReview] = useState(false);
  const [transferError, setTransferError] = useState("");
  const [borrowerIdToAdd, setBorrowerIdToAdd] = useState("");
  const [borrowerError, setBorrowerError] = useState("");
  const [removingBorrowerId, setRemovingBorrowerId] = useState(null);
  const [assignmentSaving, setAssignmentSaving] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setAssignmentLoading(true);
    Promise.all([getEligibleOwners(vehicle.vehicle_id), getEligibleBorrowers(vehicle.vehicle_id)])
      .then(([ownerRows, borrowerRows]) => {
        if (!cancelled) {
          setOwners(ownerRows);
          setBorrowerCandidates(borrowerRows);
        }
      })
      .catch((requestError) => {
        if (!cancelled) setTransferError(requestError?.response?.data?.detail || requestError.message || "Could not load eligible drivers.");
      })
      .finally(() => { if (!cancelled) setAssignmentLoading(false); });
    return () => { cancelled = true; };
  }, [vehicle.vehicle_id]);

  useEffect(() => {
    const onKeyDown = (event) => { if (event.key === "Escape" && !saving) onClose(); };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose, saving]);

  const setField = (name, value) => {
    setForm((current) => ({ ...current, [name]: value }));
    setError("");
  };

  const submit = async (event) => {
    event.preventDefault();
    if (!form.plate_number.trim() || !form.body_number.trim() || !form.registry_expiration) {
      setError("Complete the plate number, body number, and registration expiry.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      const updated = await updateVehicle(vehicle.vehicle_id, {
        plate_number: form.plate_number.trim().toUpperCase(),
        body_number: form.body_number.trim(),
        body_color: form.body_color.toUpperCase(),
        condition: form.condition,
        registry_expiration: new Date(`${form.registry_expiration}T00:00:00+08:00`).toISOString(),
        is_registered: form.is_registered,
      });
      await onSuccess(updated);
    } catch (requestError) {
      const detail = requestError?.response?.data?.detail;
      setError(Array.isArray(detail) ? detail.map((item) => item.msg).join(", ") : detail || requestError.message || "Unable to save vehicle details.");
    } finally {
      setSaving(false);
    }
  };

  const selectedOwner = owners.find((driver) => String(driver.user_id) === String(selectedOwnerId));
  const activeOwners = owners.filter((driver) => driver.account?.status === "active" && driver.user_id !== vehicle.owner?.user_id);
  const assignedBorrowerIds = vehicle.borrower_ids || vehicle.borrowers?.map((borrower) => borrower.user_id) || [];
  const availableBorrowers = borrowerCandidates.filter((driver) =>
    driver.account?.status === "active" &&
    driver.user_id !== vehicle.owner?.user_id &&
    !assignedBorrowerIds.includes(driver.user_id)
  );

  const reviewTransfer = () => {
    setTransferError("");
    if (!selectedOwner) {
      setTransferError("Select an active driver as the new owner.");
      return;
    }
    setTransferReview(true);
  };

  const confirmTransfer = async () => {
    if (!selectedOwner) return;
    setAssignmentSaving(true);
    setTransferError("");
    try {
      const updated = await transferVehicleOwnership(vehicle.vehicle_id, {
        new_owner_id: selectedOwner.user_id,
        keep_previous_owner_as_borrower: keepPreviousOwner,
      });
      await onSuccess(updated);
    } catch (requestError) {
      setTransferError(requestError?.response?.data?.detail || requestError.message || "Ownership transfer failed.");
      setTransferReview(false);
    } finally {
      setAssignmentSaving(false);
    }
  };

  const addBorrower = async () => {
    if (!borrowerIdToAdd) {
      setBorrowerError("Select a driver to assign.");
      return;
    }
    setAssignmentSaving(true);
    setBorrowerError("");
    try {
      const updated = await addVehicleBorrower(vehicle.vehicle_id, Number(borrowerIdToAdd));
      setBorrowerIdToAdd("");
      await onAssignmentSuccess(updated);
    } catch (requestError) {
      setBorrowerError(requestError?.response?.data?.detail || requestError.message || "Could not assign this driver.");
    } finally {
      setAssignmentSaving(false);
    }
  };

  const removeBorrower = async (borrowerId) => {
    setAssignmentSaving(true);
    setBorrowerError("");
    try {
      const updated = await removeVehicleBorrower(vehicle.vehicle_id, borrowerId);
      setRemovingBorrowerId(null);
      await onAssignmentSuccess(updated);
    } catch (requestError) {
      setBorrowerError(requestError?.response?.data?.detail || requestError.message || "Could not remove this borrower.");
    } finally {
      setAssignmentSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-[#173b4e]/45 p-4" onMouseDown={(event) => event.target === event.currentTarget && !saving && onClose()}>
      <section role="dialog" aria-modal="true" aria-labelledby="edit-vehicle-title" className="max-h-[92vh] w-full max-w-[1080px] overflow-y-auto rounded-xl border border-[#d4e4eb] bg-[#f5fbff] p-4 shadow-[0_18px_55px_rgba(10,44,63,0.24)] sm:p-6">
        <div className="mb-5 flex items-start justify-between gap-4">
          <div>
            <h2 id="edit-vehicle-title" className="m-0 text-xl font-semibold text-[#173b4e]">Edit Vehicle</h2>
            <div className="mt-1.5 h-[2px] w-[60px] bg-[#168dff]" />
            <p className="mb-0 mt-3 text-sm text-[#647c87]">Vehicle {vehicle.vehicle_id} · {vehicle.plate_number?.toUpperCase()}</p>
          </div>
          <button type="button" onClick={onClose} disabled={saving} aria-label="Close" className="rounded-md border-0 bg-transparent p-1.5 text-[#52636b] hover:bg-[#e5f2f7] disabled:opacity-50"><X size={20} /></button>
        </div>

        {error && <p role="alert" className="mb-4 rounded-md bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</p>}
        <div className="mb-5 flex flex-col gap-5 lg:flex-row-reverse">
          <form id="edit-vehicle-form" onSubmit={submit} className="min-w-0 rounded-lg border border-[#d7e8ef] bg-white p-4 lg:w-[42%]">
            <fieldset className="grid grid-cols-1 gap-3 border-0 p-0 sm:grid-cols-2">
              <legend className="mb-2 text-sm font-semibold text-[#244659]">Vehicle details</legend>
              <label className={labelClass}>Plate number<input className={`${inputClass} uppercase`} value={form.plate_number} onChange={(event) => setField("plate_number", event.target.value.toUpperCase())} maxLength={8} required /></label>
              <label className={labelClass}>Body number<input className={inputClass} value={form.body_number} onChange={(event) => setField("body_number", event.target.value)} maxLength={10} required /></label>
              <label className={labelClass}>Vehicle type<input className={`${inputClass} bg-[#f1f5f7]`} value={vehicle.vehicle_type || "—"} readOnly /></label>
              <label className={labelClass}>Condition<select className={inputClass} value={form.condition} onChange={(event) => setField("condition", event.target.value)}><option value="new">New</option><option value="operational">Operational</option><option value="under_maintenance">Under maintenance</option></select></label>
              <label className={labelClass}>Body color<span className="mt-1.5 flex items-center gap-3 rounded-md border border-[#becbd1] bg-white px-3 py-1.5"><input aria-label="Vehicle body color" type="color" value={form.body_color} onChange={(event) => setField("body_color", event.target.value)} className="h-8 w-10 cursor-pointer border-0 bg-transparent p-0" /><span className="text-sm text-[#203f4f]">{form.body_color}</span></span></label>
              <label className={labelClass}>Registration expiry<input className={inputClass} type="date" value={form.registry_expiration} onChange={(event) => setField("registry_expiration", event.target.value)} required /></label>
              <label className="flex min-h-11 items-center gap-2 text-xs font-medium text-[#405f6d]"><input type="checkbox" checked={form.is_registered} onChange={(event) => setField("is_registered", event.target.checked)} className="h-4 w-4 accent-[#168dff]" />Vehicle is registered</label>
              <label className={labelClass}>Activity status<input className={`${inputClass} bg-[#f1f5f7]`} value={vehicle.activity_status || "—"} readOnly /></label>
            </fieldset>
          </form>

          <div className="min-w-0 space-y-4 lg:flex-1">
            <div className="space-y-4 rounded-lg border border-[#d7e8ef] bg-white p-4">
              <div><p className="m-0 text-[11px] font-semibold uppercase tracking-wide text-[#718792]">Primary owner</p><p className="mb-0 mt-1 text-sm font-semibold text-[#29485a]">{displayName(vehicle.owner)}</p><p className="m-0 text-xs capitalize text-[#647c87]">{vehicle.owner?.role || "driver"} · {vehicle.owner?.account_status || "status unavailable"}</p></div>

              <div className="border-t border-[#e5eef2] pt-3">
                <h3 className="m-0 text-sm font-semibold text-[#244659]">Borrowers / secondary drivers</h3>
                {vehicle.borrowers?.length ? <ul className="mt-2 space-y-2 p-0">
                  {vehicle.borrowers.map((borrower) => <li key={borrower.user_id} className="flex flex-wrap items-center justify-between gap-2 rounded-md bg-[#f5fbff] px-3 py-2">
                    <div><p className="m-0 text-sm font-medium text-[#29485a]">{displayName(borrower)}</p><p className="m-0 text-xs capitalize text-[#647c87]">{borrower.role} · {borrower.account_status}</p></div>
                    {removingBorrowerId === borrower.user_id ? <span className="flex items-center gap-2 text-xs"><span className="text-[#647c87]">Remove assignment?</span><button type="button" disabled={assignmentSaving} onClick={() => removeBorrower(borrower.user_id)} className="rounded border border-rose-200 bg-white px-2 py-1 font-semibold text-rose-700 disabled:opacity-50">Confirm</button><button type="button" disabled={assignmentSaving} onClick={() => setRemovingBorrowerId(null)} className="rounded border border-[#d7e8ef] bg-white px-2 py-1 text-[#405f6d]">Cancel</button></span> : <button type="button" onClick={() => setRemovingBorrowerId(borrower.user_id)} className="rounded border border-[#d7e8ef] bg-white px-3 py-2 text-xs font-semibold text-[#526d79] hover:bg-[#f4f9fb]">Remove</button>}
                  </li>)}
                </ul> : <p className="mb-0 mt-2 text-xs text-[#718792]">No borrowers assigned.</p>}
                {borrowerError && <p role="alert" className="mb-0 mt-2 text-xs text-rose-700">{borrowerError}</p>}
                <div className="mt-3 flex flex-wrap gap-2">
                  <select aria-label="Select a borrower" className={`${inputClass} mt-0 min-w-[220px] flex-1`} value={borrowerIdToAdd} onChange={(event) => setBorrowerIdToAdd(event.target.value)} disabled={assignmentLoading || assignmentSaving || availableBorrowers.length === 0 || vehicle.activity_status !== "active"}>
                    <option value="">{assignmentLoading ? "Loading drivers…" : availableBorrowers.length ? "Select an active driver" : "No eligible drivers"}</option>
                    {availableBorrowers.map((driver) => <option key={driver.user_id} value={driver.user_id}>{driver.first_name} {driver.last_name} · {driver.contact_number}</option>)}
                  </select>
                  <button type="button" onClick={addBorrower} disabled={assignmentSaving || assignmentLoading || !borrowerIdToAdd || vehicle.activity_status !== "active"} className="min-h-11 rounded-md border-0 bg-[#168dff] px-4 text-xs font-semibold text-white hover:bg-[#0876db] disabled:opacity-50">{assignmentSaving ? "Saving…" : "Add borrower"}</button>
                </div>
                <p className="mb-0 mt-2 text-xs text-[#718792]">Assignments are blocked while a trip using this vehicle is active.</p>
              </div>
            </div>

            <div className="rounded-lg border border-[#d7e8ef] bg-white p-4">
              <h3 className="m-0 text-sm font-semibold text-[#244659]">Change owner</h3>
              {!transferReview ? <>
                <div className="mt-2 grid gap-3 sm:grid-cols-[1fr_auto]">
                  <select aria-label="New primary owner" className={`${inputClass} mt-0`} value={selectedOwnerId} onChange={(event) => setSelectedOwnerId(event.target.value)} disabled={assignmentLoading || assignmentSaving || activeOwners.length === 0}>
                    <option value="">{assignmentLoading ? "Loading active drivers…" : activeOwners.length ? "Select an active driver" : "No eligible active drivers"}</option>
                    {activeOwners.map((driver) => <option key={driver.user_id} value={driver.user_id}>{driver.first_name} {driver.last_name} · {driver.contact_number}</option>)}
                  </select>
                  <button type="button" onClick={reviewTransfer} disabled={!selectedOwnerId || assignmentLoading || assignmentSaving} className="min-h-11 rounded-md border border-[#168dff] bg-white px-4 text-xs font-semibold text-[#0879ac] hover:bg-[#eaf7fc] disabled:opacity-50">Review transfer</button>
                </div>
                <fieldset className="mt-3 flex flex-wrap gap-x-5 gap-y-2 border-0 p-0 text-xs text-[#405f6d]">
                  <legend className="mb-2 font-medium">Previous owner after transfer</legend>
                  <label className="flex min-h-11 items-center gap-2"><input type="radio" name="previous-owner" checked={!keepPreviousOwner} onChange={() => setKeepPreviousOwner(false)} />Remove from this vehicle</label>
                  <label className="flex min-h-11 items-center gap-2"><input type="radio" name="previous-owner" checked={keepPreviousOwner} onChange={() => setKeepPreviousOwner(true)} />Keep as a borrower</label>
                </fieldset>
              </> : <div className="mt-3 rounded-md border border-[#b9d9e7] bg-[#f5fbff] p-3">
                <p className="m-0 text-sm font-semibold text-[#244659]">Confirm ownership transfer</p>
                <dl className="mt-2 grid grid-cols-1 gap-2 text-xs sm:grid-cols-2"><div><dt className="text-[#718792]">Current owner</dt><dd className="m-0 font-medium text-[#29485a]">{displayName(vehicle.owner)}</dd></div><div><dt className="text-[#718792]">New owner</dt><dd className="m-0 font-medium text-[#29485a]">{displayName(selectedOwner)}</dd></div></dl>
                <ul className="my-3 list-disc space-y-1 pl-5 text-xs leading-relaxed text-[#526d79]">
                  <li>The new owner becomes the vehicle's sole primary owner.</li>
                  {assignedBorrowerIds.includes(selectedOwner?.user_id) && <li>The new owner will be removed from this vehicle's borrower assignments.</li>}
                  <li>All other existing borrowers remain assigned.</li>
                  <li>The previous owner will {keepPreviousOwner ? "remain assigned as a borrower" : "be removed from this vehicle"}.</li>
                  <li>Past trip and GPS records remain linked to their existing driver and vehicle IDs.</li>
                </ul>
                <div className="flex flex-wrap justify-end gap-2"><button type="button" disabled={assignmentSaving} onClick={() => setTransferReview(false)} className="min-h-11 rounded-md border border-[#becbd1] bg-white px-4 text-xs font-semibold text-[#405f6d]">Back</button><button type="button" disabled={assignmentSaving} onClick={confirmTransfer} className="min-h-11 rounded-md border-0 bg-[#168dff] px-4 text-xs font-semibold text-white hover:bg-[#0876db] disabled:opacity-50">{assignmentSaving ? "Transferring…" : "Confirm transfer"}</button></div>
              </div>}
              {transferError && <p role="alert" className="mb-0 mt-2 text-xs text-rose-700">{transferError}</p>}
            </div>
          </div>
        </div>
        <div className="flex justify-end gap-2 border-t border-[#dbe8ee] pt-4">
          <button type="button" onClick={onClose} disabled={saving} className="rounded-md border border-[#becbd1] bg-white px-4 py-2 text-sm font-medium text-[#405f6d] hover:bg-[#f4f9fb] disabled:opacity-50">Cancel</button>
          <button type="submit" form="edit-vehicle-form" disabled={saving} className="rounded-md border border-[#0876db] bg-[#168dff] px-4 py-2 text-sm font-semibold text-white hover:bg-[#0876db] disabled:cursor-wait disabled:opacity-60">{saving ? "Saving…" : "Save changes"}</button>
        </div>
      </section>
    </div>
  );
}
