import { useState } from "react";
import { Outlet } from "react-router-dom";
import Sidebar from "./Sidebar";
import ChangePasswordModal from "../modals/ChangePasswordModal";
import LogoutModal from "../modals/LogoutModal";
import { useAuth } from "../../context/AuthContext";
import { CalendarDays, Menu } from "lucide-react";

const today = () => new Intl.DateTimeFormat("en-US", {
  timeZone: "Asia/Manila", month: "long", day: "numeric", year: "numeric",
}).format(new Date());

export default function AdminLayout() {
  const [isLogoutModalOpen, setIsLogoutModalOpen] = useState(false);
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const { account, mustChangePassword, setMustChangePassword, logout } = useAuth();
  const roleLabel = account?.role
    ? account.role.toLowerCase().replaceAll("_", " ").replace(/\b\w/g, (character) => character.toUpperCase())
    : "Admin";

  return (
    <div className="box-border flex h-screen gap-2.5 overflow-hidden bg-[#A9E4FF] p-2.5 text-[#18364a] max-[760px]:h-dvh max-[760px]:gap-0 max-[760px]:p-0">
      <Sidebar
        isOpen={isMenuOpen}
        onClose={() => setIsMenuOpen(false)}
        onOpenLogout={() => setIsLogoutModalOpen(true)}
      />
      <main className="flex h-full min-h-0 min-w-0 flex-1 flex-col gap-1 rounded-lg bg-[#A9E4FF]">
        <header className="flex min-h-[47px] shrink-0 items-center justify-between rounded-lg border-b border-[#b3d7e6] bg-[#f3faff] px-3 max-[760px]:rounded-none max-[760px]:px-2">
          <div className="flex min-w-0 items-center gap-2">
            <button type="button" onClick={() => setIsMenuOpen(true)} aria-label="Open navigation menu" aria-expanded={isMenuOpen} className="hidden h-11 w-11 shrink-0 items-center justify-center rounded-md text-[#173b4e] hover:bg-[#e3f5fc] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#168dff] max-[760px]:inline-flex">
              <Menu size={22} />
            </button>
            <strong className="truncate text-[13px] font-semibold">{roleLabel}</strong>
          </div>
          <span className="inline-flex items-center gap-[5px] rounded-[7px] bg-[#a6e3fa] px-[10px] py-[5px] text-[11px] text-[#183b4c]"><CalendarDays size={14} />{today()}</span>
        </header>
        <section className="box-border flex min-h-0 flex-1 flex-col overflow-hidden rounded-lg bg-[#f5fbff] p-[15px] max-[760px]:rounded-none max-[760px]:p-3">
          <Outlet />
        </section>
      </main>

      <ChangePasswordModal
        isOpen={mustChangePassword}
        isRequired
        onClose={() => {}}
        onSuccess={() => setMustChangePassword(false)}
      />

      <LogoutModal
        isOpen={isLogoutModalOpen}
        onClose={() => setIsLogoutModalOpen(false)}
        onConfirm={logout}
      />
    </div>
  );
}
