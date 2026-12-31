// Only the most recently started inventory request may publish data or errors.
export function createLatestRequest<T>() {
  let latest = 0;
  return async (fetchValue: () => Promise<T>, apply: (value: T) => void) => {
    const generation = ++latest;
    try {
      const value = await fetchValue();
      if (generation === latest) apply(value);
    } catch (error) {
      if (generation === latest) throw error;
    }
  };
}

export function existingSelection(selected: number, nets: readonly { id: number }[]) {
  return nets.some((net) => net.id === selected) ? selected : 0;
}
