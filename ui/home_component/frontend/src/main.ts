import { Streamlit, RenderData } from "streamlit-component-lib";
import "./style.css";

type Row = {
  token: string;
  title: string;
  subtitle: string;
  age: string;
  /** Stored length. Blank when the library row has no duration. */
  duration?: string;
  /** Stored BPM. Blank when analysis has no tempo. */
  tempo?: string;
  /** Path-free YouTube CDN URL when the run came from YouTube; else empty. */
  art?: string;
  action: "practice" | "analyse" | string;
  state?: "ready" | "analysing" | "waiting" | "failed" | "idle" | string;
};

function isLocked(row: Row): boolean {
  return row.state === "analysing" || row.state === "waiting";
}

function progressBar(row: Row): HTMLElement {
  const bar = el("span", row.state === "analysing" ? "bar is-active" : "bar is-queued");
  bar.setAttribute("role", "progressbar");
  bar.setAttribute(
    "aria-label",
    row.state === "analysing" ? "Getting key and chords" : "Waiting for key and chords",
  );
  bar.setAttribute("aria-busy", "true");
  bar.append(el("span", "fill"));
  return bar;
}

type Card = {
  id: string;
  title: string;
  subtitle: string;
  primary?: boolean;
};

type Flash = { message?: string; error?: boolean } | null;

type Setlist = {
  id: string;
  name: string;
  tokens?: string[];
};

type Props = {
  nonce?: string;
  product?: string;
  cards?: Card[];
  recents?: Row[];
  rows?: Row[];
  setlists?: Setlist[];
  trashed?: Row[];
  loading?: boolean;
  flash?: Flash;
  activeSetlist?: string;
  locale?: string;
  strings?: Record<string, string>;
};

type MenuState = {
  kind: "row" | "setlist";
  token: string;
  focusId: string;
  x: number;
  y: number;
};

const ICONS = {
  wave: "<path d='M1 10h2.4V7.2H1zm3.6-5.2h2.4V13H4.6zm3.6 2.6h2.4v7.2H8.2zM11.8 2.2H14.2V14h-2.4z'/>",
  save: "<path d='M7.2.8h2.2v6.4h2.8L8.3 11.6 4.4 7.2h2.8zM2.2 12.4h12.2V15.2H2.2z'/>",
  doc: "<path d='M3.2 1h6.4L13.6 5.2V15H3.2zM9.2 1.4V5.6h4'/>",
  search: "<path fill-rule='evenodd' d='M7 1.4a4.4 4.4 0 1 0 2.7 7.9l3.2 3.2 1.2-1.2-3.2-3.2A4.4 4.4 0 0 0 7 1.4zm0 2a2.4 2.4 0 1 1 0 4.8 2.4 2.4 0 0 1 0-4.8z'/>",
  more: "<path d='M2.2 6.7h2.6v2.6H2.2zm4.5 0h2.6v2.6H6.7zm4.5 0H13.8v2.6h-2.6z'/>",
  chevL: "<path d='M10.2 2.2 5 8l5.2 5.8h2.2L7.4 8l5-5.8z'/>",
  chevR: "<path d='M5.8 2.2 11 8l-5.2 5.8H3.6L8.6 8l-5-5.8z'/>",
  chevUD: "<path fill='none' stroke='currentColor' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round' d='M5.2 6.2 8 3.4l2.8 2.8M5.2 9.8 8 12.6l2.8-2.8'/>",
  check: "<path fill='none' stroke='currentColor' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round' d='m3.2 8.4 3.1 3.1 6.5-6.7'/>",
};

let query = "";
let sortOldest = false;
let libraryFilter = "all";
let activeSetlistId = "";
let serverSetlistId = "";
let clicks = 0;
let menu: MenuState | null = null;
let restoreFocus = "";
let picked = new Set<string>();
const FILES_SCROLL_KEY = "att-home-files-scroll";
const MAIN_SCROLL_KEY = "att-home-main-scroll";
const SELECT_KEY = "att-home-select-mode";

function stored(key: string): string {
  try {
    return sessionStorage.getItem(key) || "";
  } catch {
    return "";
  }
}

function store(key: string, value: string): void {
  try {
    sessionStorage.setItem(key, value);
  } catch {
    /* private mode */
  }
}

let selectMode = stored(SELECT_KEY) === "1";

function mainScroller(): HTMLElement | null {
  try {
    const doc = window.parent.document;
    return (
      doc.querySelector<HTMLElement>('[data-testid="stMain"]') ||
      doc.querySelector<HTMLElement>("section.main")
    );
  } catch {
    return null;
  }
}

function rememberScroll(): void {
  const files = document.querySelector<HTMLElement>(".files-scroll");
  if (files) store(FILES_SCROLL_KEY, String(files.scrollTop));
  const main = mainScroller();
  if (main) store(MAIN_SCROLL_KEY, String(main.scrollTop));
}

function restoreScroll(): void {
  const filesTop = Number(stored(FILES_SCROLL_KEY) || "0");
  const mainTop = Number(stored(MAIN_SCROLL_KEY) || "0");
  const apply = (): void => {
    const files = document.querySelector<HTMLElement>(".files-scroll");
    if (files && Number.isFinite(filesTop) && filesTop > 0) files.scrollTop = filesTop;
    const main = mainScroller();
    if (main && Number.isFinite(mainTop) && mainTop > 0) main.scrollTop = mainTop;
  };
  requestAnimationFrame(apply);
  window.setTimeout(apply, 50);
}

function canSelect(row: Row): boolean {
  return row.state !== "analysing";
}

function label(props: Props, key: string, fallback: string): string {
  return props.strings?.[key] || fallback;
}

function svg(name: keyof typeof ICONS, size: number): string {
  return (
    `<svg viewBox="0 0 16 16" width="${size}" height="${size}" aria-hidden="true" fill="currentColor">` +
    `${ICONS[name]}</svg>`
  );
}

function el<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  className?: string,
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (className) node.className = className;
  return node;
}

/** Stable 32-bit fingerprint of a Recents token (FNV-1a). */
function hashToken(token: string): number {
  let h = 2166136261;
  for (let i = 0; i < token.length; i++) {
    h ^= token.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

/** Only public YouTube thumbnail hosts — never file:// or arbitrary URLs. */
function safeYoutubeArtUrl(raw: string): string {
  const url = (raw || "").trim();
  if (!url.startsWith("https://i.ytimg.com/vi/")) return "";
  try {
    const parsed = new URL(url);
    if (parsed.protocol !== "https:" || parsed.hostname !== "i.ytimg.com") return "";
    const parts = parsed.pathname.split("/").filter(Boolean);
    // /vi/<id>/hqdefault.jpg
    if (parts.length < 3 || parts[0] !== "vi") return "";
    const vid = parts[1];
    if (!vid || !/^[A-Za-z0-9_-]+$/.test(vid)) return "";
    return `https://i.ytimg.com/vi/${vid}/hqdefault.jpg`;
  } catch {
    return "";
  }
}

function paintSignalMotif(art: HTMLSpanElement, token: string): void {
  const seed = token.trim();
  if (!seed) return;

  const h = hashToken(seed);
  const barCount = 11;
  const accentIdx = h % barCount;
  const bars: string[] = [];
  for (let i = 0; i < barCount; i++) {
    const bit = (h >>> ((i * 3) % 24)) & 0xf;
    const height = 14 + ((bit * 5) % 44);
    const x = 31 + i * 8;
    const y = Math.round(75 - height / 2);
    const isAccent = i === accentIdx;
    const fill = isAccent ? "var(--home-accent)" : "var(--home-text-meta)";
    const op = isAccent ? "0.78" : (0.2 + (bit % 4) * 0.06).toFixed(2);
    bars.push(
      `<rect x="${x}" y="${y}" width="3.5" height="${height}" rx="1.75" fill="${fill}" fill-opacity="${op}"/>`,
    );
  }

  art.innerHTML =
    `<svg class="art-signal" viewBox="0 0 150 150" width="150" height="150" aria-hidden="true" focusable="false">` +
    `<defs>` +
    `<linearGradient id="aw-${seed}" x1="0" y1="0" x2="1" y2="1">` +
    `<stop offset="0%" stop-color="var(--home-card)" stop-opacity="0.72"/>` +
    `<stop offset="100%" stop-color="var(--home-art)" stop-opacity="1"/>` +
    `</linearGradient>` +
    `</defs>` +
    `<rect width="150" height="150" fill="var(--home-art)"/>` +
    `<rect width="150" height="150" fill="url(#aw-${seed})"/>` +
    `${bars.join("")}` +
    `</svg>`;
}

/**
 * Recents art: YouTube CDN thumb when ``art`` is a safe ytimg URL;
 * otherwise a quiet token motif. Empty token + no art ⇒ solid `--home-art`.
 */
function recentArt(token: string, artUrl?: string): HTMLSpanElement {
  const art = el("span", "art");
  art.setAttribute("aria-hidden", "true");
  const safe = safeYoutubeArtUrl(artUrl || "");
  if (safe) {
    art.classList.add("has-thumb");
    const img = el("img", "art-thumb");
    img.alt = "";
    img.decoding = "async";
    img.loading = "lazy";
    img.referrerPolicy = "no-referrer";
    img.src = safe;
    img.addEventListener("error", () => {
      img.remove();
      art.classList.remove("has-thumb");
      paintSignalMotif(art, token);
    });
    art.append(img);
    return art;
  }
  paintSignalMotif(art, token);
  return art;
}

function send(nonce: string, type: string, id: string): void {
  if (type === "delete_song" || type === "delete_songs") rememberScroll();
  // Unique per click: the app acts on each one once.
  clicks += 1;
  Streamlit.setComponentValue({ nonce, type, id, click: `${Date.now()}-${clicks}` });
}

function closeMenu(returnFocus: boolean): void {
  const focusId = menu?.focusId ?? "";
  menu = null;
  if (returnFocus) restoreFocus = focusId;
  paint(lastProps);
}

let lastProps: Props = {};

function rail(
  parent: HTMLElement,
  kind: "cards" | "recents",
  build: (scroller: HTMLElement) => void,
): void {
  const wrap = el("div", `rail ${kind}-rail`);
  const prev = el("button", "scroll prev");
  prev.type = "button";
  prev.dataset.focusid = `${kind}-prev`;
  prev.setAttribute("aria-label", kind === "cards" ? "Scroll actions back" : "Scroll recents back");
  prev.innerHTML = svg("chevL", 14);
  const next = el("button", "scroll next");
  next.type = "button";
  next.dataset.focusid = `${kind}-next`;
  next.setAttribute("aria-label", kind === "cards" ? "Scroll actions forward" : "Scroll recents forward");
  next.innerHTML = svg("chevR", 14);
  const scroller = el("div", "scroller");
  scroller.dataset.rail = kind;
  build(scroller);
  const sync = (): void => {
    const overflow = scroller.scrollWidth - scroller.clientWidth > 2;
    prev.classList.toggle("is-on", overflow && scroller.scrollLeft > 2);
    next.classList.toggle(
      "is-on",
      overflow && scroller.scrollLeft + scroller.clientWidth < scroller.scrollWidth - 2,
    );
    prev.tabIndex = prev.classList.contains("is-on") ? 0 : -1;
    next.tabIndex = next.classList.contains("is-on") ? 0 : -1;
  };
  prev.addEventListener("click", () => {
    scroller.scrollBy({ left: kind === "cards" ? -220 : -162, behavior: "auto" });
    sync();
  });
  next.addEventListener("click", () => {
    scroller.scrollBy({ left: kind === "cards" ? 220 : 162, behavior: "auto" });
    sync();
  });
  scroller.addEventListener("scroll", sync);
  wrap.append(prev, scroller, next);
  parent.append(wrap);
  requestAnimationFrame(sync);
}

function welcome(nonce: string): HTMLElement {
  const box = el("div", "welcome");
  const heading = el("h2");
  heading.textContent = "Add your first song";
  const text = el("p", "welcome-text");
  text.textContent =
    "Use a file on this computer or find one on YouTube. You get separate vocals, drums, bass and guitar to practice with.";
  const start = el("button", "add-file");
  start.type = "button";
  start.dataset.focusid = "add-file";
  start.textContent = "Add a song";
  start.addEventListener("click", () => send(nonce, "open_card", "learn"));
  box.append(heading, text, start);
  return box;
}

/** Song name alone: every row said "YouTube · " first. */
function songName(title: string): string {
  return title.replace(/^(YouTube|File) · /, "");
}

function openMenu(state: MenuState): void {
  menu = state;
  restoreFocus = "";
  paint(lastProps);
  requestAnimationFrame(() => {
    document.querySelector<HTMLElement>(".menu button")?.focus();
  });
}

function paint(props: Props): void {
  rememberScroll();
  lastProps = props;
  const nonce = props.nonce || "";
  const setlists = props.setlists || [];
  // Follow the app only when its choice changes (a new setlist), so a setlist
  // picked here is not undone by the next redraw.
  if ((props.activeSetlist || "") !== serverSetlistId) {
    serverSetlistId = props.activeSetlist || "";
    activeSetlistId = serverSetlistId;
  }
  if (activeSetlistId && !setlists.some((item) => item.id === activeSetlistId)) {
    activeSetlistId = "";
  }
  const root = document.querySelector("#root");
  if (!root) return;
  root.replaceChildren();
  const home = el("div", "home");
  const main = el("div", "home-main");
  home.append(main);

  // Nothing to search, filter or pick from yet: one way to start instead.
  const firstRun =
    !props.loading && !props.rows?.length && !props.trashed?.length && !setlists.length;
  const recents = props.recents || [];
  if (recents.length || props.loading) {
    const recentsHeading = el("h2");
    recentsHeading.textContent = "Recents";
    main.append(recentsHeading);
  }
  rail(main, "recents", (scroller) => {
    recents.forEach((row) => {
      const button = el("button", "recent");
      button.type = "button";
      button.dataset.recent = row.token;
      button.dataset.focusid = `recent-${row.token}`;
      const art = recentArt(row.token || "", row.art || "");
      const title = el("span", "title");
      title.textContent = songName(row.title);
      button.title = row.title;
      const meta = el("span", "meta");
      meta.textContent = row.age || "";
      button.append(art, title, meta);
      if (isLocked(row)) {
        button.disabled = true;
        button.classList.add("is-locked");
        meta.textContent = row.subtitle || "Getting key and chords…";
        button.append(progressBar(row));
      }
      button.addEventListener("click", () => {
        if (!isLocked(row)) send(nonce, "open_recent", row.token);
      });
      scroller.append(button);
    });
  });

  const head = el("div", "files-head");
  const top = el("div", "files-row");
  const filesHeading = el("h2");
  filesHeading.textContent = "Files";
  const selected = setlists.find((item) => item.id === activeSetlistId);
  const setlistTrigger = el("button", "setlist-trigger");
  setlistTrigger.type = "button";
  setlistTrigger.dataset.focusid = "setlist-menu";
  setlistTrigger.setAttribute("aria-haspopup", "menu");
  setlistTrigger.setAttribute("aria-label", "Setlists");
  const setlistLabel = el("span", "setlist-label");
  setlistLabel.textContent = selected ? selected.name : "Setlists";
  setlistTrigger.append(setlistLabel);
  setlistTrigger.appendChild(document.createRange().createContextualFragment(svg("chevUD", 12)));
  setlistTrigger.addEventListener("click", () => {
    const box = setlistTrigger.getBoundingClientRect();
    openMenu({
      kind: "setlist",
      token: "",
      focusId: "setlist-menu",
      x: box.left,
      y: box.bottom + 4,
    });
  });
  const search = el("label", "search");
  search.appendChild(document.createRange().createContextualFragment(svg("search", 16)));
  const input = el("input");
  input.id = "home-search";
  input.type = "search";
  input.placeholder = label(props, "search", "Search");
  input.value = query;
  input.dataset.focusid = "search";
  input.setAttribute("aria-label", label(props, "search", "Search"));
  input.addEventListener("input", () => {
    query = input.value;
    paint(lastProps);
    document.querySelector<HTMLInputElement>("#home-search")?.focus();
  });
  search.append(input);
  const filters = el("div", "filters");
  filters.setAttribute("role", "group");
  filters.setAttribute("aria-label", "Library filters");
  const segGroup = el("div", "seg-group");
  for (const item of [
    ["all", "all", "All"],
    ["practice", "practice", "Ready to practice"],
    ["analyse", "analyse", "Not analysed"],
  ] as const) {
    const chip = el("button", "pill");
    chip.type = "button";
    chip.dataset.focusid = `filter-${item[0]}`;
    chip.textContent = label(props, item[1], item[2]);
    chip.setAttribute("aria-pressed", libraryFilter === item[0] ? "true" : "false");
    chip.addEventListener("click", () => {
      libraryFilter = item[0];
      paint(lastProps);
    });
    segGroup.append(chip);
  }
  filters.append(segGroup);
  // Not filters: these change what the list is for, so they sit apart.
  const modes = el("div", "modes");
  const deletedToggle = el("button", "mode");
  deletedToggle.type = "button";
  deletedToggle.dataset.focusid = "filter-deleted";
  deletedToggle.textContent = label(props, "deleted", "Deleted");
  deletedToggle.setAttribute("aria-pressed", libraryFilter === "deleted" ? "true" : "false");
  deletedToggle.addEventListener("click", () => {
    libraryFilter = libraryFilter === "deleted" ? "all" : "deleted";
    paint(lastProps);
  });
  const selectToggle = el("button", "mode");
  selectToggle.type = "button";
  selectToggle.dataset.focusid = "select-mode";
  selectToggle.textContent = selectMode ? "Done" : "Select";
  selectToggle.setAttribute("aria-pressed", selectMode ? "true" : "false");
  selectToggle.setAttribute("aria-label", selectMode ? "Done selecting" : "Select songs");
  selectToggle.addEventListener("click", () => {
    selectMode = !selectMode;
    if (!selectMode) picked.clear();
    store(SELECT_KEY, selectMode ? "1" : "0");
    paint(lastProps);
  });
  modes.append(selectToggle, deletedToggle);
  filters.append(modes);
  const add = el("button", "add-file");
  add.type = "button";
  add.dataset.focusid = "add-file";
  add.textContent = "Add a song";
  add.addEventListener("click", () => send(nonce, "open_card", "learn"));
  const tools = el("div", "files-tools");
  tools.append(search, add);
  top.append(filesHeading, setlistTrigger, tools);
  head.append(top, filters);
  if (!firstRun) main.append(head);

  if (props.flash && props.flash.message) {
    const alert = el("div", "alert");
    alert.setAttribute("role", "alert");
    alert.textContent = props.flash.message;
    main.append(alert);
  }

  const files = el("div", "files-scroll");
  if (props.loading) {
    for (let index = 0; index < 3; index += 1) {
      const bone = el("div", "skel");
      bone.dataset.skeleton = String(index);
      files.append(bone);
    }
  } else {
    const source = libraryFilter === "deleted" ? props.trashed || [] : props.rows || [];
    const needle = query.trim().toLowerCase();
    const active = setlists.find((item) => item.id === activeSetlistId);
    const allowed = active && libraryFilter !== "deleted" ? new Set(active.tokens || []) : null;
    let shown = source.filter((row) => {
      if (allowed && !allowed.has(row.token)) return false;
      if (libraryFilter === "practice" || libraryFilter === "analyse") {
        if (row.action !== libraryFilter) return false;
      }
      if (!needle) return true;
      return `${row.title} ${row.subtitle}`.toLowerCase().includes(needle);
    });
    shown = sortOldest ? [...shown].reverse() : shown;
    if (firstRun) {
      files.append(welcome(nonce));
    } else if (shown.length === 0 && active) {
      const empty = el("p", "empty");
      if (needle) empty.textContent = "No songs match that search.";
      else if (active.tokens?.length) empty.textContent = "No songs in this setlist match that filter.";
      else empty.textContent = "No songs in this setlist. Switch to All files, then use ⋯ on a song to add it.";
      files.append(empty);
    } else if (source.length === 0) {
      const empty = el("p", "empty");
      empty.textContent = libraryFilter === "deleted" ? "No deleted songs." : "No songs yet.";
      files.append(empty);
    } else if (shown.length === 0) {
      const empty = el("p", "empty");
      if (needle) empty.textContent = "No songs match that search.";
      else if (libraryFilter === "analyse") empty.textContent = "Every song is analysed.";
      else empty.textContent = "No songs are ready to practice yet.";
      files.append(empty);
    } else {
      const picking = selectMode && libraryFilter !== "deleted";
      const pickable = picking ? shown.filter((row) => canSelect(row)) : [];
      const chosen = pickable.filter((row) => picked.has(row.token));
      if (chosen.length > 0) {
        const bar = el("div", "select-bar");
        bar.setAttribute("role", "region");
        bar.setAttribute("aria-label", "Selected songs");
        const count = el("span");
        count.textContent = chosen.length === 1 ? "1 selected" : `${chosen.length} selected`;
        const remove = el("button", "pill");
        remove.type = "button";
        remove.dataset.focusid = "delete-selected";
        remove.textContent = "Delete selected";
        remove.addEventListener("click", () => {
          const ids = chosen.map((row) => row.token);
          const noun = ids.length === 1 ? "song" : "songs";
          if (
            !window.confirm(
              `Delete ${ids.length} ${noun}? You can recover them from Deleted.`,
            )
          ) {
            return;
          }
          ids.forEach((token) => picked.delete(token));
          send(nonce, "delete_songs", ids.join(","));
        });
        bar.append(count, remove);
        files.append(bar);
      }
      const table = el("table");
      const thead = el("thead");
      const header = el("tr");
      if (picking) {
        const checkHead = el("th", "col-check");
        const allBox = el("input");
        allBox.type = "checkbox";
        allBox.dataset.focusid = "select-all";
        allBox.setAttribute("aria-label", "Select all");
        allBox.checked = pickable.length > 0 && chosen.length === pickable.length;
        allBox.indeterminate = chosen.length > 0 && chosen.length < pickable.length;
        allBox.disabled = pickable.length === 0;
        allBox.addEventListener("change", () => {
          pickable.forEach((row) => {
            if (allBox.checked) picked.add(row.token);
            else picked.delete(row.token);
          });
          paint(lastProps);
        });
        checkHead.append(allBox);
        header.append(checkHead);
      }
      const titleHead = el("th");
      titleHead.textContent = label(props, "title", "Title");
      const createdHead = el("th", "col-created");
      const createdSort = el("button", "sort-head");
      createdSort.type = "button";
      createdSort.dataset.focusid = "created-sort";
      createdSort.textContent = "Created";
      createdSort.setAttribute("aria-sort", sortOldest ? "ascending" : "descending");
      createdSort.addEventListener("click", () => {
        sortOldest = !sortOldest;
        restoreFocus = "created-sort";
        paint(lastProps);
      });
      createdHead.append(createdSort);
      const durationHead = el("th", "col-duration");
      durationHead.textContent = "Duration";
      const tempoHead = el("th", "col-tempo");
      tempoHead.textContent = "Tempo";
      const actionHead = el("th", "col-action");
      actionHead.textContent = "";
      header.append(titleHead, createdHead, durationHead, tempoHead, actionHead);
      thead.append(header);
      const body = el("tbody");
      shown.forEach((row) => {
        const tr = el("tr");
        tr.dataset.row = row.token;
        if (picking) {
          const checkCell = el("td", "col-check");
          if (canSelect(row)) {
            const box = el("input");
            box.type = "checkbox";
            box.dataset.focusid = `check-${row.token}`;
            box.setAttribute("aria-label", `Select ${row.title}`);
            box.checked = picked.has(row.token);
            box.addEventListener("change", () => {
              if (box.checked) picked.add(row.token);
              else picked.delete(row.token);
              paint(lastProps);
            });
            checkCell.append(box);
          }
          tr.append(checkCell);
        }
        const titleCell = el("td");
        const opener = el("button", "row-open");
        opener.type = "button";
        opener.dataset.focusid = `row-${row.token}`;
        const name = el("span", "name");
        name.textContent = songName(row.title);
        opener.title = row.title;
        const sub = el("span", "sub");
        // Ready rows use the Duration and Tempo columns. The analysis line
        // stays off this row so a missing key is not shown as a placeholder.
        if (row.state !== "ready") sub.textContent = row.subtitle || "";
        opener.append(name, sub);
        if (isLocked(row)) {
          opener.disabled = true;
          opener.classList.add("is-locked");
          opener.setAttribute("aria-disabled", "true");
          opener.append(progressBar(row));
        }
        opener.addEventListener("click", () => {
          // A deleted song has nothing to open until it is recovered.
          if (libraryFilter === "deleted") kebab.click();
          else if (!isLocked(row)) send(nonce, "open_row", row.token);
        });
        titleCell.append(opener);
        const created = el("td", "col-created");
        created.textContent = row.age || "";
        const duration = el("td", "col-duration");
        duration.textContent = row.duration || "";
        const tempo = el("td", "col-tempo");
        tempo.textContent = row.tempo || "";
        const action = el("td", "col-action");
        const kebab = el("button", "icon-btn");
        kebab.type = "button";
        kebab.dataset.focusid = `kebab-${row.token}`;
        kebab.setAttribute("aria-label", "Row actions");
        kebab.setAttribute("aria-haspopup", "menu");
        kebab.innerHTML = svg("more", 16);
        kebab.addEventListener("click", () => {
          const box = kebab.getBoundingClientRect();
          openMenu({
            kind: "row",
            token: row.token,
            focusId: `kebab-${row.token}`,
            x: Math.max(8, box.right - 180),
            y: box.bottom + 4,
          });
        });
        action.append(kebab);
        tr.append(titleCell, created, duration, tempo, action);
        body.append(tr);
      });
      table.append(thead, body);
      files.append(table);
    }
  }
  main.append(files);
  root.append(home);
  restoreScroll();

  if (menu) {
    const popup = el("div", "menu");
    popup.setAttribute("role", "menu");
    popup.style.left = `${menu.x}px`;
    popup.style.top = `${menu.y}px`;
    const menuRow = (props.rows || []).find((row) => row.token === menu?.token);
    const lockedMenu = menu.kind === "row" && menuRow !== undefined && isLocked(menuRow);
    const allItems: { label: string; type: string; id: string }[] =
      menu.kind === "setlist"
        ? [
            { label: "All files", type: "select_setlist", id: "" },
            ...setlists.map((item) => ({
              label: item.name,
              type: "select_setlist",
              id: item.id,
            })),
            { label: "New setlist", type: "new_setlist", id: "" },
            ...(selected
              ? [
                  { label: "Rename", type: "rename_setlist", id: selected.id },
                  { label: "Delete setlist", type: "delete_setlist", id: selected.id },
                ]
              : []),
          ]
        : [
            { label: "Open", type: "open_row", id: menu.token },
            {
              label:
                (props.rows || []).find((row) => row.token === menu?.token)?.action === "practice"
                  ? "Practice"
                  : "Analyse",
              type:
                (props.rows || []).find((row) => row.token === menu?.token)?.action === "practice"
                  ? "practice"
                  : "analyse",
              id: menu.token,
            },
            ...(setlists.length
              ? setlists.map((item) => ({
                  label: setlists.length === 1 ? "Add to setlist" : `Add to ${item.name}`,
                  type: "add_to_setlist",
                  id: `${item.id}|${menu?.token || ""}`,
                }))
              : [{ label: "Add to setlist", type: "add_to_setlist", id: `|${menu.token}` }]),
            ...(activeSetlistId
              ? [
                  {
                    label: "Remove from setlist",
                    type: "remove_from_setlist",
                    id: `${activeSetlistId}|${menu.token}`,
                  },
                ]
              : []),
            ...(libraryFilter === "deleted"
              ? [
                  {
                    label: label(props, "recover", "Recover"),
                    type: "recover_song",
                    id: menu.token,
                  },
                ]
              : [
                  {
                    label: label(props, "delete", "Delete song"),
                    type: "delete_song",
                    id: menu.token,
                  },
                ]),
          ];
    const items = allItems.filter((item) => {
      if (menu?.kind === "row" && libraryFilter === "deleted") return item.type === "recover_song";
      if (item.type === "open_row" || item.type === "analyse" || item.type === "practice") {
        return !lockedMenu;
      }
      if (item.type === "delete_song") return menuRow?.state !== "analysing";
      return true;
    });
    items.forEach((item) => {
      const button = el("button");
      button.type = "button";
      button.setAttribute("role", "menuitem");
      if (menu?.kind === "setlist" && item.type === "select_setlist") {
        const checked = item.id === activeSetlistId;
        button.setAttribute("aria-checked", checked ? "true" : "false");
        const checkWrap = el("span", "menu-check");
        if (checked) {
          checkWrap.appendChild(document.createRange().createContextualFragment(svg("check", 12)));
        }
        const textSpan = el("span", "menu-label");
        textSpan.textContent = item.label;
        button.append(checkWrap, textSpan);
      } else {
        button.textContent = item.label;
      }
      button.addEventListener("click", () => {
        if (item.type === "select_setlist") {
          activeSetlistId = item.id;
          menu = null;
          paint(lastProps);
          send(nonce, "select_setlist", item.id);
          return;
        }
        if (item.type === "new_setlist") {
          const name = window.prompt("Setlist name");
          if (name === null) return;
          menu = null;
          paint(lastProps);
          send(nonce, "new_setlist", name);
          return;
        }
        if (item.type === "rename_setlist" && selected) {
          const name = window.prompt("Setlist name", selected.name);
          if (name === null) return;
          menu = null;
          paint(lastProps);
          send(nonce, "rename_setlist", `${selected.id}|${name}`);
          return;
        }
        if (item.type === "delete_setlist" && selected) {
          if (!window.confirm("Delete this setlist? Songs stay in the library.")) return;
          activeSetlistId = "";
          menu = null;
          paint(lastProps);
          send(nonce, "delete_setlist", selected.id);
          return;
        }
        const type = item.type;
        const id = item.id;
        if (type === "delete_song" && !window.confirm("Delete this song from the library? You can recover it from Deleted.")) {
          return;
        }
        menu = null;
        send(nonce, type, id);
      });
      popup.append(button);
    });
    root.append(popup);
  }

  if (restoreFocus) {
    const id = restoreFocus;
    restoreFocus = "";
    requestAnimationFrame(() => {
      document.querySelector<HTMLElement>(`[data-focusid="${CSS.escape(id)}"]`)?.focus();
    });
  }
}

function onKey(event: KeyboardEvent): void {
  if (event.key === "Escape" && menu) {
    event.preventDefault();
    closeMenu(true);
  }
}

function onPointer(event: MouseEvent): void {
  if (!menu) return;
  const target = event.target;
  if (target instanceof Node && document.querySelector(".menu")?.contains(target)) return;
  closeMenu(true);
}

window.addEventListener("keydown", onKey);
window.addEventListener("mousedown", onPointer);

function onRender(event: Event): void {
  const data = (event as CustomEvent<RenderData>).detail;
  const vars = (data.args?.themeVars || {}) as Record<string, string>;
  for (const [name, value] of Object.entries(vars)) document.documentElement.style.setProperty(name, value);
  paint((data.args || {}) as Props);
  Streamlit.setFrameHeight(window.innerHeight);
}

Streamlit.events.addEventListener(Streamlit.RENDER_EVENT, onRender);
Streamlit.setComponentReady();
