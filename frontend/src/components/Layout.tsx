import { ArrowLeftRight, BarChart3, Calculator, Globe2, History, Menu, Package, Scale, ShieldCheck, X } from "lucide-react";
import { useEffect, useState, type ComponentType, type SVGProps } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";

interface NavItem {
  label: string;
  to: string;
  /** Browser-tab title for the page */
  title: string;
  icon: ComponentType<SVGProps<SVGSVGElement>>;
}

const NAV: NavItem[] = [
  { label: "Converter", to: "/", title: "Currency converter", icon: ArrowLeftRight },
  { label: "Analytics", to: "/analytics", title: "Exchange-rate analytics", icon: BarChart3 },
  { label: "Countries", to: "/countries", title: "Countries and tax rules", icon: Globe2 },
  { label: "Tax", to: "/tax", title: "VAT / GST calculator", icon: Calculator },
  { label: "Import duty", to: "/import-duty", title: "Import duty", icon: Package },
  { label: "Compare", to: "/compare", title: "Compare countries", icon: Scale },
  { label: "Transparency", to: "/transparency", title: "Data sources", icon: ShieldCheck },
  { label: "History", to: "/history", title: "History", icon: History },
];

export function Layout() {
  const { pathname } = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const current = NAV.find((n) => n.to === pathname);

  // Each page gets its own browser-tab title; the phone menu closes after choosing a page.
  useEffect(() => {
    document.title = `${current?.title ?? "Page not found"} · GlobeTax`;
    setMenuOpen(false);
    window.scrollTo(0, 0);
  }, [pathname, current]);

  return (
    <div className="flex min-h-screen flex-col">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded-lg focus:bg-white focus:px-3 focus:py-2 focus:text-sm focus:text-blue-800"
      >
        Skip to content
      </a>
      <header className="sticky top-0 z-40 bg-navy-900 md:static xl:sticky text-white shadow-sm">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 py-3 sm:px-6 xl:flex-row xl:items-center xl:justify-between xl:py-4">
          <div className="flex items-center justify-between gap-3">
            <NavLink to="/" className="flex items-center gap-2.5 rounded-lg">
              <span className="grid size-9 place-items-center rounded-lg bg-white/10 ring-1 ring-white/15">
                <Globe2 className="size-5 text-teal-300" aria-hidden />
              </span>
              <span>
                <span className="block text-lg leading-tight font-semibold tracking-tight">GlobeTax</span>
                <span className="block text-xs text-slate-300">Explainable cross-border cost intelligence</span>
              </span>
            </NavLink>

            {/* Phones: one button shows the current page and opens the full menu */}
            <button
              type="button"
              onClick={() => setMenuOpen((o) => !o)}
              aria-expanded={menuOpen}
              aria-controls="main-nav"
              className="flex h-11 items-center gap-2 rounded-lg bg-white/10 px-3 text-sm font-medium ring-1 ring-white/15 md:hidden"
            >
              {menuOpen ? <X className="size-5" aria-hidden /> : <Menu className="size-5" aria-hidden />}
              {current?.label ?? "Menu"}
            </button>
          </div>

          <nav id="main-nav" aria-label="Main" className={`${menuOpen ? "block" : "hidden"} md:block`}>
            <ul className="grid grid-cols-2 gap-1 pb-1 text-sm md:flex md:flex-wrap md:pb-0 xl:flex-nowrap">
              {NAV.map(({ label, to, icon: Icon }) => (
                <li key={to}>
                  <NavLink
                    to={to}
                    end
                    className={({ isActive }) =>
                      `flex h-11 items-center gap-1.5 rounded-lg px-3 whitespace-nowrap transition-colors md:h-9 xl:px-2.5 ${
                        isActive
                          ? "bg-white/15 font-medium text-white ring-1 ring-white/20"
                          : "text-slate-300 hover:bg-white/8 hover:text-white"
                      }`
                    }
                  >
                    <Icon className="size-4" aria-hidden />
                    {label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
        </div>
      </header>

      <main id="main" className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6">
        <Outlet />
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-col gap-1 px-4 py-5 text-xs text-slate-500 sm:px-6 md:flex-row md:justify-between">
          <p>
            Exchange-rate data:{" "}
            <a href="https://frankfurter.dev/" target="_blank" rel="noreferrer" className="font-medium text-blue-700 hover:underline">
              Frankfurter
            </a>{" "}
            (European Central Bank reference rates) and currency-api (market rates for other currencies).
          </p>
          <p>GlobeTax provides estimates for information only. It is not financial or tax advice.</p>
        </div>
      </footer>
    </div>
  );
}
