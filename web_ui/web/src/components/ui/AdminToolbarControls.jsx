import { Search } from "lucide-react";

export const adminFilterClassName = "h-[35px] min-w-0 max-w-full rounded-lg border border-[#becbd1] bg-white px-3 text-[12px] text-[#243d48] outline-none transition-colors focus:border-[#168dff] max-[520px]:h-11";
export const adminCreateButtonClassName = "ml-auto inline-flex h-[35px] max-w-full cursor-pointer items-center justify-center rounded-md border-0 bg-[#168dff] px-4 text-[12px] font-semibold text-white transition-colors hover:bg-[#0876db] max-[520px]:ml-0 max-[520px]:h-11 max-[520px]:w-full";

export function AdminSearchField({ value, onChange, placeholder, className = "" }) {
  return (
    <div className={`relative h-[35px] w-[186px] min-w-0 shrink-0 max-[520px]:h-11 max-[520px]:w-full ${className}`}>
      <Search size={15} stroke="#52636b" className="absolute left-3 top-1/2 -translate-y-1/2" />
      <input
        type="text"
        placeholder={placeholder}
        value={value}
        onChange={onChange}
        className="h-full w-full rounded-lg border border-[#becbd1] bg-white pl-9 pr-3 text-[12px] text-[#243d48] outline-none transition-colors placeholder:text-[#52636b] focus:border-[#168dff]"
      />
    </div>
  );
}
