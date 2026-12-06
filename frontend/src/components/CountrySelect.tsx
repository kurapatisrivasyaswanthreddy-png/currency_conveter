import { Check, ChevronDown, Search } from "lucide-react";
import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from "react";

import type { Country } from "../lib/api";
import { Flag } from "./Flag";

interface Props {
  label: string;
  value: string; // ISO 3166-1 alpha-2
  countries: Country[];
  onChange: (code: string) => void;
  disabled?: boolean;
  /** Let the user pick countries without an exchange rate (To country: tax is applied unconverted). */
  allowWithoutRate?: boolean;
}

/** Small label showing whether GlobeTax has a verified destination-tax source for the country. */
function TaxBadge({ source }: { source: Country["tax_source"] }) {
  if (source === "eu_tedb" || source === "official_rule") {
    return (
      <span
        title="Tax rate verified from an official source"
        className="shrink-0 rounded bg-teal-50 px-1.5 text-[10px] font-medium text-teal-700 ring-1 ring-teal-200"
      >
        tax ✓
      </span>
    );
  }
  if (source === "reference") {
    return (
      <span
        title="Reference tax rate from PwC Worldwide Tax Summaries (not a government source)"
        className="shrink-0 rounded bg-sky-50 px-1.5 text-[10px] font-medium text-sky-700 ring-1 ring-sky-200"
      >
        tax ref
      </span>
    );
  }
  if (source === "no_national_tax") {
    return (
      <span
        title="No national VAT/GST (official source)"
        className="shrink-0 rounded bg-slate-100 px-1.5 text-[10px] text-slate-600"
      >
        no VAT
      </span>
    );
  }
  return null;
}

/**
 * Searchable country picker. Search by country name, country code or currency code.
 * Countries whose currency has no rate source are listed; they can be picked only with `allowWithoutRate`.
 * Keyboard: Enter/↓ opens, type to filter, ↑/↓ to move, Enter to pick, Esc to close.
 */
export function CountrySelect({ label, value, countries, onChange, disabled, allowWithoutRate }: Props) {
  const selectable = (c: Country) => c.rate_available || !!allowWithoutRate;
  const id = useId();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const rootRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLUListElement>(null);

  const selected = countries.find((c) => c.code === value);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return countries;
    const matches = countries.filter(
      (c) =>
        c.name.toLowerCase().includes(q) ||
        c.code.toLowerCase() === q ||
        c.currencies.some((cur) => cur.code.toLowerCase() === q || cur.name.toLowerCase().includes(q)),
    );
    // Names starting with the query first.
    return matches.sort(
      (a, b) => Number(!a.name.toLowerCase().startsWith(q)) - Number(!b.name.toLowerCase().startsWith(q)),
    );
  }, [countries, query]);

  const nextEnabled = (from: number, step: 1 | -1) => {
    for (let i = from + step; i >= 0 && i < filtered.length; i += step) {
      if (selectable(filtered[i])) return i;
    }
    return from;
  };

  useEffect(() => {
    if (!open) return;
    setQuery("");
    const index = countries.findIndex((c) => c.code === value);
    setActive(index >= 0 ? index : 0);
    // The search box exists once this effect runs, so focus it right away.
    searchRef.current?.focus();
  }, [open, countries, value]);

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (e: PointerEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [open]);

  useEffect(() => {
    if (!open) return;
    listRef.current?.querySelector<HTMLElement>(`[data-index="${active}"]`)?.scrollIntoView({ block: "nearest" });
  }, [active, open]);

  const choose = (country: Country) => {
    if (!selectable(country)) return;
    onChange(country.code);
    setOpen(false);
    buttonRef.current?.focus();
  };

  const onSearchKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActive((i) => nextEnabled(i, 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((i) => nextEnabled(i, -1));
    } else if (e.key === "Enter") {
      e.preventDefault();
      const item = filtered[active];
      if (item) choose(item);
    } else if (e.key === "Escape") {
      e.preventDefault();
      setOpen(false);
      buttonRef.current?.focus();
    } else if (e.key === "Tab") {
      setOpen(false);
    }
  };

  const listboxId = `${id}-listbox`;
  const activeOption = filtered[active];

  return (
    <div ref={rootRef} className="relative">
      <span className="field-label" aria-hidden>
        {label}
      </span>
      <button
        ref={buttonRef}
        type="button"
        disabled={disabled}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={`${label}: ${selected ? `${selected.name}, ${selected.rate_currency}` : "none selected"}`}
        onClick={() => setOpen((o) => !o)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") {
            e.preventDefault();
            setOpen(true);
          }
        }}
        className="input flex h-14 items-center gap-3 text-left"
      >
        {selected ? <Flag code={selected.code} className="h-5 w-7" /> : <span className="h-5 w-7 rounded-sm bg-slate-200" />}
        <span className="min-w-0 flex-1">
          <span className="block truncate font-medium text-slate-900">
            {selected?.name ?? (countries.length === 0 ? "Country list unavailable" : "Select country")}
          </span>
          {selected?.rate_currency && (
            <span className="flex items-center gap-1.5 truncate text-xs text-slate-500">
              {selected.rate_currency} · {selected.currencies.find((c) => c.code === selected.rate_currency)?.name}
              <TaxBadge source={selected.tax_source} />
            </span>
          )}
          {selected && !selected.rate_currency && (
            <span className="flex items-center gap-1.5 truncate text-xs text-slate-500">
              {selected.currencies.map((c) => c.code).join(", ")} · no exchange rate
              <TaxBadge source={selected.tax_source} />
            </span>
          )}
        </span>
        <ChevronDown className={`size-4 shrink-0 text-slate-500 transition-transform ${open ? "rotate-180" : ""}`} aria-hidden />
      </button>

      {open && (
        <div className="absolute z-30 mt-2 w-full min-w-72 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-lg">
          <div className="relative border-b border-slate-100 p-2">
            <Search className="pointer-events-none absolute top-1/2 left-5 size-4 -translate-y-1/2 text-slate-400" aria-hidden />
            <input
              ref={searchRef}
              autoFocus
              type="text"
              role="combobox"
              aria-label={`Search ${label.toLowerCase()}`}
              aria-controls={listboxId}
              aria-expanded="true"
              aria-autocomplete="list"
              aria-activedescendant={activeOption ? `${id}-opt-${activeOption.code}` : undefined}
              placeholder="Search country or currency…"
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setActive(0);
              }}
              onKeyDown={onSearchKeyDown}
              className="h-10 w-full rounded-lg bg-slate-50 pr-3 pl-9 text-sm outline-none focus:ring-2 focus:ring-blue-600/30"
            />
          </div>
          <ul ref={listRef} id={listboxId} role="listbox" aria-label={label} className="max-h-80 overflow-y-auto py-1">
            {filtered.length === 0 && <li className="px-4 py-3 text-sm text-slate-500">No country matches “{query}”.</li>}
            {filtered.map((c, i) => {
              const isSelected = c.code === value;
              const codes = c.currencies.map((x) => x.code).join(", ");
              return (
                <li
                  key={c.code}
                  id={`${id}-opt-${c.code}`}
                  data-index={i}
                  role="option"
                  aria-selected={isSelected}
                  aria-disabled={!selectable(c)}
                  title={c.note ?? undefined}
                  onPointerEnter={() => selectable(c) && setActive(i)}
                  onClick={() => choose(c)}
                  className={`flex items-center gap-3 px-3 py-2 text-sm ${
                    selectable(c) ? "cursor-pointer" : "cursor-not-allowed opacity-50"
                  } ${i === active && selectable(c) ? "bg-blue-50" : ""}`}
                >
                  <Flag code={c.code} />
                  <span className="min-w-0 flex-1 truncate text-slate-800">{c.name}</span>
                  <span className="font-mono text-xs text-slate-500">
                    {c.rate_available ? c.rate_currency : codes}
                  </span>
                  {(c.rate_available || allowWithoutRate) && <TaxBadge source={c.tax_source} />}
                  {!c.rate_available && <span className="rounded bg-slate-100 px-1.5 text-[10px] text-slate-500">no rate</span>}
                  {isSelected && <Check className="size-4 text-teal-600" aria-hidden />}
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}
