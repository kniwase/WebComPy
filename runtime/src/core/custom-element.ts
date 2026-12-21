import type { CustomElementBinding, CustomElementLifecycleCallback } from "./types";

interface BridgeConstructor extends CustomElementConstructor {
  webcompyDefinitionKey?: string;
}

interface BridgeElement extends HTMLElement {
  __webcompyBinding?: CustomElementBinding;
}

export function defineCustomElement(
  name: string,
  observedAttrs: readonly string[],
  definitionKey: string,
  callback?: CustomElementLifecycleCallback,
  registry: CustomElementRegistry = customElements,
): CustomElementConstructor {
  const existing = registry.get(name) as BridgeConstructor | undefined;
  if (existing !== undefined) {
    if (existing.webcompyDefinitionKey === definitionKey) {
      return existing;
    }
    throw new Error(`Custom element '${name}' is already defined with conflicting definition key`);
  }

  const observed = [...observedAttrs];

  class WebComPyBridgeElement extends HTMLElement {
    static readonly observedAttributes = observed;
    static readonly webcompyDefinitionKey = definitionKey;

    private dispatch(
      code: 1 | 2 | 3,
      attrName?: string,
      oldValue?: string | null,
      newValue?: string | null,
    ): void {
      const binding = (this as BridgeElement).__webcompyBinding;
      if (binding && typeof binding.notify === "function") {
        if (code === 3) {
          binding.notify(code, attrName, oldValue, newValue);
        } else {
          binding.notify(code);
        }
        return;
      }
      if (typeof callback === "function") {
        if (code === 3) {
          callback(code, attrName, oldValue, newValue);
        } else {
          callback(code);
        }
      }
    }

    connectedCallback(): void {
      this.dispatch(1);
    }

    disconnectedCallback(): void {
      this.dispatch(2);
    }

    attributeChangedCallback(
      attrName: string,
      oldValue: string | null,
      newValue: string | null,
    ): void {
      this.dispatch(3, attrName, oldValue, newValue);
    }
  }

  registry.define(name, WebComPyBridgeElement);
  return WebComPyBridgeElement;
}
