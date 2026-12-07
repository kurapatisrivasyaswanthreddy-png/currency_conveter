/**
 * Calculation history, kept in this browser only (localStorage). Nothing is sent to a server.
 *
 * Each entry stores the inputs (so it can be reopened and recalculated with current data) and a
 * short summary of the result as it was then (with the rate date), so old results are never
 * presented as current ones.
 */
import { useSyncExternalStore } from "react";
import { useLocation } from "react-router-dom";

import type { CompareRequest, ImportDutyRequest, TotalCostRequest, VatCalculateRequest } from "./api";

const KEY = "globetax.history.v1";
const MAX_ENTRIES = 100;
const EVENT = "globetax-history";

interface Base {
  id: string;
  /** ISO time the calculation was made */
  at: string;
  title: string;
  summary: string;
  /** Extra lines (sources, rate date) shown under the summary */
  details: string[];
}

export type HistoryEntry =
  | (Base & { kind: "convert"; request: TotalCostRequest })
  | (Base & { kind: "tax"; request: VatCalculateRequest })
  | (Base & { kind: "duty"; request: ImportDutyRequest })
  | (Base & { kind: "compare"; request: CompareRequest });

export type HistoryKind = HistoryEntry["kind"];

/** Where each kind is reopened. */
export const KIND_PATH: Record<HistoryKind, string> = {
  convert: "/",
  tax: "/tax",
  duty: "/import-duty",
  compare: "/compare",
};

export const KIND_LABEL: Record<HistoryKind, string> = {
  convert: "Converter",
  tax: "VAT/GST",
  duty: "Import duty",
  compare: "Compare",
};

let cache: HistoryEntry[] | null = null;

function read(): HistoryEntry[] {
  if (cache) return cache;
  try {
    const parsed = JSON.parse(localStorage.getItem(KEY) ?? "[]");
    cache = Array.isArray(parsed) ? (parsed as HistoryEntry[]) : [];
  } catch {
    cache = []; // unreadable or blocked storage: start empty
  }
  return cache;
}

function write(entries: HistoryEntry[]) {
  cache = entries;
  try {
    localStorage.setItem(KEY, JSON.stringify(entries));
  } catch {
    /* storage full or disabled: the list still works until the page is reloaded */
  }
  window.dispatchEvent(new Event(EVENT));
}

type NewEntry = HistoryEntry extends infer E ? (E extends HistoryEntry ? Omit<E, "id" | "at"> : never) : never;

export function addHistory(entry: NewEntry) {
  const full = {
    ...entry,
    id: crypto.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`,
    at: new Date().toISOString(),
  } as HistoryEntry;
  write([full, ...read()].slice(0, MAX_ENTRIES));
}

export function removeHistory(id: string) {
  write(read().filter((e) => e.id !== id));
}

export function clearHistory() {
  write([]);
}

function subscribe(onChange: () => void) {
  const onStorage = (e: StorageEvent) => {
    if (e.key === KEY) {
      cache = null; // changed in another tab
      onChange();
    }
  };
  window.addEventListener(EVENT, onChange);
  window.addEventListener("storage", onStorage);
  return () => {
    window.removeEventListener(EVENT, onChange);
    window.removeEventListener("storage", onStorage);
  };
}

export function useHistory(): HistoryEntry[] {
  return useSyncExternalStore(subscribe, read, () => []);
}

export const HISTORY_LIMIT = MAX_ENTRIES;

/** State passed by the History page's "Open" button. */
export interface RestoreState<T> {
  restore: T;
  at: string;
}

/** The saved inputs a page was opened with from History (read once, when the page mounts). */
export function useRestored<T>(): RestoreState<T> | null {
  const state = useLocation().state as Partial<RestoreState<T>> | null;
  return state?.restore ? (state as RestoreState<T>) : null;
}
