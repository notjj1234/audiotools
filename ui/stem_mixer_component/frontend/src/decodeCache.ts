/**
 * Decoded stems kept in the top window, so a remounted mixer iframe (switching
 * mixes, a Home round trip) skips fetching and decoding (~2 s for six stems).
 * Everything stored is created in the top window's realm: keeping an object made
 * in this iframe would keep the whole dead iframe alive in memory.
 */
type Host = {
  Map: MapConstructor;
  OfflineAudioContext: typeof OfflineAudioContext;
  __attDecodedStems?: Map<string, AudioBuffer>;
};

export interface DecodeCache {
  get(url: string): AudioBuffer | undefined;
  /** Decode in the top window's realm and keep the result. */
  decode(url: string, data: ArrayBuffer, sampleRate: number): Promise<AudioBuffer>;
  /** Drop the least recently used stems until the budget fits; `keepUrls` always stay. */
  trim(keepUrls: readonly string[]): void;
}

/** The Streamlit page hosting this iframe; null when standalone or cross-origin. */
export function topWindowHost(): Host | null {
  try {
    const top = window.top;
    if (!top || top === window) return null;
    void top.document; // throws for a cross-origin parent
    return top as unknown as Host;
  } catch {
    return null;
  }
}

const bufferBytes = (buf: AudioBuffer): number => buf.length * buf.numberOfChannels * 4;

export function openDecodeCache(host: Host | null, budgetMb: number): DecodeCache | null {
  if (!host || !(budgetMb > 0)) return null;
  const store = (host.__attDecodedStems ??= new host.Map<string, AudioBuffer>());
  const budget = budgetMb * 1024 * 1024;
  return {
    get(url) {
      const buf = store.get(url);
      if (buf) {
        store.delete(url);
        store.set(url, buf);
      }
      return buf;
    },
    async decode(url, data, sampleRate) {
      const buf = await new host.OfflineAudioContext(2, 1, sampleRate).decodeAudioData(data);
      store.set(url, buf);
      return buf;
    },
    trim(keepUrls) {
      let total = 0;
      for (const buf of store.values()) total += bufferBytes(buf);
      for (const [url, buf] of store) {
        if (total <= budget) break;
        if (keepUrls.includes(url)) continue;
        store.delete(url);
        total -= bufferBytes(buf);
      }
    },
  };
}
