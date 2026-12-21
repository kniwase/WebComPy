import type { LoadingControllerLike, LoadingManifest } from "./types";

export const DEFAULT_LOADING_MESSAGES: Readonly<Record<string, string>> = {
  runtime_prepare: "Preparing Python runtime\u2026",
  runtime_download: "Downloading Python runtime\u2026",
  packages: "Installing packages\u2026",
  runtime_ready: "Runtime ready\u2026",
  app_start: "Starting app\u2026",
};

export const DEFAULT_LOADING_CEILINGS: Readonly<Record<string, number>> = {
  runtime_prepare: 35,
  runtime_download: 60,
  packages: 85,
  runtime_ready: 93,
  app_start: 97,
};

const FIXED_CEILING = 97;

export interface LoadingControllerOptions {
  readonly doc?: Document;
  readonly win?: Window;
  readonly manifest?: LoadingManifest;
  readonly appSelector?: string;
}

export class LoadingController implements LoadingControllerLike {
  private readonly doc: Document;
  private readonly win: Window;
  private readonly root: HTMLElement | null;
  private readonly statusEl: HTMLElement | null;
  private readonly substatusEl: HTMLElement | null;
  private readonly barEl: HTMLElement | null;
  private readonly timeoutEl: HTMLElement | null;
  private readonly reloadEl: HTMLElement | null;
  private readonly stagesEnabled: boolean;
  private readonly timeoutSeconds: number;
  private readonly appSelector: string;
  private readonly interaction: string;
  private readonly messages: Record<string, string>;
  private readonly ceilings: Record<string, number>;
  private readonly stageKeys: string[];
  private readonly reducedMotion: boolean;
  private readonly startTime: number;

  private ceiling: number;
  private progress = 0;
  private showSub = false;
  private watchdog: ReturnType<typeof setTimeout> | null = null;
  private rafId: number | null = null;
  private observer: MutationObserver | null = null;
  private disposed = false;

  private readonly onReloadClick: () => void;
  private readonly onDomContentLoaded: () => void;

  constructor(options: LoadingControllerOptions = {}) {
    this.doc = options.doc ?? document;
    this.win = options.win ?? window;
    const manifest = options.manifest;
    const loadingSelector = manifest?.selector ?? "#webcompy-loading";
    const foundRoot = loadingSelector.startsWith("#")
      ? this.doc.getElementById(loadingSelector.slice(1))
      : this.doc.querySelector(loadingSelector);
    this.root = foundRoot instanceof HTMLElement ? foundRoot : null;

    this.stagesEnabled = manifest?.stages ?? true;
    this.timeoutSeconds = manifest?.timeout_seconds ?? 0;
    this.appSelector = options.appSelector ?? "";
    this.interaction =
      manifest?.interaction ?? this.root?.getAttribute("data-wc-interaction") ?? "";
    this.messages = {
      ...DEFAULT_LOADING_MESSAGES,
      ...(manifest?.messages ?? {}),
    };
    this.ceilings = {
      ...DEFAULT_LOADING_CEILINGS,
      ...(manifest?.stage_ceilings ?? {}),
    };
    this.stageKeys = Object.keys(this.ceilings);
    this.ceiling = this.stagesEnabled
      ? (this.ceilings["runtime_prepare"] ?? FIXED_CEILING)
      : FIXED_CEILING;
    this.startTime = Date.now();
    this.reducedMotion =
      typeof this.win.matchMedia === "function" &&
      this.win.matchMedia("(prefers-reduced-motion: reduce)").matches;

    this.statusEl = this.queryChild("[data-wc-status]");
    this.substatusEl = this.queryChild("[data-wc-substatus]");
    this.barEl = this.queryChild("[data-wc-bar]");
    this.timeoutEl = this.queryChild("[data-wc-timeout]");
    this.reloadEl = this.queryChild("[data-wc-reload]");

    this.onReloadClick = () => {
      this.win.location.reload();
    };
    this.onDomContentLoaded = () => {
      this.applyMountState();
    };

    if (!this.root) {
      return;
    }

    if (this.root.hasAttribute("data-wc-fade")) {
      const fade = this.root.getAttribute("data-wc-fade");
      if (fade !== null) {
        this.root.style.setProperty("--wc-fade", `${fade}ms`);
      }
    } else if (manifest?.fade_out_ms !== undefined) {
      this.root.style.setProperty("--wc-fade", `${manifest.fade_out_ms}ms`);
    }

    if (this.timeoutEl) {
      this.timeoutEl.hidden = true;
    }

    if (this.reloadEl) {
      this.reloadEl.addEventListener("click", this.onReloadClick);
    }

    if (this.doc.readyState === "loading") {
      this.doc.addEventListener("DOMContentLoaded", this.onDomContentLoaded);
    } else {
      this.applyMountState();
    }

    if (typeof MutationObserver !== "undefined") {
      this.observer = new MutationObserver(() => {
        if (this.root?.hasAttribute("data-wc-complete")) {
          this.dispose();
        }
      });
      this.observer.observe(this.root, {
        attributes: true,
        attributeFilter: ["data-wc-complete"],
      });
    }

    this.resetWatchdog();
    if (this.stagesEnabled) {
      this.setStage("runtime_prepare");
    }
    this.trickle();
  }

  private queryChild(selector: string): HTMLElement | null {
    if (!this.root) return null;
    const el = this.root.querySelector(selector);
    return el instanceof HTMLElement ? el : null;
  }

  private applyMountState(): void {
    if (!this.appSelector) return;
    const mount = this.doc.querySelector(this.appSelector);
    if (!mount) return;
    mount.setAttribute("aria-busy", "true");
    if (this.interaction === "inert") {
      mount.setAttribute("inert", "");
    }
  }

  private stopTimersAndObserver(): void {
    if (this.watchdog !== null) {
      clearTimeout(this.watchdog);
      this.watchdog = null;
    }
    if (this.rafId !== null && typeof this.win.cancelAnimationFrame === "function") {
      this.win.cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
    if (this.observer !== null) {
      this.observer.disconnect();
      this.observer = null;
    }
  }

  private trickle(): void {
    if (
      this.disposed ||
      !this.root ||
      this.root.hasAttribute("data-wc-complete") ||
      !this.root.isConnected ||
      this.reducedMotion ||
      typeof this.win.requestAnimationFrame !== "function"
    ) {
      this.rafId = null;
      return;
    }
    const elapsed = (Date.now() - this.startTime) / 1000;
    const target = this.ceiling * (2 / Math.PI) * Math.atan(elapsed / 6);
    this.setBar(target);
    this.rafId = this.win.requestAnimationFrame(() => this.trickle());
  }

  resetWatchdog(): void {
    if (this.disposed || !this.root || !this.timeoutSeconds || this.timeoutSeconds <= 0) {
      return;
    }
    if (this.watchdog !== null) {
      clearTimeout(this.watchdog);
      this.watchdog = null;
    }
    this.watchdog = setTimeout(() => {
      this.watchdog = null;
      if (
        !this.disposed &&
        this.timeoutEl &&
        this.timeoutEl.hidden &&
        this.root &&
        !this.root.hasAttribute("data-wc-complete")
      ) {
        this.timeoutEl.hidden = false;
      }
    }, this.timeoutSeconds * 1000);
  }

  setStage(stage: string): void {
    if (this.disposed || !this.root) return;
    this.resetWatchdog();
    if (!this.stagesEnabled) return;
    const index = this.stageKeys.indexOf(stage);
    if (index > 0) {
      const prevKey = this.stageKeys[index - 1];
      if (prevKey !== undefined) {
        const prevCeiling = this.ceilings[prevKey];
        if (prevCeiling !== undefined) {
          this.setBar(prevCeiling);
        }
      }
    }
    const nextCeiling = this.ceilings[stage];
    if (nextCeiling !== undefined) {
      this.ceiling = nextCeiling;
    }
    this.showSub = stage === "packages";
    if (this.statusEl) {
      this.statusEl.textContent = this.messages[stage] ?? stage;
    }
  }

  setSub(text: string): void {
    if (this.disposed || !this.root || !this.stagesEnabled || !this.substatusEl || !this.showSub) {
      return;
    }
    this.substatusEl.textContent = text;
    this.resetWatchdog();
  }

  setBar(value: number): void {
    if (this.disposed || !this.barEl || value <= this.progress) return;
    this.progress = value;
    this.barEl.style.setProperty("--wc-progress", String(value / 100));
  }

  showError(message: string): void {
    if (this.disposed) return;
    this.stopTimersAndObserver();
    if (this.substatusEl) {
      this.substatusEl.textContent = message;
      this.substatusEl.removeAttribute("aria-hidden");
    }
    if (this.timeoutEl && this.reloadEl && this.timeoutEl.contains(this.reloadEl)) {
      this.timeoutEl.hidden = false;
    }
  }

  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    this.stopTimersAndObserver();
    if (this.reloadEl) {
      this.reloadEl.removeEventListener("click", this.onReloadClick);
    }
    this.doc.removeEventListener("DOMContentLoaded", this.onDomContentLoaded);
  }
}
