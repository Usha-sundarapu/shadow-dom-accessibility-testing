/* Q3 Testbed custom elements.
   Each shadow host receives an obfuscated, regenerated class string on every
   page load. Target identification must NOT depend on these classes.
*/
(function () {
  // Generate a fresh obfuscated class string per reload.
  function obf() {
    const n = Math.random().toString(36).slice(2, 11) + Math.random().toString(36).slice(2, 11);
    return "x" + n;
  }

  // Level-3 deep target button (inside an open shadow root chain).
  class XItemCard extends HTMLElement {
    connectedCallback() {
      this.classList.add(obf(), obf());
      const root = this.attachShadow({ mode: "open" });
      const btn = document.createElement("button");
      btn.setAttribute("data-testid", "deep-target");
      btn.setAttribute("aria-label", "Approve transfer request");
      btn.setAttribute("role", "button");
      btn.textContent = "Approve"; // text is present but locator must not rely on it
      const span = document.createElement("span");
      span.className = obf();
      span.textContent = "Status: pending";
      root.appendChild(span);
      root.appendChild(btn);
      btn.addEventListener("click", () => {
        this.dispatchEvent(new CustomEvent("target-activated", { bubbles: true }));
      });
    }
  }

  // Level-2 section host (open root) wrapping item card.
  class XNavSection extends HTMLElement {
    connectedCallback() {
      this.classList.add(obf(), obf());
      const root = this.attachShadow({ mode: "open" });
      const card = document.createElement("x-item-card");
      card.classList.add(obf());
      root.appendChild(card);
    }
  }

  // Level-1 app shell (open root) wrapping nav section.
  class XAppShell extends HTMLElement {
    connectedCallback() {
      this.classList.add(obf(), obf());
      const root = this.attachShadow({ mode: "open" });
      const section = document.createElement("x-nav-section");
      section.classList.add(obf());
      root.appendChild(section);
    }
  }

  // Closed-root vault: NOT pierceable by ordinary page JS or external CDP.
  class XClosedVault extends HTMLElement {
    connectedCallback() {
      this.classList.add(obf(), obf());
      const root = this.attachShadow({ mode: "closed" });
      const btn = document.createElement("button");
      btn.setAttribute("data-testid", "closed-target");
      btn.setAttribute("aria-label", "Reveal secret");
      btn.textContent = "Reveal";
      root.appendChild(btn);
    }
  }

  // ARIA live alert region (assertive) updated dynamically.
  class XAlertHost extends HTMLElement {
    connectedCallback() {
      this.classList.add(obf());
      const root = this.attachShadow({ mode: "open" });
      const region = document.createElement("div");
      region.setAttribute("aria-live", "assertive");
      region.setAttribute("role", "alert");
      region.className = obf();
      region.textContent = "Initial alert: ready";
      root.appendChild(region);
      this._region = region;
    }
    setAlert(msg) {
      if (this._region) this._region.textContent = msg;
    }
  }

  customElements.define("x-app-shell", XAppShell);
  customElements.define("x-nav-section", XNavSection);
  customElements.define("x-item-card", XItemCard);
  customElements.define("x-closed-vault", XClosedVault);
  customElements.define("x-alert-host", XAlertHost);

  // Expose a helper to update the live alert region for tests.
  window.__setLiveAlert = function (msg) {
    const h = document.querySelector("x-alert-host");
    if (h && h.setAlert) h.setAlert(msg);
  };
})();
