/**
 * Unified persistent player bar pinned to the bottom of the app window while
 * the mixer is open: Restart, -5s, Play/Pause (primary amber), +5s, title,
 * time, and seek.
 *
 * The mixer iframe is as tall as its content, so nothing inside it can stay on
 * screen while the page scrolls. Living in the host page as a fixed element
 * gives one calm transport everywhere without duplicate top or video players.
 */

const BAR_ID = "att-mini-player";

/** Controls that type a space or press themselves with it. */
const SPACE_HAS_A_MEANING =
  'input, textarea, select, button, a, summary, [contenteditable="true"], [role="button"], ' +
  '[role="tab"], [role="option"], [role="radio"], [role="checkbox"], [role="switch"], [role="slider"]';

const STYLE = `
#${BAR_ID} {
  position: fixed; bottom: 16px; z-index: 80; box-sizing: border-box;
  display: grid; grid-template-columns: auto minmax(0, 14rem) auto minmax(6rem, 1fr) auto;
  align-items: center; gap: 12px; padding: 8px 16px 8px 10px;
  border: 1px solid var(--color-border-subtle, rgba(168, 184, 204, 0.28)); border-radius: 10px;
  background: var(--color-bg-raised, #2A4467); color: var(--color-text-primary, #F4F7FB);
  box-shadow: 0 8px 24px rgba(10, 16, 32, 0.45);
  font: 500 0.875rem/1.2 "Satoshi", system-ui, sans-serif;
  opacity: 0; transform: translateY(8px); visibility: hidden;
  transition: opacity 200ms cubic-bezier(0.25, 1, 0.5, 1), transform 200ms cubic-bezier(0.25, 1, 0.5, 1), visibility 0s 200ms;
}
#${BAR_ID}[data-show="1"] { opacity: 1; transform: none; visibility: visible; transition-delay: 0s; }
#${BAR_ID} .transport { display: flex; align-items: center; gap: 4px; }
#${BAR_ID} button {
  display: grid; place-items: center; width: 38px; height: 38px; padding: 0; border: 0; border-radius: 50%;
  cursor: pointer; background: transparent; color: var(--color-text-primary, #F4F7FB);
  transition: background 120ms cubic-bezier(0.25, 1, 0.5, 1), transform 120ms cubic-bezier(0.25, 1, 0.5, 1);
}
#${BAR_ID} button svg { width: 26px; height: 26px; display: block; }
#${BAR_ID} button:hover { background: rgba(244, 247, 251, 0.14); }
#${BAR_ID} button.play {
  width: 42px; height: 42px; margin-inline: 2px;
  background: var(--color-accent-primary, #F6AD49); color: #192542;
}
#${BAR_ID} button.play svg { width: 28px; height: 28px; }
#${BAR_ID} button.play:hover { background: var(--color-accent-primary-hover, #FFAB0F); }
#${BAR_ID} button:disabled, #${BAR_ID} button:disabled:hover { opacity: 0.45; cursor: default; background: transparent; }
#${BAR_ID} :is(button, input):focus-visible { outline: 2px solid var(--color-accent-primary, #F6AD49); outline-offset: 2px; }
#${BAR_ID} .name { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#${BAR_ID} .time { color: var(--color-text-muted, #B7C3D4); font-variant-numeric: tabular-nums; }
#${BAR_ID} input {
  -webkit-appearance: none; appearance: none; width: 100%; height: 20px; margin: 0; cursor: pointer;
  background: linear-gradient(var(--color-accent-primary, #F6AD49) 0 0) 0 50% / var(--played, 0%) 6px no-repeat,
    linear-gradient(var(--color-border-subtle, rgba(168, 184, 204, 0.28)) 0 0) 0 50% / 100% 6px no-repeat;
  border-radius: 3px;
}
#${BAR_ID} input::-webkit-slider-runnable-track { height: 20px; background: transparent; }
#${BAR_ID} input::-webkit-slider-thumb {
  -webkit-appearance: none; width: 14px; height: 14px; margin-top: 3px; border: 0; border-radius: 50%;
  background: var(--color-text-primary, #F4F7FB);
}
/* Leaving the song removes the mixer; never leave its bar behind. */
body:not(:has(iframe[src*="stem_mixer"])) #${BAR_ID} { display: none; }
/* The floating job cards sit in the same corner. */
body:has(#${BAR_ID}[data-show="1"]) :is(.st-key-isolate_status_strip, .st-key-isolate_queue_float) { bottom: 88px !important; }
@media (max-width: 800px) {
  #${BAR_ID} { grid-template-columns: auto auto minmax(4rem, 1fr) auto; }
  #${BAR_ID} .name { display: none; }
}
@media (prefers-reduced-motion: reduce) { #${BAR_ID}, #${BAR_ID} button { transition: none; } }
`;

export interface MiniPlayer {
  /** Reveal and pin the unified bottom player bar. */
  show(): void;
  setPlaying(playing: boolean): void;
  setTitle(title: string): void;
  setTime(t: number, dur: number): void;
}

export interface MiniPlayerActions {
  toggle(): void;
  restart(): void;
  seek(seconds: number): void;
  /** Move playback by this many seconds. Negative goes back. */
  skip(seconds: number): void;
  formatTime(seconds: number): string;
}

export const ICON_PLAY =
  '<svg viewBox="0 0 36 36" aria-hidden="true"><path fill="currentColor" d="M13.6 8.4v19.2L26.4 18z"/></svg>';
export const ICON_PAUSE =
  '<svg viewBox="0 0 36 36" aria-hidden="true"><path fill="currentColor" d="M11.2 8.6h4.4v18.8h-4.4zm9.2 0h4.4v18.8h-4.4z"/></svg>';
export const ICON_BACK =
  '<svg viewBox="0 0 36 36" aria-hidden="true"><path d="M10.91,10.12 A10.6,10.6 0 1 0 19.84,7.56" fill="none" stroke="currentColor" stroke-width="2.05" stroke-linecap="round"/><path d="M15.31,6.76 L20.49,5.04 L19.59,10.16 Z" fill="currentColor"/><text x="18" y="18.7" text-anchor="middle" dominant-baseline="central" font-size="11" font-weight="700" fill="currentColor" font-family="Satoshi, system-ui, sans-serif">5</text></svg>';
export const ICON_FORWARD =
  '<svg viewBox="0 0 36 36" aria-hidden="true"><path d="M25.09,10.12 A10.6,10.6 0 1 1 16.16,7.56" fill="none" stroke="currentColor" stroke-width="2.05" stroke-linecap="round"/><path d="M20.69,6.76 L16.41,10.16 L15.51,5.04 Z" fill="currentColor"/><text x="18" y="18.7" text-anchor="middle" dominant-baseline="central" font-size="11" font-weight="700" fill="currentColor" font-family="Satoshi, system-ui, sans-serif">5</text></svg>';
export const ICON_RESTART =
  '<svg viewBox="0 0 36 36" aria-hidden="true"><path fill="currentColor" d="M10 9.5h3v17h-3zM26 9.5v17L14.5 18z"/></svg>';
export const ICON_STOP =
  '<svg viewBox="0 0 36 36" aria-hidden="true"><rect x="11" y="11" width="14" height="14" rx="1.5" fill="currentColor"/></svg>';

function hostFrame(): HTMLElement | null {
  try {
    const frame = window.frameElement as HTMLElement | null;
    if (frame) {
      // Remove Streamlit's python-module hover tooltip ("ui.stem_mixer_component.stem_mixer").
      frame.removeAttribute("title");
      if (!frame.getAttribute("aria-label")) frame.setAttribute("aria-label", "Stem mixer");
    }
    return frame;
  } catch {
    return null; // Cross-origin host (component dev server).
  }
}

export function createMiniPlayer(actions: MiniPlayerActions): MiniPlayer | null {
  const frame = hostFrame();
  if (!frame) return null;
  const doc = frame.ownerDocument;
  doc.getElementById(BAR_ID)?.remove(); // Left by a mixer that was torn down abruptly.

  const bar = doc.createElement("div");
  bar.id = BAR_ID;
  bar.setAttribute("role", "region");
  bar.setAttribute("aria-label", "Player");
  bar.innerHTML = `<style>${STYLE}</style>
    <div class="transport">
      <button type="button" class="restart" aria-label="Restart" title="Restart" disabled>${ICON_RESTART}</button>
      <button type="button" class="skip" aria-label="Back 5 seconds" title="Back 5 seconds" disabled>${ICON_BACK}</button>
      <button type="button" class="play primary live-play" aria-label="Play" title="Play" aria-pressed="false">${ICON_PLAY}</button>
      <button type="button" class="skip" aria-label="Forward 5 seconds" title="Forward 5 seconds" disabled>${ICON_FORWARD}</button>
    </div>
    <span class="name"></span>
    <span class="time now">0:00</span>
    <input type="range" min="0" max="1000" value="0" step="1" aria-label="Seek" disabled />
    <span class="time end">0:00</span>`;
  const restart = bar.querySelector<HTMLButtonElement>('[aria-label="Restart"]')!;
  const back = bar.querySelector<HTMLButtonElement>('[aria-label="Back 5 seconds"]')!;
  const play = bar.querySelector<HTMLButtonElement>(".play")!;
  const forward = bar.querySelector<HTMLButtonElement>('[aria-label="Forward 5 seconds"]')!;
  const name = bar.querySelector<HTMLElement>(".name")!;
  const now = bar.querySelector<HTMLElement>(".now")!;
  const end = bar.querySelector<HTMLElement>(".end")!;
  const seek = bar.querySelector("input")!;
  doc.body.appendChild(bar);

  let duration = 0;
  let shown = false;
  let dragging = false;
  let last = { t: 0, dur: 0 };

  // A click here is a user gesture for this same-origin frame too, so audio may start.
  restart.onclick = () => actions.restart();
  back.onclick = () => actions.skip(-5);
  play.onclick = () => actions.toggle();
  forward.onclick = () => actions.skip(5);
  seek.onpointerdown = () => (dragging = true);
  seek.onchange = () => (dragging = false);
  seek.oninput = () => {
    const t = (Number(seek.value) / 1000) * duration;
    now.textContent = actions.formatTime(t);
    fill();
    actions.seek(t);
  };

  const fill = () => seek.style.setProperty("--played", `${Number(seek.value) / 10}%`);

  const place = () => {
    const rect = frame.getBoundingClientRect();
    if (rect.width > 0) {
      bar.style.left = `${rect.left}px`;
      bar.style.width = `${rect.width}px`;
    }
  };
  const resized = new ResizeObserver(() => shown && place());
  resized.observe(frame);
  const main = frame.closest('[data-testid="stMain"]');
  if (main) resized.observe(main); // The sidebar can move the mixer without resizing it.
  const hostWin = doc.defaultView;
  hostWin?.addEventListener("resize", place);

  const paintTime = () => {
    const { t, dur } = last;
    duration = dur;
    const canSeek = dur > 0;
    seek.disabled = !canSeek;
    restart.disabled = !canSeek;
    back.disabled = !canSeek;
    forward.disabled = !canSeek;
    const endText = actions.formatTime(dur);
    if (end.textContent !== endText) end.textContent = endText;
    if (dragging) return;
    const nowText = actions.formatTime(t);
    if (now.textContent !== nowText) now.textContent = nowText;
    seek.value = String(dur > 0 ? Math.round((t / dur) * 1000) : 0);
    seek.setAttribute("aria-valuetext", nowText);
    fill();
  };

  // Space plays and pauses, and the arrow keys skip, from anywhere on the page.
  const onKey = (event: KeyboardEvent) => {
    if (event.repeat || event.defaultPrevented) return;
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    if (event.code !== "Space" && event.code !== "ArrowLeft" && event.code !== "ArrowRight") return;
    const target = event.target as Element | null;
    if (target?.closest?.(SPACE_HAS_A_MEANING) || doc.querySelector('[role="dialog"]')) return;
    event.preventDefault();
    if (event.code === "ArrowLeft") actions.skip(-5);
    else if (event.code === "ArrowRight") actions.skip(5);
    else actions.toggle();
  };
  doc.addEventListener("keydown", onKey);

  window.addEventListener("pagehide", () => {
    doc.removeEventListener("keydown", onKey);
    hostWin?.removeEventListener("resize", place);
    resized.disconnect();
    bar.remove();
  });

  return {
    show() {
      shown = true;
      place();
      paintTime();
      bar.dataset.show = "1";
    },
    setPlaying(playing) {
      const pressed = playing ? "true" : "false";
      if (play.getAttribute("aria-pressed") === pressed) return;
      const label = playing ? "Pause" : "Play";
      play.setAttribute("aria-pressed", pressed);
      play.setAttribute("aria-label", label);
      play.title = label;
      play.innerHTML = playing ? ICON_PAUSE : ICON_PLAY;
    },
    setTitle(title) {
      name.textContent = title;
      name.title = title;
    },
    setTime(t, dur) {
      last = { t, dur };
      if (shown) paintTime();
    },
  };
}
