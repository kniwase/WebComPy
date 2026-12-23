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

  it("[TEST-LOADING-003] initializes 5 standard stages, fade var, mount aria-busy/inert, and monotonic bar", () => {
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

  it("[TEST-LOADING-012] reveals timeout notice after watchdog expires unless data-wc-complete is set", async () => {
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

  it("[TEST-LOADING-010] showError updates substatus and removes aria-hidden only from [data-wc-substatus]", () => {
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

  it("[TEST-LOADING-010] binds [data-wc-reload] click to window.location.reload()", () => {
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

  it("[TEST-LOADING-008] skips rAF trickle under prefers-reduced-motion", () => {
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

  it("[TEST-LOADING-003] does not jump progress bar or change ceiling when stages is false", () => {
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

  it("[TEST-LOADING-010] showError unhides [data-wc-timeout] when it contains [data-wc-reload]", () => {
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

  it("[TEST-LOADING-010] disposes reload click listener when data-wc-complete is set", async () => {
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

  it("[TEST-LOADING-009] ignores empty or whitespace data-wc-fade and falls back to manifest.fade_out_ms", () => {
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

  it("[TEST-LOADING-011] exposes exact default messages and ceilings", () => {
    expect(DEFAULT_LOADING_MESSAGES).toEqual({
      runtime_prepare: "Preparing Python runtime\u2026",
      runtime_download: "Downloading Python runtime\u2026",
      packages: "Installing packages\u2026",
      runtime_ready: "Runtime ready\u2026",
      app_start: "Starting app\u2026",
    });
    expect(DEFAULT_LOADING_CEILINGS).toEqual({
      runtime_prepare: 35,
      runtime_download: 60,
      packages: 85,
      runtime_ready: 93,
      app_start: 97,
    });
  });

  it("[TEST-LOADING-010] constructs with no options and no manifest using global document/window", () => {
    const ctrl = new LoadingController();
    const status = document.querySelector("[data-wc-status]") as HTMLElement;
    expect(status.textContent).toBe(DEFAULT_LOADING_MESSAGES["runtime_prepare"]);
    const timeoutEl = document.querySelector("[data-wc-timeout]") as HTMLElement;
    vi.advanceTimersByTime(60000);
    expect(timeoutEl.hidden).toBe(true);
    ctrl.dispose();
  });

  it("[TEST-LOADING-009] resolves custom #id and class selectors and survives a missing root", () => {
    document.body.innerHTML = `
      <section id="custom-loading"><div data-wc-status></div><div data-wc-bar></div></section>
      <section class="class-loading"><div data-wc-status></div><div data-wc-bar></div></section>
      <div id="webcompy-app"></div>`;
    const byId = new LoadingController({ manifest: { selector: "#custom-loading", stages: true } });
    const idStatus = document.querySelector("#custom-loading [data-wc-status]") as HTMLElement;
    expect(idStatus.textContent).toBe(DEFAULT_LOADING_MESSAGES["runtime_prepare"]);
    byId.dispose();

    const byClass = new LoadingController({
      manifest: { selector: ".class-loading", stages: true },
    });
    const classStatus = document.querySelector(".class-loading [data-wc-status]") as HTMLElement;
    expect(classStatus.textContent).toBe(DEFAULT_LOADING_MESSAGES["runtime_prepare"]);
    byClass.dispose();

    document.body.innerHTML = `<div id="webcompy-app"></div>`;
    const missing = new LoadingController({
      manifest: { stages: true, timeout_seconds: 5 },
      appSelector: "#webcompy-app",
    });
    expect(() => {
      missing.setStage("packages");
      missing.setSub("ignored");
      missing.setBar(50);
      missing.showError("ignored");
      missing.dispose();
    }).not.toThrow();
    expect(document.getElementById("webcompy-app")?.hasAttribute("aria-busy")).toBe(false);
  });

  it("[TEST-LOADING-010] is a no-op for child controls when the loading root has no children", () => {
    document.body.innerHTML = `<div id="webcompy-loading"></div><div id="webcompy-app"></div>`;
    const ctrl = new LoadingController({
      manifest: { stages: true, timeout_seconds: 5 },
      appSelector: "#webcompy-app",
    });
    expect(() => {
      ctrl.setStage("packages");
      ctrl.setSub("nowhere");
      ctrl.setBar(80);
      ctrl.showError("nowhere");
      ctrl.dispose();
    }).not.toThrow();
  });

  it("[TEST-LOADING-011] merges manifest messages and stage ceilings over defaults", () => {
    const ctrl = new LoadingController({
      manifest: {
        stages: true,
        messages: { runtime_prepare: "Custom prep" },
        stage_ceilings: { runtime_prepare: 50, runtime_download: 70 },
      },
    });
    const status = document.querySelector("[data-wc-status]") as HTMLElement;
    const bar = document.querySelector("[data-wc-bar]") as HTMLElement;
    expect(status.textContent).toBe("Custom prep");
    ctrl.setStage("runtime_download");
    expect(bar.style.getPropertyValue("--wc-progress")).toBe("0.5");
    ctrl.setStage("packages");
    expect(bar.style.getPropertyValue("--wc-progress")).toBe("0.7");
    ctrl.dispose();
  });

  it("[TEST-LOADING-003] falls back to the fixed ceiling when manifest clears runtime_prepare ceiling", () => {
    const callbacks: FrameRequestCallback[] = [];
    vi.spyOn(window, "requestAnimationFrame").mockImplementation((cb) => {
      callbacks.push(cb);
      return callbacks.length;
    });
    const ctrl = new LoadingController({
      manifest: {
        stages: true,
        stage_ceilings: { runtime_prepare: undefined as unknown as number },
      },
    });
    expect(callbacks.length).toBe(1);
    vi.setSystemTime(Date.now() + 6000);
    callbacks[0]?.(0);
    const bar = document.querySelector("[data-wc-bar]") as HTMLElement;
    expect(Number(bar.style.getPropertyValue("--wc-progress"))).toBeCloseTo(0.485, 10);
    ctrl.dispose();
  });

  it("[TEST-LOADING-003] trickles progress with the atan easing formula at elapsed seconds", () => {
    const callbacks: FrameRequestCallback[] = [];
    vi.spyOn(window, "requestAnimationFrame").mockImplementation((cb) => {
      callbacks.push(cb);
      return callbacks.length;
    });
    const ctrl = new LoadingController({ manifest: { stages: true } });
    vi.setSystemTime(Date.now() + 6000);
    callbacks[0]?.(0);
    const bar = document.querySelector("[data-wc-bar]") as HTMLElement;
    expect(bar.style.getPropertyValue("--wc-progress")).toBe("0.175");
    expect(callbacks.length).toBe(2);
    ctrl.dispose();
  });

  it("[TEST-LOADING-003] stops trickling when root is disconnected, complete, or controller disposed", () => {
    const callbacks: FrameRequestCallback[] = [];
    const raf = vi.spyOn(window, "requestAnimationFrame").mockImplementation((cb) => {
      callbacks.push(cb);
      return callbacks.length;
    });
    const ctrl = new LoadingController({ manifest: { stages: true } });
    const bar = document.querySelector("[data-wc-bar]") as HTMLElement;
    bar.style.removeProperty("--wc-progress");
    const root = document.getElementById("webcompy-loading") as HTMLElement;
    root.remove();
    const callsBefore = raf.mock.calls.length;
    callbacks[0]?.(0);
    expect(raf.mock.calls.length).toBe(callsBefore);
    expect(bar.style.getPropertyValue("--wc-progress")).toBe("");
    ctrl.dispose();

    buildLoadingDom();
    const ctrl2 = new LoadingController({ manifest: { stages: true } });
    const root2 = document.getElementById("webcompy-loading") as HTMLElement;
    const bar2 = root2.querySelector("[data-wc-bar]") as HTMLElement;
    bar2.style.removeProperty("--wc-progress");
    root2.setAttribute("data-wc-complete", "true");
    const calls2 = raf.mock.calls.length;
    callbacks[callbacks.length - 1]?.(0);
    expect(raf.mock.calls.length).toBe(calls2);
    expect(bar2.style.getPropertyValue("--wc-progress")).toBe("");
    ctrl2.dispose();

    buildLoadingDom();
    const ctrl3 = new LoadingController({ manifest: { stages: true } });
    const bar3 = document.querySelector("[data-wc-bar]") as HTMLElement;
    bar3.style.removeProperty("--wc-progress");
    ctrl3.dispose();
    const calls3 = raf.mock.calls.length;
    callbacks[callbacks.length - 1]?.(0);
    expect(raf.mock.calls.length).toBe(calls3);
    expect(bar3.style.getPropertyValue("--wc-progress")).toBe("");
  });

  it("[TEST-LOADING-008] tolerates windows without matchMedia, requestAnimationFrame, or cancelAnimationFrame", () => {
    const bareWin = { location: { reload: vi.fn() } } as unknown as Window;
    const ctrl = new LoadingController({ doc: document, win: bareWin, manifest: { stages: true } });
    const bar = document.querySelector("[data-wc-bar]") as HTMLElement;
    expect(bar.style.getPropertyValue("--wc-progress")).toBe("");
    expect(() => ctrl.dispose()).not.toThrow();

    const rafWin = {
      location: { reload: vi.fn() },
      matchMedia: vi.fn(() => ({ matches: false })),
      requestAnimationFrame: vi.fn(() => 7),
    } as unknown as Window;
    const ctrl2 = new LoadingController({ doc: document, win: rafWin, manifest: { stages: true } });
    expect(() => ctrl2.showError("boom")).not.toThrow();
    expect(() => ctrl2.dispose()).not.toThrow();
  });

  it("[TEST-LOADING-010] cancels animation frame and disconnects the observer on dispose and showError", () => {
    const cancel = vi.spyOn(window, "cancelAnimationFrame").mockImplementation(() => undefined);
    const disconnect = vi.spyOn(MutationObserver.prototype, "disconnect");
    const ctrl = new LoadingController({ manifest: { stages: true, timeout_seconds: 10 } });
    ctrl.dispose();
    expect(cancel).toHaveBeenCalled();
    expect(disconnect).toHaveBeenCalled();
    const calls = disconnect.mock.calls.length;
    ctrl.dispose();
    expect(disconnect.mock.calls.length).toBe(calls);
  });

  it("[TEST-LOADING-010] applies mount state on DOMContentLoaded when document is still loading", () => {
    Object.defineProperty(document, "readyState", { value: "loading", configurable: true });
    try {
      const ctrl = new LoadingController({
        manifest: { stages: true },
        appSelector: "#webcompy-app",
      });
      const mount = document.getElementById("webcompy-app") as HTMLElement;
      expect(mount.hasAttribute("aria-busy")).toBe(false);
      document.dispatchEvent(new Event("DOMContentLoaded"));
      expect(mount.getAttribute("aria-busy")).toBe("true");
      expect(mount.hasAttribute("inert")).toBe(true);
      ctrl.dispose();
    } finally {
      Object.defineProperty(document, "readyState", { value: "complete", configurable: true });
    }
  });

  it("[TEST-LOADING-010] only sets aria-busy (no inert) for non-inert interaction and tolerates a missing mount", () => {
    const root = document.getElementById("webcompy-loading") as HTMLElement;
    root.setAttribute("data-wc-interaction", "push");
    const ctrl = new LoadingController({
      manifest: { stages: true },
      appSelector: "#webcompy-app",
    });
    const mount = document.getElementById("webcompy-app") as HTMLElement;
    expect(mount.getAttribute("aria-busy")).toBe("true");
    expect(mount.hasAttribute("inert")).toBe(false);
    ctrl.dispose();

    buildLoadingDom();
    expect(() =>
      new LoadingController({
        manifest: { stages: true },
        appSelector: "#does-not-exist",
      }).dispose(),
    ).not.toThrow();
  });

  it("[TEST-LOADING-009] prefers the data-wc-fade attribute over manifest fade_out_ms", () => {
    const ctrl = new LoadingController({ manifest: { stages: true, fade_out_ms: 400 } });
    const root = document.getElementById("webcompy-loading") as HTMLElement;
    expect(root.style.getPropertyValue("--wc-fade")).toBe("250ms");
    ctrl.dispose();

    document.body.innerHTML = `<div id="webcompy-loading"><div data-wc-status></div></div>`;
    const ctrl2 = new LoadingController({ manifest: { stages: true } });
    const root2 = document.getElementById("webcompy-loading") as HTMLElement;
    expect(root2.style.getPropertyValue("--wc-fade")).toBe("");
    ctrl2.dispose();
  });

  it("[TEST-LOADING-012] resets the watchdog on setStage and setSub", () => {
    const ctrl = new LoadingController({ manifest: { stages: true, timeout_seconds: 5 } });
    const timeoutEl = document.querySelector("[data-wc-timeout]") as HTMLElement;
    vi.advanceTimersByTime(4000);
    ctrl.setStage("runtime_download");
    vi.advanceTimersByTime(4000);
    expect(timeoutEl.hidden).toBe(true);
    vi.advanceTimersByTime(1000);
    expect(timeoutEl.hidden).toBe(false);
    ctrl.dispose();

    buildLoadingDom();
    const ctrl2 = new LoadingController({ manifest: { stages: true, timeout_seconds: 5 } });
    const timeoutEl2 = document.querySelector("[data-wc-timeout]") as HTMLElement;
    ctrl2.setStage("packages");
    vi.advanceTimersByTime(4000);
    ctrl2.setSub("installing");
    vi.advanceTimersByTime(4000);
    expect(timeoutEl2.hidden).toBe(true);
    vi.advanceTimersByTime(1000);
    expect(timeoutEl2.hidden).toBe(false);
    ctrl2.dispose();
  });

  it("[TEST-LOADING-012] keeps timeout hidden for zero or negative timeout_seconds", () => {
    for (const seconds of [0, -5]) {
      buildLoadingDom();
      const ctrl = new LoadingController({ manifest: { stages: true, timeout_seconds: seconds } });
      const timeoutEl = document.querySelector("[data-wc-timeout]") as HTMLElement;
      vi.advanceTimersByTime(60000);
      expect(timeoutEl.hidden).toBe(true);
      ctrl.dispose();
    }
  });

  it("[TEST-LOADING-011] shows unknown stage names as their own status without changing the ceiling", () => {
    const callbacks: FrameRequestCallback[] = [];
    vi.spyOn(window, "requestAnimationFrame").mockImplementation((cb) => {
      callbacks.push(cb);
      return callbacks.length;
    });
    const ctrl = new LoadingController({ manifest: { stages: true } });
    const status = document.querySelector("[data-wc-status]") as HTMLElement;
    ctrl.setStage("bogus_stage");
    expect(status.textContent).toBe("bogus_stage");
    vi.setSystemTime(Date.now() + 6000);
    callbacks[callbacks.length - 1]?.(0);
    const bar = document.querySelector("[data-wc-bar]") as HTMLElement;
    expect(bar.style.getPropertyValue("--wc-progress")).toBe("0.175");
    ctrl.dispose();
  });

  it("[TEST-LOADING-003] ignores setBar at or below current progress without rewriting the property", () => {
    const ctrl = new LoadingController({ manifest: { stages: true } });
    const bar = document.querySelector("[data-wc-bar]") as HTMLElement;
    const spy = vi.spyOn(bar.style, "setProperty");
    ctrl.setBar(0);
    expect(spy).not.toHaveBeenCalled();
    ctrl.setBar(35);
    expect(spy).toHaveBeenCalledTimes(1);
    ctrl.setBar(35);
    ctrl.setBar(20);
    expect(spy).toHaveBeenCalledTimes(1);
    ctrl.dispose();
  });

  it("[TEST-LOADING-010] ignores all mutations after dispose", () => {
    const ctrl = new LoadingController({ manifest: { stages: true, timeout_seconds: 5 } });
    const root = document.getElementById("webcompy-loading") as HTMLElement;
    const status = root.querySelector("[data-wc-status]") as HTMLElement;
    const sub = root.querySelector("[data-wc-substatus]") as HTMLElement;
    const bar = root.querySelector("[data-wc-bar]") as HTMLElement;
    const timeoutEl = root.querySelector("[data-wc-timeout]") as HTMLElement;
    ctrl.setStage("packages");
    ctrl.dispose();
    const statusBefore = status.textContent;
    bar.style.removeProperty("--wc-progress");
    ctrl.setStage("app_start");
    ctrl.setSub("late");
    ctrl.setBar(99);
    ctrl.showError("late error");
    expect(status.textContent).toBe(statusBefore);
    expect(sub.textContent).toBe("");
    expect(bar.style.getPropertyValue("--wc-progress")).toBe("");
    expect(timeoutEl.hidden).toBe(true);
  });

  it("[TEST-LOADING-010] showError leaves the timeout notice hidden when reload is not inside it", () => {
    document.body.innerHTML = `
      <div id="webcompy-loading">
        <div data-wc-substatus aria-hidden="true"></div>
        <div data-wc-timeout hidden></div>
        <button data-wc-reload type="button">Reload</button>
      </div>`;
    const ctrl = new LoadingController({ manifest: { stages: true, timeout_seconds: 5 } });
    ctrl.showError("fatal");
    const timeoutEl = document.querySelector("[data-wc-timeout]") as HTMLElement;
    expect(timeoutEl.hidden).toBe(true);
    vi.advanceTimersByTime(10000);
    expect(timeoutEl.hidden).toBe(true);
    ctrl.dispose();
  });

  it("[TEST-LOADING-010] removes the DOMContentLoaded listener with the exact event name on dispose", () => {
    const removeSpy = vi.spyOn(document, "removeEventListener");
    const ctrl = new LoadingController({ manifest: { stages: true } });
    ctrl.dispose();
    expect(removeSpy).toHaveBeenCalledWith("DOMContentLoaded", expect.any(Function));
  });

  it("[TEST-LOADING-010] constructs without a MutationObserver implementation", () => {
    vi.stubGlobal("MutationObserver", undefined);
    try {
      const ctrl = new LoadingController({ manifest: { stages: true } });
      const status = document.querySelector("[data-wc-status]") as HTMLElement;
      expect(status.textContent).toBe(DEFAULT_LOADING_MESSAGES["runtime_prepare"]);
      ctrl.dispose();
    } finally {
      vi.unstubAllGlobals();
    }
  });
});
