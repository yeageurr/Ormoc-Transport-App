import { useEffect, useState } from "react";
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
    timeZone: "Asia/Manila",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(date);
  const part = (type) => parts.find((item) => item.type === type)?.value;
  return `${part("year")}-${part("month")}-${part("day")}`;
};

export default function EditDriverDetailsModal({ driver, onClose, onSuccess }) {
  const vehicle = driver.vehicle_details;
  const [form, setForm] = useState({
    first_name: driver.first_name ?? "",
    last_name: driver.last_name ?? "",
    contact_number: driver.contact_number ?? "",
    email: driver.email ?? "",
    license_num: driver.license_num ?? "",
    license_expiry: dateValue(driver.license_expiry),
    vehicle_plate_number: vehicle?.plate_number ?? driver.vehicle_plate_number ?? "",
    vehicle_body_number: vehicle?.body_number ?? "",
    vehicle_body_color: vehicle?.body_color ?? "#2684A8",
    vehicle_registry_expiration: dateValue(vehicle?.registry_expiration),
    vehicle_condition: vehicle?.condition ?? "operational",
    vehicle_is_registered: vehicle?.is_registered ?? true,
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
    if (vehicle && (!form.vehicle_plate_number.trim() || !form.vehicle_body_number.trim() || !form.vehicle_registry_expiration)) {
      setError("Complete all assigned vehicle details.");
      return;
    }

    const dateAsIso = (date) => new Date(`${date}T00:00:00+08:00`).toISOString();
    const payload = {
      first_name: form.first_name.trim(),
      last_name: form.last_name.trim(),
      contact_number: form.contact_number,
      email: form.email.trim() || null,
      license_num: form.license_num.trim(),
      license_expiry: dateAsIso(form.license_expiry),
    };
    if (vehicle) {
      payload.vehicle_plate_number = form.vehicle_plate_number.trim().toUpperCase();
      payload.vehicle_body_number = form.vehicle_body_number.trim();
      payload.vehicle_body_color = form.vehicle_body_color.toUpperCase();
      payload.vehicle_registry_expiration = dateAsIso(form.vehicle_registry_expiration);
      payload.vehicle_condition = form.vehicle_condition;
      payload.vehicle_is_registered = form.vehicle_is_registered;
    }

    setSaving(true);
    try {
      const updatedDriver = await updateDriver(driver.user_id, payload);
      await onSuccess(updatedDriver);
    } catch (requestError) {
      const detail = requestError?.response?.data?.detail;
      setError(Array.isArray(detail)
        ? detail.map((item) => item.msg).join(", ")
        : detail || requestError.message || "Unable to save driver details.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-[#173b4e]/45 p-4" onMouseDown={(event) => event.target === event.currentTarget && !saving && onClose()}>
      <section role="dialog" aria-modal="true" aria-labelledby="edit-driver-title" className="max-h-[92vh] w-full max-w-[720px] overflow-y-auto rounded-xl border border-[#d4e4eb] bg-[#f5fbff] p-6 shadow-[0_18px_55px_rgba(10,44,63,0.24)] sm:p-7">
        <div className="mb-5 flex items-start justify-between gap-4">
          <div>
            <h2 id="edit-driver-title" className="m-0 text-xl font-semibold text-[#173b4e]">Edit Driver and Vehicle</h2>
            <div className="mt-1.5 h-[2px] w-[60px] bg-[#168dff]" />
            <p className="mb-0 mt-3 text-sm text-[#647c87]">{driver.first_name} {driver.last_name} · Driver ID {driver.driver_id}</p>
          </div>
          <button type="button" onClick={onClose} disabled={saving} aria-label="Close" className="rounded-md border-0 bg-transparent p-1.5 text-[#52636b] hover:bg-[#e5f2f7] disabled:opacity-50"><X size={20} /></button>
        </div>

        <p className="mb-5 rounded-md bg-[#eaf6fb] px-3 py-2.5 text-xs leading-relaxed text-[#526f7c]">Administrators can update driver personal, contact, and license details, along with the assigned vehicle record. Phone changes also update the driver's login username. Vehicle type and live activity status remain system-managed.</p>
        <form onSubmit={submit} className="space-y-5">
          {error ? <p role="alert" className="m-0 rounded-md bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</p> : null}

          <fieldset className="grid grid-cols-1 gap-3 border-0 p-0 sm:grid-cols-2">
            <legend className="mb-2 text-sm font-semibold text-[#244659]">Driver information</legend>
            <label className={labelClass}>First name
              <input className={inputClass} value={form.first_name} onChange={(event) => setField("first_name", event.target.value)} maxLength={50} required />
            </label>
            <label className={labelClass}>Last name
              <input className={inputClass} value={form.last_name} onChange={(event) => setField("last_name", event.target.value)} maxLength={50} required />
            </label>
            <label className={labelClass}>Mobile number / login username
              <input className={inputClass} value={form.contact_number} onChange={(event) => setField("contact_number", event.target.value.replace(/\D/g, "").slice(0, 11))} inputMode="numeric" maxLength={11} required />
            </label>
            <label className={labelClass}>Email address
              <input className={inputClass} type="email" value={form.email} onChange={(event) => setField("email", event.target.value)} maxLength={255} />
            </label>
            <label className={labelClass}>Driver license number
              <input className={inputClass} value={form.license_num} onChange={(event) => setField("license_num", event.target.value)} maxLength={13} required />
            </label>
            <label className={labelClass}>License expiry date
              <input className={inputClass} type="date" value={form.license_expiry} onChange={(event) => setField("license_expiry", event.target.value)} required />
            </label>
          </fieldset>

          <fieldset className="grid grid-cols-1 gap-3 border-0 border-t border-[#dbe8ee] p-0 pt-4 sm:grid-cols-2">
            <legend className="mb-2 text-sm font-semibold text-[#244659]">Assigned vehicle</legend>
            {vehicle ? <>
              <label className={labelClass}>Plate number
                <input className={`${inputClass} uppercase`} value={form.vehicle_plate_number} onChange={(event) => setField("vehicle_plate_number", event.target.value.toUpperCase())} maxLength={8} required />
              </label>
              <label className={labelClass}>Body number
                <input className={inputClass} value={form.vehicle_body_number} onChange={(event) => setField("vehicle_body_number", event.target.value)} maxLength={10} required />
              </label>
              <label className={labelClass}>Body color
                <div className="mt-1.5 flex items-center gap-3 rounded-md border border-[#becbd1] bg-white px-3 py-1.5">
                  <input aria-label="Vehicle body color" type="color" value={/^#[0-9A-Fa-f]{6}$/.test(form.vehicle_body_color) ? form.vehicle_body_color : "#2684A8"} onChange={(event) => setField("vehicle_body_color", event.target.value.toUpperCase())} className="h-8 w-10 cursor-pointer border-0 bg-transparent p-0" />
                  <span className="text-sm text-[#203f4f]">{form.vehicle_body_color}</span>
                </div>
              </label>
              <label className={labelClass}>Vehicle type
                <input className={`${inputClass} bg-[#f1f5f7]`} value={vehicle.vehicle_type || "Multicab"} disabled />
              </label>
              <label className={labelClass}>Vehicle condition
                <select className={inputClass} value={form.vehicle_condition} onChange={(event) => setField("vehicle_condition", event.target.value)}>
                  <option value="new">New</option>
                  <option value="operational">Operational</option>
                  <option value="under_maintenance">Under maintenance</option>
                </select>
              </label>
              <label className={labelClass}>Registration expiry date
                <input className={inputClass} type="date" value={form.vehicle_registry_expiration} onChange={(event) => setField("vehicle_registry_expiration", event.target.value)} required />
              </label>
              <label className="flex items-center gap-2 self-end pb-2 text-xs font-medium text-[#405f6d]">
                <input type="checkbox" checked={form.vehicle_is_registered} onChange={(event) => setField("vehicle_is_registered", event.target.checked)} className="h-4 w-4 accent-[#168dff]" />
                Vehicle is registered
              </label>
            </> : <p className="m-0 rounded-md bg-white px-3 py-3 text-sm text-[#718792] sm:col-span-2">No vehicle is currently assigned to this driver.</p>}
          </fieldset>

          <div className="flex justify-end gap-2 border-t border-[#dbe8ee] pt-4">
            <button type="button" onClick={onClose} disabled={saving} className="rounded-md border border-[#becbd1] bg-white px-4 py-2 text-sm font-medium text-[#405f6d] hover:bg-[#f4f9fb] disabled:opacity-50">Cancel</button>
            <button type="submit" disabled={saving} className="rounded-md border border-[#0876db] bg-[#168dff] px-4 py-2 text-sm font-semibold text-white hover:bg-[#0876db] disabled:cursor-wait disabled:opacity-60">{saving ? "Saving…" : "Save changes"}</button>
          </div>
        </form>
      </section>
    </div>
  );
}
