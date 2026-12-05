import { Check, ChevronDown, Search } from "lucide-react";
import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from "react";

import type { Currency } from "../lib/api";

interface Props {
  label: string;
  value: string;
  currencies: Currency[];
  onChange: (code: string) => void;
  disabled?: boolean;
}

/**
 * Searchable currency picker.
 * Keyboard: Enter/Space/↓ opens, type to filter, ↑/↓ to move, Enter to pick, Esc to close.
 */
export function CurrencySelect({ label, value, currencies, onChange, disabled }: Props) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const rootRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLUListElement>(null);

  const selected = currencies.find((c) => c.code === value);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return currencies;
    return currencies
      .filter((c) => c.code.toLowerCase().includes(q) || c.name.toLowerCase().includes(q))
      .sort((a, b) => Number(!a.code.toLowerCase().startsWith(q)) - Number(!b.code.toLowerCase().startsWith(q)));
  }, [currencies, query]);

  // When opening, highlight the current selection and focus the search box.
  useEffect(() => {
    if (!open) return;
    setQuery("");
    const index = currencies.findIndex((c) => c.code === value);
    setActive(index >= 0 ? index : 0);
    requestAnimationFrame(() => searchRef.current?.focus());
  }, [open, currencies, value]);

  // Close when clicking outside.
  useEffect(() => {
    if (!open) return;
    const onPointerDown = (e: PointerEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [open]);

  // Keep the highlighted option visible.
  useEffect(() => {
    if (!open) return;
    listRef.current
      ?.querySelector<HTMLElement>(`[data-index="${active}"]`)
      ?.scrollIntoView({ block: "nearest" });
  }, [active, open]);

  const choose = (code: string) => {
    onChange(code);
    setOpen(false);
    buttonRef.current?.focus();
  };

  const onSearchKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActive((i) => Math.min(i + 1, filtered.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((i) => Math.max(i - 1, 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      const item = filtered[active];
      if (item) choose(item.code);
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
        aria-label={`${label} currency: ${selected ? `${selected.code}, ${selected.name}` : "none selected"}`}
        onClick={() => setOpen((o) => !o)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") {
            e.preventDefault();
            setOpen(true);
          }
        }}
        className="input flex items-center gap-3 text-left"
      >
        <span className="inline-flex h-7 min-w-12 items-center justify-center rounded-md bg-navy-900 px-2 font-mono text-xs font-semibold tracking-wide text-white">
          {value || "..."}
        </span>
        <span className="min-w-0 flex-1 truncate text-slate-700">
          {selected?.name ?? (currencies.length === 0 ? "Currency list unavailable" : "Select currency")}
        </span>
        <ChevronDown className={`size-4 shrink-0 text-slate-500 transition-transform ${open ? "rotate-180" : ""}`} aria-hidden />
      </button>

      {open && (
        <div className="absolute z-30 mt-2 w-full min-w-72 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-lg">
          <div className="relative border-b border-slate-100 p-2">
            <Search className="pointer-events-none absolute top-1/2 left-5 size-4 -translate-y-1/2 text-slate-400" aria-hidden />
            <input
              ref={searchRef}
              type="text"
              role="combobox"
              aria-label={`Search ${label.toLowerCase()} currencies`}
              aria-controls={listboxId}
              aria-expanded="true"
              aria-autocomplete="list"
              aria-activedescendant={activeOption ? `${id}-opt-${activeOption.code}` : undefined}
              placeholder="Search code or name…"
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setActive(0);
              }}
              onKeyDown={onSearchKeyDown}
              className="h-10 w-full rounded-lg bg-slate-50 pr-3 pl-9 text-sm outline-none focus:ring-2 focus:ring-blue-600/30"
            />
          </div>
          <ul ref={listRef} id={listboxId} role="listbox" aria-label={label} className="max-h-72 overflow-y-auto py-1">
            {filtered.length === 0 && <li className="px-4 py-3 text-sm text-slate-500">No currency matches “{query}”.</li>}
            {filtered.map((c, i) => {
              const isSelected = c.code === value;
              return (
                <li
                  key={c.code}
                  id={`${id}-opt-${c.code}`}
                  data-index={i}
                  role="option"
                  aria-selected={isSelected}
                  onPointerEnter={() => setActive(i)}
                  onClick={() => choose(c.code)}
                  className={`flex cursor-pointer items-center gap-3 px-3 py-2 text-sm ${
                    i === active ? "bg-blue-50" : ""
                  }`}
                >
                  <span className="w-10 font-mono text-xs font-semibold text-navy-800">{c.code}</span>
                  <span className="flex-1 truncate text-slate-700">{c.name}</span>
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
