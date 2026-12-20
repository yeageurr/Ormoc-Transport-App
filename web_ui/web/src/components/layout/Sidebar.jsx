import { NavLink } from "react-router-dom";
import { Users, History, LogOut, UserCircle, UserRound, CarFront, LayoutDashboard, ClipboardCheck, FileCheck2 } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import ormocDriverMark from "../../assets/ormoc-driver-mark.png";

const mainLinks = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/users", label: "Driver Accounts", icon: Users },
  { to: "/driver-applications", label: "Driver Applications", icon: ClipboardCheck },
  { to: "/vehicles", label: "Vehicles", icon: CarFront },
  { to: "/vehicle-registrations", label: "Vehicle Registrations", icon: FileCheck2 },
  { to: "/audit-logs", label: "Audit Trail", icon: History },
  { to: "/account", label: "My Account", icon: UserRound },
];

export default function Sidebar({ onOpenLogout, isOpen, onClose }) {
  const { account } = useAuth();

  return (
    <>
      {isOpen && (
        <button
          type="button"
          aria-label="Close navigation menu"
          onClick={onClose}
          className="fixed inset-0 z-40 bg-[#0c1f2a]/40 min-[761px]:hidden"
        />
      )}
      <aside className={`fixed inset-y-0 left-0 z-50 flex h-dvh w-[min(84vw,300px)] shrink-0 flex-col justify-between bg-[#A9E4FF] px-2.5 pb-3 pt-4 shadow-[8px_0_28px_rgba(10,44,63,0.16)] transition-transform duration-200 ease-out min-[761px]:static min-[761px]:z-auto min-[761px]:h-full min-[761px]:w-[264px] min-[761px]:translate-x-0 min-[761px]:shadow-none ${isOpen ? "translate-x-0" : "-translate-x-full"}`}>
        <div>
          <NavLink to="/dashboard" onClick={onClose} className="mb-7 mt-4 flex h-24 items-center justify-center gap-3.5 rounded-lg">
            <img className="h-max w-[62px] object-contain" src={ormocDriverMark} alt="Ormoc City transport logo" />
            <div>
              <strong className="block text-[28px] leading-[1.05] text-[#091c26]">OTA</strong>
              <span className="mt-[5px] block text-sm text-[#0b2533]">Admin Portal</span>
            </div>
          </NavLink>

          <div className="mb-7">
            <p className="mb-2.5 px-2.5 text-[10px] font-semibold tracking-[.11em] text-[#365d6c]">ACCOUNT MANAGEMENT</p>
            <nav aria-label="Main navigation" className="flex flex-col gap-1">
              {mainLinks.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  onClick={onClose}
                  className={({ isActive }) => `flex min-h-[44px] items-center gap-[11px] rounded-md px-[11px] text-left text-sm transition-colors ${isActive ? "bg-[#00AEFF]/25 font-medium text-[#0070E8]" : "bg-transparent font-normal text-[#234758] hover:bg-white/35"}`}
                >
                  <Icon className="h-[21px] w-[21px] shrink-0" />
                  <span>{label}</span>
                </NavLink>
              ))}
            </nav>
          </div>
        </div>

        <div className="mt-auto w-full border-t border-[#6db4cf] px-[9px] pt-3">
          <div className="mb-[15px] flex items-center gap-[10px] max-[760px]:mb-3">
            <div className="grid h-[31px] w-[31px] shrink-0 place-items-center rounded-full bg-[#a6e3fa] text-[#0879ac]">
              <UserCircle />
            </div>
            <div className="min-w-0 overflow-hidden">
              <p className="truncate text-xs font-semibold text-[#071e27]">{account?.display_name || account?.name || "Admin"}</p>
              <p className="truncate text-[10px] text-[#3e6370]">Administrator</p>
            </div>
          </div>
          <button
            onClick={() => { onClose(); onOpenLogout(); }}
            className="h-[34px] min-h-[44px] w-full cursor-pointer rounded-md border-0 bg-white text-xs font-semibold text-[#142a34] transition-colors hover:bg-[#f3faff] min-[761px]:min-h-0"
          >
            <LogOut className="mr-2 inline h-4 w-4" />
            <span>Log out</span>
          </button>
        </div>
      </aside>
    </>
  );
}
