import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  DEFAULT_LOADING_CEILINGS,
  DEFAULT_LOADING_MESSAGES,
  LoadingController,
} from "../src/core/loading";

function buildLoadingDom(): void {
  document.body.innerHTML = `
    <div id="webcompy-loading" data-wc-mode="overlay" data-wc-fade="250" data-wc-interaction="inert">
      <div data-wc-status></div>
      <div data-wc-substatus aria-hidden="true"></div>
      <div data-wc-bar></div>
      <div data-wc-timeout hidden>
        <button data-wc-reload type="button">Reload</button>
      </div>
    </div>
    <div id="webcompy-app"></div>
  `;
}

describe("LoadingController", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    buildLoadingDom();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("[TEST-TSRT-007] initializes 5 standard stages, fade var, mount aria-busy/inert, and monotonic bar", () => {
    const raf = vi.spyOn(window, "requestAnimationFrame").mockReturnValue(1);
    const ctrl = new LoadingController({
      doc: document,
      win: window,
      manifest: { stages: true, timeout_seconds: 10 },
      appSelector: "#webcompy-app",
    });

    const root = document.getElementById("webcompy-loading") as HTMLElement;
    const status = root.querySelector("[data-wc-status]") as HTMLElement;
    const sub = root.querySelector("[data-wc-substatus]") as HTMLElement;
    const bar = root.querySelector("[data-wc-bar]") as HTMLElement;
    const mount = document.getElementById("webcompy-app") as HTMLElement;

    expect(root.style.getPropertyValue("--wc-fade")).toBe("250ms");
    expect(mount.getAttribute("aria-busy")).toBe("true");
    expect(mount.hasAttribute("inert")).toBe(true);
    expect(status.textContent).toBe(DEFAULT_LOADING_MESSAGES["runtime_prepare"]);

    ctrl.setSub("ignored outside packages");
    expect(sub.textContent).toBe("");

    ctrl.setStage("runtime_download");
    expect(status.textContent).toBe(DEFAULT_LOADING_MESSAGES["runtime_download"]);
    expect(bar.style.getPropertyValue("--wc-progress")).toBe(
      String((DEFAULT_LOADING_CEILINGS["runtime_prepare"] ?? 0) / 100),
    );

    ctrl.setBar(10);
    expect(bar.style.getPropertyValue("--wc-progress")).toBe(
      String((DEFAULT_LOADING_CEILINGS["runtime_prepare"] ?? 0) / 100),
    );

    ctrl.setStage("packages");
    expect(status.textContent).toBe(DEFAULT_LOADING_MESSAGES["packages"]);
    ctrl.setSub("installing numpy");
    expect(sub.textContent).toBe("installing numpy");

    ctrl.setStage("runtime_ready");
    expect(status.textContent).toBe(DEFAULT_LOADING_MESSAGES["runtime_ready"]);
    ctrl.setStage("app_start");
    expect(status.textContent).toBe(DEFAULT_LOADING_MESSAGES["app_start"]);

    expect(raf).toHaveBeenCalled();
    ctrl.dispose();
  });

  it("[TEST-TSRT-007] reveals timeout notice after watchdog expires unless data-wc-complete is set", async () => {
    const ctrl = new LoadingController({
      doc: document,
      win: window,
      manifest: { stages: true, timeout_seconds: 5 },
    });
    const timeoutEl = document.querySelector("[data-wc-timeout]") as HTMLElement;
    expect(timeoutEl.hidden).toBe(true);

    vi.advanceTimersByTime(5000);
    expect(timeoutEl.hidden).toBe(false);
    ctrl.dispose();

    buildLoadingDom();
    const ctrl2 = new LoadingController({
      doc: document,
      win: window,
      manifest: { stages: true, timeout_seconds: 5 },
    });
    const root2 = document.getElementById("webcompy-loading") as HTMLElement;
    const timeoutEl2 = root2.querySelector("[data-wc-timeout]") as HTMLElement;
    root2.setAttribute("data-wc-complete", "true");
    await Promise.resolve();
    vi.advanceTimersByTime(5000);
    expect(timeoutEl2.hidden).toBe(true);
    ctrl2.dispose();
  });

  it("[TEST-TSRT-007] showError updates substatus and removes aria-hidden only from [data-wc-substatus]", () => {
    const root = document.getElementById("webcompy-loading") as HTMLElement;
    root.setAttribute("aria-hidden", "true");
    const ctrl = new LoadingController({
      doc: document,
      win: window,
      manifest: { stages: true, timeout_seconds: 10 },
    });

    ctrl.showError("Pyodide failed to load");

    const sub = root.querySelector("[data-wc-substatus]") as HTMLElement;
    expect(sub.textContent).toBe("Pyodide failed to load");
    expect(sub.hasAttribute("aria-hidden")).toBe(false);
    expect(root.getAttribute("aria-hidden")).toBe("true");
    ctrl.dispose();
  });

  it("[TEST-TSRT-007] binds [data-wc-reload] click to window.location.reload()", () => {
    const reload = vi.fn();
    Object.defineProperty(window, "location", {
      value: { reload },
      configurable: true,
    });
    const ctrl = new LoadingController({
      doc: document,
      win: window,
      manifest: { stages: true },
    });
    const btn = document.querySelector("[data-wc-reload]") as HTMLButtonElement;
    btn.click();
    expect(reload).toHaveBeenCalledTimes(1);
    ctrl.dispose();
  });

  it("[TEST-TSRT-007] skips rAF trickle under prefers-reduced-motion", () => {
    vi.spyOn(window, "matchMedia").mockReturnValue({
      matches: true,
      media: "(prefers-reduced-motion: reduce)",
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    });
    const raf = vi.spyOn(window, "requestAnimationFrame");
    const ctrl = new LoadingController({
      doc: document,
      win: window,
      manifest: { stages: true },
    });
    expect(raf).not.toHaveBeenCalled();
    ctrl.dispose();
  });

  it("[TEST-TSRT-007] does not jump progress bar or change ceiling when stages is false", () => {
    const raf = vi.spyOn(window, "requestAnimationFrame").mockReturnValue(1);
    const ctrl = new LoadingController({
      doc: document,
      win: window,
      manifest: { stages: false, timeout_seconds: 10 },
    });
    const bar = document.querySelector("[data-wc-bar]") as HTMLElement;
    const status = document.querySelector("[data-wc-status]") as HTMLElement;
    const sub = document.querySelector("[data-wc-substatus]") as HTMLElement;

    bar.style.removeProperty("--wc-progress");
    ctrl.setStage("runtime_download");
    ctrl.setStage("packages");
    ctrl.setSub("should stay ignored");
    ctrl.setStage("runtime_ready");

    expect(bar.style.getPropertyValue("--wc-progress")).toBe("");
    expect(status.textContent).toBe("");
    expect(sub.textContent).toBe("");
    expect(raf).toHaveBeenCalled();
    ctrl.dispose();
  });

  it("[TEST-TSRT-007] showError unhides [data-wc-timeout] when it contains [data-wc-reload]", () => {
    const ctrl = new LoadingController({
      doc: document,
      win: window,
      manifest: { stages: true, timeout_seconds: 10 },
    });
    const timeoutEl = document.querySelector("[data-wc-timeout]") as HTMLElement;
    expect(timeoutEl.hidden).toBe(true);

    ctrl.showError("Fatal boot error");
    expect(timeoutEl.hidden).toBe(false);
    ctrl.dispose();
  });

  it("[TEST-TSRT-007] disposes reload click listener when data-wc-complete is set", async () => {
    const reload = vi.fn();
    Object.defineProperty(window, "location", {
      value: { reload },
      configurable: true,
    });
    const ctrl = new LoadingController({
      doc: document,
      win: window,
      manifest: { stages: true },
    });
    const root = document.getElementById("webcompy-loading") as HTMLElement;
    const btn = document.querySelector("[data-wc-reload]") as HTMLButtonElement;

    root.setAttribute("data-wc-complete", "true");
    await Promise.resolve();
    btn.click();
    expect(reload).not.toHaveBeenCalled();
    ctrl.dispose();
  });

  it("[TEST-TSRT-007] ignores empty or whitespace data-wc-fade and falls back to manifest.fade_out_ms", () => {
    const root = document.getElementById("webcompy-loading") as HTMLElement;
    root.setAttribute("data-wc-fade", "   ");
    const ctrl = new LoadingController({
      doc: document,
      win: window,
      manifest: { stages: true, fade_out_ms: 400 },
    });
    expect(root.style.getPropertyValue("--wc-fade")).toBe("400ms");
    ctrl.dispose();

    buildLoadingDom();
    const root2 = document.getElementById("webcompy-loading") as HTMLElement;
    root2.setAttribute("data-wc-fade", "");
    const ctrl2 = new LoadingController({
      doc: document,
      win: window,
      manifest: { stages: true },
    });
    expect(root2.style.getPropertyValue("--wc-fade")).toBe("");
    ctrl2.dispose();
  });
});
