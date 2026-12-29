"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, messageOf } from "@/lib/api";

/** Load data now and again every few seconds. Older data stays visible if loading fails. */
export function useData<T>(load: () => Promise<T>, secondsBetween: (data?: T) => number) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState<string>();
  const options = useRef({ load, secondsBetween });
  useEffect(() => {
    options.current = { load, secondsBetween };
  });
  const loaded = useRef<T>(undefined);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  // Answers can arrive out of order. Only the newest request counts.
  const newest = useRef(0);

  const refresh = useCallback(async () => {
    clearTimeout(timer.current);
    const own = ++newest.current;
    let result: T | undefined;
    let problem: unknown;
    // A tab nobody looks at does not need fresh data.
    if (!document.hidden || loaded.current === undefined) {
      try {
        result = await options.current.load();
      } catch (failure) {
        problem = failure;
      }
    }
    if (own !== newest.current) return;
    if (problem instanceof ApiError && problem.status === 401) {
      window.location.assign("/login");
      return;
    }
    if (problem) setError(messageOf(problem));
    if (result !== undefined) {
      loaded.current = result;
      setData(result);
      setError(undefined);
    }
    // Planned only now, so the pause fits what was just loaded.
    const seconds = options.current.secondsBetween(loaded.current);
    timer.current = setTimeout(refresh, seconds * 1000);
  }, []);

  useEffect(() => {
    refresh();
    // Catch up at once when someone comes back to the tab.
    const onVisible = () => {
      if (!document.hidden) refresh();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      document.removeEventListener("visibilitychange", onVisible);
      newest.current++;
      clearTimeout(timer.current);
    };
  }, [refresh]);

  return { data, error, refresh };
}
