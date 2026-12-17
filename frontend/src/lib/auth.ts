import { useSyncExternalStore } from "react";

// The admin JWT lives in sessionStorage: it survives reloads but not closing the tab.
const KEY = "admin-token";
const listeners = new Set<() => void>();

function read(): string | null {
  try {
    return sessionStorage.getItem(KEY);
  } catch {
    return null;
  }
}

let token = read();

export function getToken(): string | null {
  return token;
}

export function setToken(value: string) {
  token = value;
  try {
    sessionStorage.setItem(KEY, value);
  } catch {
    /* private mode: keep it in memory */
  }
  listeners.forEach((l) => l());
}

export function clearToken() {
  if (token === null) return;
  token = null;
  try {
    sessionStorage.removeItem(KEY);
  } catch {
    /* ignore */
  }
  listeners.forEach((l) => l());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useToken(): string | null {
  return useSyncExternalStore(subscribe, getToken, () => null);
}
