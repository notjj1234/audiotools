/** Sample rate from a RIFF/WAVE header, or null when the bytes are not a usable WAV. */
export function wavSampleRate(buf: ArrayBuffer): number | null {
  if (buf.byteLength < 12) return null;
  const view = new DataView(buf);
  const tag = (at: number): string =>
    String.fromCharCode(
      view.getUint8(at),
      view.getUint8(at + 1),
      view.getUint8(at + 2),
      view.getUint8(at + 3)
    );
  if (tag(0) !== "RIFF" || tag(8) !== "WAVE") return null;
  let at = 12;
  while (at + 8 <= buf.byteLength) {
    const size = view.getUint32(at + 4, true);
    if (tag(at) === "fmt ") {
      if (at + 16 > buf.byteLength) return null;
      const rate = view.getUint32(at + 12, true);
      // AudioContext accepts 3000–768000 Hz; anything else is a broken header.
      return rate >= 8000 && rate <= 384000 ? rate : null;
    }
    at += 8 + size + (size % 2);
  }
  return null;
}

/**
 * Whether to run the context at the stems' rate. Chromium (Windows WebView2)
 * resamples slowly in decodeAudioData: 2.1–2.6 s → 0.9–1.3 s for six stems.
 * WebKit (macOS WKWebView) saves only ~0.18 s and then resamples for the whole
 * playback (+~0.8 pt CPU), so it keeps the device rate. Both rates play correctly.
 */
export function preferStemRate(userAgent: string): boolean {
  return /\bChrome\//.test(userAgent);
}

/**
 * AudioContext at the given rate (null = device rate). At the stems' rate,
 * decodeAudioData skips resampling each stem (devices often run at 48 kHz,
 * separated stems are 44.1 kHz) and the output stage resamples during playback
 * instead. Falls back to the device rate if the rate is refused.
 */
export function newAudioContext(sampleRate: number | null): AudioContext {
  if (sampleRate) {
    try {
      return new AudioContext({ sampleRate });
    } catch {
      /* rate refused by this engine; use the device rate */
    }
  }
  return new AudioContext();
}
