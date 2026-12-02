const listeners = new Set<() => void>();

export function subscribeLogout(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function notifyLogout() {
  for (const listener of listeners) listener();
}
