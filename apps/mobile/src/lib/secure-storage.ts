type Store = {
  getItemAsync(key: string): Promise<string | null>;
  setItemAsync(key: string, value: string): Promise<void>;
  deleteItemAsync(key: string): Promise<void>;
};
type Manifest = { generation: string; count: number };

export function createSecureStorage(store: Store) {
  let pending: Promise<unknown> = Promise.resolve();
  const serial = <T>(task: () => Promise<T>): Promise<T> => {
    const result = pending.then(task, task);
    pending = result.catch(() => undefined);
    return result;
  };
  const keyFor = (key: string) =>
    "prayerpath_" +
    Array.from(key)
      .map((char) => char.codePointAt(0)!.toString(16))
      .join("_");
  async function manifest(key: string): Promise<Manifest | null> {
    const raw = await store.getItemAsync(key);
    if (!raw) return null;
    const value = JSON.parse(raw) as Manifest;
    if (
      !/^[a-z0-9]+$/.test(value.generation) ||
      !Number.isInteger(value.count) ||
      value.count < 0 ||
      value.count > 100
    )
      throw new Error("Invalid secure session storage.");
    return value;
  }
  async function cleanup(key: string, value: Manifest | null) {
    if (!value) return;
    await Promise.all(
      Array.from({ length: value.count }, (_, index) =>
        store.deleteItemAsync(`${key}_${value.generation}_${index}`),
      ),
    );
  }
  return {
    getItem: (key: string) =>
      serial(async () => {
        const base = keyFor(key),
          current = await manifest(base);
        if (!current) return null;
        const parts = await Promise.all(
          Array.from({ length: current.count }, (_, index) =>
            store.getItemAsync(`${base}_${current.generation}_${index}`),
          ),
        );
        return parts.some((part) => part === null) ? null : parts.join("");
      }),
    setItem: (key: string, value: string) =>
      serial(async () => {
        const base = keyFor(key),
          old = await manifest(base);
        const characters = Array.from(value);
        const next = {
          generation:
            Date.now().toString(36) + Math.random().toString(36).slice(2),
          count: Math.ceil(characters.length / 400),
        };
        if (next.count > 100)
          throw new Error("Session is too large for secure storage.");
        try {
          // Unicode code points avoid splitting surrogate pairs. Each item is <= 1600 UTF-8 bytes.
          for (let i = 0; i < next.count; i++)
            await store.setItemAsync(
              `${base}_${next.generation}_${i}`,
              characters.slice(i * 400, (i + 1) * 400).join(""),
            );
          await store.setItemAsync(base, JSON.stringify(next));
        } catch (error) {
          await cleanup(base, next).catch(() => undefined);
          throw error;
        }
        await cleanup(base, old).catch(() => undefined);
      }),
    removeItem: (key: string) =>
      serial(async () => {
        const base = keyFor(key),
          old = await manifest(base);
        // Removing the manifest first makes the session unreadable even if chunk cleanup fails.
        await store.deleteItemAsync(base);
        await cleanup(base, old);
      }),
  };
}
