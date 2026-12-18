import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import { useToast } from "../components/ui";

/**
 * Loads `path` (with query `params`) and reloads whenever they change.
 * Returns { data, error, loading, reload, refresh, setData }.
 * `refresh` reloads quietly (no spinner) for live updates.
 */
export function useApi(path, params, { enabled = true } = {}) {
  const key = enabled && path ? `${path}?${JSON.stringify(params ?? {})}` : null;
  const [state, setState] = useState({ data: undefined, error: null, loading: Boolean(key) });
  const latest = useRef(0);
  const paramsRef = useRef(params);
  paramsRef.current = params;

  const load = useCallback(
    async ({ quiet = false } = {}) => {
      if (!key) return undefined;
      const id = ++latest.current;
      if (!quiet) setState((s) => ({ ...s, loading: true, error: null }));
      try {
        const data = await api.get(path, paramsRef.current);
        if (id === latest.current) setState({ data, error: null, loading: false });
        return data;
      } catch (error) {
        if (id === latest.current) setState((s) => ({ ...s, error, loading: false }));
        return undefined;
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [key],
  );

  useEffect(() => {
    load();
  }, [load]);

  const setData = useCallback((next) => {
    setState((s) => ({ ...s, data: typeof next === "function" ? next(s.data) : next }));
  }, []);

  return { ...state, reload: load, refresh: () => load({ quiet: true }), setData };
}

/**
 * Wraps a write: shows a busy state, a toast on success, and the server's
 * message on failure. Returns [run, busyKey].
 *   const [run, busy] = useAction();
 *   run(() => api.post(...), { success: "Booking approved", key: id })
 */
export function useAction() {
  const toast = useToast();
  const [busy, setBusy] = useState(null);
  const run = useCallback(
    async (fn, { success, key = true, quietError = false } = {}) => {
      setBusy(key);
      try {
        const result = await fn();
        if (success) toast.success(typeof success === "function" ? success(result) : success);
        return { ok: true, result };
      } catch (error) {
        if (!quietError) toast.error(error?.message || String(error));
        return { ok: false, error };
      } finally {
        setBusy(null);
      }
    },
    [toast],
  );
  return [run, busy];
}
