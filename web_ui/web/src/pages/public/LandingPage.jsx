import { useEffect, useMemo } from "react";
import { Link } from "react-router-dom";
import { ArrowDownToLine, BellRing, Clock3, MapPinned, Navigation } from "lucide-react";
import ormocDriverMark from "../../assets/ormoc-driver-mark.png";

function detectPlatform() {
  const userAgent = navigator.userAgent || "";
  const platform = navigator.platform || "";
  const isIOS = /iPhone|iPad|iPod/i.test(userAgent)
    || (platform === "MacIntel" && navigator.maxTouchPoints > 1);

  return isIOS ? "ios" : "android";
}

const featureCards = [
  {
    icon: MapPinned,
    title: "Live multicab map",
    description: "See active multicabs and their route direction on a live map.",
  },
  {
    icon: Clock3,
    title: "GPS-based arrival estimates",
    description: "Get an estimated arrival time using the vehicle’s location and route progress.",
  },
  {
    icon: BellRing,
    title: "Delay notices",
    description: "View updates when a driver pauses a trip and shares a delay notice.",
  },
];

export default function LandingPage() {
  const platform = useMemo(detectPlatform, []);
  const isIOS = platform === "ios";
  const installUrl = isIOS
    ? import.meta.env.VITE_IOS_INSTALL_URL
    : import.meta.env.VITE_ANDROID_INSTALL_URL;
  const installLabel = isIOS ? "Install on iOS" : "Install on Android";

  useEffect(() => {
    document.title = "Ormoc Transport App | Commuter Information";
  }, []);

  return (
    <main className="min-h-screen overflow-hidden bg-[#A9E4FF] text-[#18364A]">
      <header className="mx-auto flex w-full max-w-7xl items-center justify-between px-5 py-5 sm:px-8 lg:px-12">
        <Link to="/" className="flex items-center gap-3" aria-label="Ormoc Transport App home">
          <img className="h-12 w-12 object-contain" src={ormocDriverMark} alt="Ormoc Transport App logo" />
          <span className="text-base font-semibold leading-tight sm:text-lg">Ormoc Transport App</span>
        </Link>
        <Link to="/login" className="rounded-lg border border-[#7ebbd2] bg-white/60 px-4 py-2 text-sm font-semibold text-[#174354] transition hover:bg-white">
          Admin sign in
        </Link>
      </header>

      <section className="mx-auto grid w-full max-w-7xl gap-12 px-5 pb-16 pt-12 sm:px-8 sm:pt-20 lg:grid-cols-[1.1fr_.9fr] lg:items-center lg:px-12 lg:pb-24">
        <div>
          <p className="mb-4 inline-flex rounded-full border border-[#8bcde5] bg-white/50 px-3 py-1 text-xs font-semibold uppercase tracking-[.14em] text-[#0879ac]">
            For multicab commuters in Ormoc City
          </p>
          <h1 className="max-w-3xl text-4xl font-bold leading-[1.12] tracking-tight text-[#12394c] sm:text-5xl lg:text-[3.4rem]">
            Know where your ride is, before you head out.
          </h1>
          <p className="mt-6 max-w-2xl text-base leading-7 text-[#355969] sm:text-lg sm:leading-8">
            The Ormoc Transport App helps commuters view active multicabs, check route progress and estimated arrivals, and see driver-shared delay notices.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <a href="#install" className="inline-flex items-center gap-2 rounded-lg bg-[#0879ac] px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-[#05658f]">
              <ArrowDownToLine size={18} /> Get the app
            </a>
            <a href="#features" className="rounded-lg border border-[#7ebbd2] bg-white/50 px-5 py-3 text-sm font-semibold text-[#174354] transition hover:bg-white/80">
              Explore features
            </a>
          </div>
          <p className="mt-6 max-w-xl text-xs leading-5 text-[#527382]">
            {"Smart Public Transport Tracking and Commuter Information System with GPS-Based Predictive Arrival Estimation For Multicabs in Ormoc City"}
          </p>
        </div>

        <div className="relative mx-auto w-full max-w-md">
          <div className="absolute -inset-5 rounded-[2rem] bg-white/30 blur-2xl" />
          <div className="relative rounded-[2rem] border border-white/70 bg-white/65 p-6 shadow-[0_24px_70px_rgba(16,69,91,.14)] backdrop-blur sm:p-8">
            <div className="flex items-center gap-4 border-b border-[#c9e2ec] pb-5">
              <img className="h-16 w-16 object-contain" src={ormocDriverMark} alt="" />
              <div>
                <p className="text-xs font-semibold uppercase tracking-[.12em] text-[#1685ad]">Ormoc City</p>
                <h2 className="mt-1 text-xl font-bold text-[#173b4e]">Your ride, in view.</h2>
              </div>
            </div>
            <div className="mt-6 space-y-4">
              {featureCards.map(({ icon: Icon, title, description }) => (
                <div key={title} className="flex gap-3 rounded-xl bg-white/80 p-4">
                  <span className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-[#dff5ff] text-[#0879ac]"><Icon size={20} /></span>
                  <div>
                    <h3 className="text-sm font-semibold text-[#173b4e]">{title}</h3>
                    <p className="mt-1 text-xs leading-5 text-[#54717e]">{description}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section id="features" className="border-y border-[#91cfe4] bg-white/35 px-5 py-14 sm:px-8 lg:px-12">
        <div className="mx-auto max-w-7xl">
          <p className="text-xs font-semibold uppercase tracking-[.14em] text-[#0879ac]">Designed for daily trips</p>
          <h2 className="mt-2 text-2xl font-bold text-[#173b4e] sm:text-3xl">A clearer commute around Ormoc</h2>
          <div className="mt-7 grid gap-4 md:grid-cols-3">
            {featureCards.map(({ icon: Icon, title, description }) => (
              <article key={title} className="rounded-xl border border-[#c3dfeb] bg-[#f5fbff] p-5">
                <Icon className="text-[#0879ac]" size={22} />
                <h3 className="mt-3 font-semibold text-[#173b4e]">{title}</h3>
                <p className="mt-2 text-sm leading-6 text-[#54717e]">{description}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section id="install" className="px-5 py-16 sm:px-8 lg:px-12">
        <div className="mx-auto max-w-3xl rounded-2xl border border-[#b9ddea] bg-[#f5fbff] p-6 text-center shadow-[0_14px_45px_rgba(16,69,91,.1)] sm:p-10">
          <span className="mx-auto grid h-12 w-12 place-items-center rounded-xl bg-[#dff5ff] text-[#0879ac]"><Navigation size={23} /></span>
          <p className="mt-4 text-xs font-semibold uppercase tracking-[.14em] text-[#0879ac]">Commuter app</p>
          <h2 className="mt-2 text-2xl font-bold text-[#173b4e] sm:text-3xl">Install the app on your device</h2>
          <p className="mx-auto mt-3 max-w-xl text-sm leading-6 text-[#54717e]">
            {isIOS ? "We detected an iPhone or iPad." : "We detected an Android device or desktop browser."} Use the matching installer link below.
          </p>
          {installUrl ? (
            <a href={installUrl} className="mt-6 inline-flex min-h-12 items-center justify-center gap-2 rounded-lg bg-[#0879ac] px-6 py-3 text-sm font-semibold text-white transition hover:bg-[#05658f]" target="_blank" rel="noreferrer">
              <ArrowDownToLine size={18} /> {installLabel}
            </a>
          ) : (
            <button type="button" disabled className="mt-6 inline-flex min-h-12 cursor-not-allowed items-center justify-center gap-2 rounded-lg bg-[#8aaeba] px-6 py-3 text-sm font-semibold text-white opacity-80">
              <ArrowDownToLine size={18} /> {installLabel} — link coming soon
            </button>
          )}
          <p className="mt-5 text-xs leading-5 text-[#6a7f89]">
            This is an unofficial build for testing and is not available on the Apple App Store or Google Play Store.
          </p>
        </div>
      </section>

      <footer className="border-t border-[#91cfe4] px-5 py-6 text-center text-xs text-[#527382] sm:px-8">
        © {new Date().getFullYear()} Ormoc Transport App · ARTFusion
      </footer>
    </main>
  );
}
