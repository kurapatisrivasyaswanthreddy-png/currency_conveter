import { useCallback, useEffect, useState } from "react";

import { api, isCancelled, type CountriesResponse } from "../lib/api";

interface State {
  data: CountriesResponse | null;
  error: string | null;
  loading: boolean;
}

/** Loads countries (with the currency used for conversion) from the backend, with a retry function. */
export function useCountries() {
  const [state, setState] = useState<State>({ data: null, error: null, loading: true });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setState((s) => ({ ...s, loading: true, error: null }));
    api
      .countries(controller.signal)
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
