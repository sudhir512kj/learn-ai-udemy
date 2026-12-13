import { useState, useEffect, useRef } from "react";

export function useLocalStorage<T>(key: string, initial: T): [T, (val: T | ((prev: T) => T)) => void] {
  const [state, setState] = useState<T>(() => {
    try {
      const raw = localStorage.getItem(key);
      return raw ? (JSON.parse(raw) as T) : initial;
    } catch {
      return initial;
    }
  });

  const stateRef = useRef(state);
  stateRef.current = state;

  useEffect(() => {
    try {
      localStorage.setItem(key, JSON.stringify(stateRef.current));
    } catch {
      // quota exceeded or private browsing — fail silently
    }
  }, [key, state]);

  return [state, setState];
}
