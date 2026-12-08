import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { X } from "lucide-react";
import { updateDriver } from "../../api/usersAPI";

const inputClass = "mt-1.5 w-full rounded-md border border-[#becbd1] bg-white px-3 py-2.5 text-sm text-[#203f4f] outline-none focus:border-[#168dff]";
const labelClass = "block text-xs font-medium text-[#405f6d]";

const dateValue = (value) => {
  if (!value) return "";
  const asString = String(value);
  if (/^\d{4}-\d{2}-\d{2}$/.test(asString)) return asString;
  const date = new Date(asString);
  if (Number.isNaN(date.getTime())) return "";
  const parts = new Intl.DateTimeFormat("en", {
    timeZone: "Asia/Manila", year: "numeric", month: "2-digit", day: "2-digit",
  }).formatToParts(date);
  const part = (type) => parts.find((item) => item.type === type)?.value;
  return `${part("year")}-${part("month")}-${part("day")}`;
};

export default function EditDriverDetailsModal({ driver, onClose, onSuccess }) {
  const [form, setForm] = useState({
    first_name: driver.first_name ?? "",
    last_name: driver.last_name ?? "",
    contact_number: driver.contact_number ?? "",
    email: driver.email ?? "",
    license_num: driver.license_num ?? "",
    license_expiry: dateValue(driver.license_expiry),
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const handleKeyDown = (event) => {
      if (event.key === "Escape" && !saving) onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose, saving]);

  const setField = (name, value) => {
    setForm((current) => ({ ...current, [name]: value }));
    setError("");
  };

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    if (!form.first_name.trim() || !form.last_name.trim()) {
      setError("Enter the driver's first and last name.");
      return;
    }
    if (!/^\d{11}$/.test(form.contact_number)) {
      setError("Phone number must be exactly 11 digits.");
      return;
    }
    if (form.email.trim() && !/^[^\s@]+@[^\s@]+\.[A-Za-z]{2,}$/.test(form.email.trim())) {
      setError("Enter a valid email address.");
      return;
    }
    if (!form.license_num.trim() || !form.license_expiry) {
      setError("Complete the driver's license number and expiry date.");
      return;
    }

    const payload = {
      first_name: form.first_name.trim(),
      last_name: form.last_name.trim(),
      contact_number: form.contact_number,
      email: form.email.trim() || null,
      license_num: form.license_num.trim(),
      license_expiry: new Date(`${form.license_expiry}T00:00:00+08:00`).toISOString(),
    };

    setSaving(true);
    try {
      const updatedDriver = await updateDriver(driver.user_id, payload);
      await onSuccess(updatedDriver);
    } catch (requestError) {
      const detail = requestError?.response?.data?.detail;
      setError(Array.isArray(detail)
        ? detail.map((item) => item.msg).join(", ")
        : detail || requestError.message || "Unable to save driver account details.");
    } finally {
      setSaving(false);
    }
  };

  const vehicle = driver.vehicle_details;
  const isBorrowed = vehicle && vehicle.owner_id !== driver.user_id;

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-[#173b4e]/45 p-4" onMouseDown={(event) => event.target === event.currentTarget && !saving && onClose()}>
      <section role="dialog" aria-modal="true" aria-labelledby="edit-driver-title" className="max-h-[92vh] w-full max-w-[720px] overflow-y-auto rounded-xl border border-[#d4e4eb] bg-[#f5fbff] p-6 shadow-[0_18px_55px_rgba(10,44,63,0.24)] sm:p-7">
        <div className="mb-5 flex items-start justify-between gap-4">
          <div>
            <h2 id="edit-driver-title" className="m-0 text-xl font-semibold text-[#173b4e]">Edit Driver Account</h2>
            <div className="mt-1.5 h-[2px] w-[60px] bg-[#168dff]" />
            <p className="mb-0 mt-3 text-sm text-[#647c87]">{driver.first_name} {driver.last_name} · Driver ID {driver.driver_id}</p>
          </div>
          <button type="button" onClick={onClose} disabled={saving} aria-label="Close" className="rounded-md border-0 bg-transparent p-1.5 text-[#52636b] hover:bg-[#e5f2f7] disabled:opacity-50"><X size={20} /></button>
        </div>

        <p className="mb-5 rounded-md bg-[#eaf6fb] px-3 py-2.5 text-xs leading-relaxed text-[#526f7c]">Update this driver's personal, contact, and license details. Phone changes also update the driver's login username. Account status remains controlled by the Suspend, Reactivate, and Deactivate actions. Vehicle records are managed separately.</p>
        <form onSubmit={submit} className="space-y-5">
          {error ? <p role="alert" className="m-0 rounded-md bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</p> : null}
          <div className="rounded-md border border-[#d7e8ef] bg-white px-3 py-2.5 text-xs text-[#405f6d]">
            Account status: <span className="font-semibold capitalize">{driver.account?.status || "unknown"}</span>
          </div>
          <fieldset className="grid grid-cols-1 gap-3 border-0 p-0 sm:grid-cols-2">
            <legend className="mb-2 text-sm font-semibold text-[#244659]">Driver information</legend>
            <label className={labelClass}>First name<input className={inputClass} value={form.first_name} onChange={(event) => setField("first_name", event.target.value)} maxLength={50} required /></label>
            <label className={labelClass}>Last name<input className={inputClass} value={form.last_name} onChange={(event) => setField("last_name", event.target.value)} maxLength={50} required /></label>
            <label className={labelClass}>Mobile number / login username<input className={inputClass} value={form.contact_number} onChange={(event) => setField("contact_number", event.target.value.replace(/\D/g, "").slice(0, 11))} inputMode="numeric" maxLength={11} required /></label>
            <label className={labelClass}>Email address<input className={inputClass} type="email" value={form.email} onChange={(event) => setField("email", event.target.value)} maxLength={255} /></label>
            <label className={labelClass}>Driver license number<input className={inputClass} value={form.license_num} onChange={(event) => setField("license_num", event.target.value)} maxLength={13} required /></label>
            <label className={labelClass}>License expiry date<input className={inputClass} type="date" value={form.license_expiry} onChange={(event) => setField("license_expiry", event.target.value)} required /></label>
          </fieldset>

          <div className="border-t border-[#dbe8ee] pt-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="m-0 text-sm font-semibold text-[#244659]">Assigned vehicle (read-only)</h3>
                {vehicle ? <p className="mb-0 mt-1 text-xs text-[#647c87]">{isBorrowed ? "Borrowed vehicle · Owner" : "Owned vehicle"}: {vehicle.owner ? `${vehicle.owner.first_name} ${vehicle.owner.last_name}` : "Owner details unavailable"}</p> : <p className="mb-0 mt-1 text-xs text-[#647c87]">No vehicle is currently assigned to this driver.</p>}
              </div>
              <Link to="/vehicles" onClick={onClose} className="rounded-md border border-[#a8d5e8] bg-white px-3 py-2 text-xs font-semibold text-[#0879ac] hover:bg-[#eaf7fc]">Open Vehicles</Link>
            </div>
            {vehicle && <dl className="mt-3 grid grid-cols-2 gap-3 rounded-md bg-white p-3 text-xs sm:grid-cols-4">
              <div><dt className="text-[#718792]">Plate number</dt><dd className="m-0 font-semibold text-[#29485a]">{vehicle.plate_number?.toUpperCase() || "—"}</dd></div>
              <div><dt className="text-[#718792]">Body number</dt><dd className="m-0 text-[#29485a]">{vehicle.body_number || "—"}</dd></div>
              <div><dt className="text-[#718792]">Type</dt><dd className="m-0 text-[#29485a]">{vehicle.vehicle_type || "—"}</dd></div>
              <div><dt className="text-[#718792]">Assignment</dt><dd className="m-0 text-[#29485a]">{isBorrowed ? "Borrower" : "Primary driver"}</dd></div>
            </dl>}
          </div>

          <div className="flex justify-end gap-2 border-t border-[#dbe8ee] pt-4">
            <button type="button" onClick={onClose} disabled={saving} className="rounded-md border border-[#becbd1] bg-white px-4 py-2 text-sm font-medium text-[#405f6d] hover:bg-[#f4f9fb] disabled:opacity-50">Cancel</button>
            <button type="submit" disabled={saving} className="rounded-md border border-[#0876db] bg-[#168dff] px-4 py-2 text-sm font-semibold text-white hover:bg-[#0876db] disabled:cursor-wait disabled:opacity-60">{saving ? "Saving…" : "Save changes"}</button>
          </div>
        </form>
      </section>
    </div>
  );
}
