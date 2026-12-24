export type Settled<R> = { ok: true; value: R } | { ok: false; error: unknown };

/**
 * Yields each item's load result in order, starting each load at most `ahead`
 * items before it is used, so the next fetch overlaps the caller's work on the
 * current one without holding every file at once. A failed load is yielded,
 * never thrown, so one bad stem does not stop the rest.
 */
export async function* fetchAhead<T, R>(
  items: readonly T[],
  load: (item: T) => Promise<R>,
  ahead: number
): AsyncGenerator<{ item: T; result: Settled<R> }> {
  const settle = (item: T): Promise<Settled<R>> =>
    load(item).then(
      (value): Settled<R> => ({ ok: true, value }),
      (error: unknown): Settled<R> => ({ ok: false, error })
    );
  const pending: Promise<Settled<R>>[] = [];
  let next = 0;
  for (let i = 0; i < items.length; i++) {
    while (next < items.length && next <= i + ahead) pending.push(settle(items[next++]!));
    yield { item: items[i]!, result: await pending.shift()! };
  }
}
