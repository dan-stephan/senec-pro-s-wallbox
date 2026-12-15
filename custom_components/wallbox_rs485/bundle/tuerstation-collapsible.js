class TuerstationCollapsible extends HTMLElement {
  setConfig(config) {
    if (!config.card) throw new Error('Eine eingebettete Karte ist erforderlich.');
    this.config = config;
    if (!this.shadowRoot) {
      this.attachShadow({mode:'open'}).innerHTML = `
        <style>
          details { padding: 0 0 4px; }
          summary { cursor: pointer; min-height: 44px; line-height: 44px;
            padding: 0 16px; font-weight: 500; border-radius: var(--ha-card-border-radius, 12px);
            background: var(--ha-card-background, var(--card-background-color)); }
          summary:focus-visible { outline: 2px solid var(--primary-color); outline-offset: -2px; }
          .content { padding-top: 8px; }
        </style>
        <details><summary></summary><div class="content"></div></details>`;
    }
    this.shadowRoot.querySelector('summary').textContent = config.title ?? 'Expertenmodus';
    const contents = this.shadowRoot.querySelector('.content');
    contents.replaceChildren();
    this.card = undefined;
    window.loadCardHelpers().then(helpers => {
      if (this.config !== config) return;
      this.card = helpers.createCardElement(config.card);
      if (this._hass) this.card.hass = this._hass;
      contents.append(this.card);
    }).catch(() => {
      if (this.config === config) contents.textContent = 'Einstellungen konnten nicht geladen werden.';
    });
  }

  set hass(hass) {
    this._hass = hass;
    if (this.card) this.card.hass = hass;
  }

  getCardSize() {
    return 1;
  }
}
if (!customElements.get('tuerstation-collapsible')) {
  customElements.define('tuerstation-collapsible', TuerstationCollapsible);
}
