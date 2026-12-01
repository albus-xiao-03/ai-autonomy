/** Keep the engine's uint64 random seed exact across JSON and form boundaries. */
const maximumSeed = (1n << 64n) - 1n;

export function parseSeed(text: string): number | bigint {
  if (!/^[0-9]+$/.test(text)) {
    throw new Error('Random seed must be a whole number from 0 to 18446744073709551615.');
  }
  const seed = BigInt(text);
  if (seed > maximumSeed) {
    throw new Error('Random seed must be a whole number from 0 to 18446744073709551615.');
  }
  return seed <= BigInt(Number.MAX_SAFE_INTEGER) ? Number(seed) : seed;
}

export function parseSeedJSON(text: string) {
  return JSON.parse(text, (key, value, context?: { source: string }) => {
    if (key !== 'seed' || typeof value !== 'number') return value;
    if (context?.source !== undefined) return parseSeed(context.source);
    if (Number.isSafeInteger(value)) return parseSeed(String(value));
    throw new Error('This browser cannot preserve this random seed exactly. Use the supported browser.');
  });
}

export function stringifySeedJSON(value: unknown, space?: number): string {
  return JSON.stringify(value, (_key, item) => {
    if (typeof item !== 'bigint') return item;
    const rawJSON = (JSON as typeof JSON & { rawJSON?: (text: string) => unknown }).rawJSON;
    if (!rawJSON) {
      throw new Error('This browser cannot preserve this random seed exactly. Use the supported browser.');
    }
    return rawJSON(item.toString());
  }, space);
}
