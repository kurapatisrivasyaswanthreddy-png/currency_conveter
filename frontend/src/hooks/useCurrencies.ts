import { useCallback, useEffect, useState } from "react";

import { api, isCancelled, type CurrenciesResponse } from "../lib/api";

interface State {
  data: CurrenciesResponse | null;
  error: string | null;
  loading: boolean;
}

/** Loads the list of supported currencies from the backend (once), with a retry function. */
export function useCurrencies() {
  const [state, setState] = useState<State>({ data: null, error: null, loading: true });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setState((s) => ({ ...s, loading: true, error: null }));
    api
      .currencies(controller.signal)
      .then((data) => setState({ data, error: null, loading: false }))
      .catch((err: unknown) => {
        if (isCancelled(err)) return;
        setState({ data: null, error: (err as Error).message, loading: false });
      });
    return () => controller.abort();
  }, [attempt]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  return { ...state, retry };
}
