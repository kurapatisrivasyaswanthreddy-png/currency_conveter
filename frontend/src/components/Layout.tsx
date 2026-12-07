import { ArrowLeftRight, BarChart3, Calculator, Globe2, History, Package, Scale, ShieldCheck } from "lucide-react";
import type { ComponentType, SVGProps } from "react";
import { NavLink, Outlet } from "react-router-dom";

interface NavItem {
  label: string;
  to?: string;
  phase?: number;
  icon: ComponentType<SVGProps<SVGSVGElement>>;
}

// Modules that are not built yet are shown as disabled with their roadmap phase.
const NAV: NavItem[] = [
  { label: "Converter", to: "/", icon: ArrowLeftRight },
  { label: "Analytics", to: "/analytics", icon: BarChart3 },
  { label: "Countries", to: "/countries", icon: Globe2 },
  { label: "Tax", to: "/tax", icon: Calculator },
  { label: "Import duty", to: "/import-duty", icon: Package },
  { label: "Compare", to: "/compare", icon: Scale },
  { label: "Transparency", to: "/transparency", icon: ShieldCheck },
  { label: "History", to: "/history", icon: History },
];

export function Layout() {
  return (
    <div className="flex min-h-screen flex-col">
      <header className="bg-navy-900 text-white">
        <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-4 sm:px-6 lg:flex-row lg:items-center lg:justify-between">
          <NavLink to="/" className="flex items-center gap-2.5 self-start rounded-lg">
            <span className="grid size-9 place-items-center rounded-lg bg-white/10 ring-1 ring-white/15">
              <Globe2 className="size-5 text-teal-300" aria-hidden />
            </span>
            <span>
              <span className="block text-lg leading-tight font-semibold tracking-tight">GlobeTax</span>
              <span className="block text-xs text-slate-300">Explainable cross-border cost intelligence</span>
            </span>
          </NavLink>

          <nav aria-label="Main" className="-mx-1 overflow-x-auto [scrollbar-width:none]">
            <ul className="flex gap-1 px-1 text-sm">
              {NAV.map(({ label, to, phase, icon: Icon }) => (
                <li key={label}>
                  {to ? (
                    <NavLink
                      to={to}
                      end
                      className={({ isActive }) =>
                        `flex items-center gap-1.5 rounded-lg px-3 py-2 whitespace-nowrap transition-colors ${
                          isActive ? "bg-white/12 text-white" : "text-slate-300 hover:bg-white/8 hover:text-white"
                        }`
                      }
                    >
                      <Icon className="size-4" aria-hidden />
                      {label}
                    </NavLink>
                  ) : (
                    <span
                      aria-disabled="true"
                      title={`Planned for Phase ${phase}`}
                      className="flex cursor-not-allowed items-center gap-1.5 rounded-lg px-3 py-2 whitespace-nowrap text-slate-500"
                    >
                      <Icon className="size-4" aria-hidden />
                      {label}
                      <span className="rounded bg-white/8 px-1.5 py-0.5 text-[10px] font-medium text-slate-400">P{phase}</span>
                    </span>
                  )}
                </li>
              ))}
            </ul>
          </nav>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6">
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
