import { describe, expect, it } from "vitest";
import "./index.ts";

describe("gamesfree-panel", () => {
  it("registers custom element and renders shell", async () => {
    const el = document.createElement("gamesfree-panel") as any;
    document.body.appendChild(el);
    await el.updateComplete;
    expect(el.shadowRoot?.querySelector("ha-panel-shell")).not.toBeNull();
    el.remove();
  });
});
