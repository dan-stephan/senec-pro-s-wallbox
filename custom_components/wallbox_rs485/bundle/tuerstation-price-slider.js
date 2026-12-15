class TuerstationPriceSlider extends HTMLElement {
  setConfig(config) {
    if (!config.entity) throw new Error('Preisgrenze benötigt eine Entität.');
    this.config = config;
    if (!this.shadowRoot) {
      this.attachShadow({mode:'open'}).innerHTML = `
        <style>
          :host{display:block}
          .control{flex-grow:2;justify-content:flex-end;align-items:center;display:flex}
          ha-slider{width:100%;max-width:200px;margin:1px var(--ha-space-2)}
          .value-space{min-width:45px}
          small{color:var(--error-color)}
        </style>
        <hui-generic-entity-row>
          <div class="control">
            <ha-slider labeled min="0" step="1" size="s" orientation="horizontal" tooltip-placement="top"></ha-slider>
            <span class="value-space" aria-hidden="true"></span>
          </div>
          <small role="status" hidden></small>
        </hui-generic-entity-row>`;
      this.row = this.shadowRoot.querySelector('hui-generic-entity-row');
      this.slider = this.shadowRoot.querySelector('ha-slider');
      this.slider.valueFormatter = value => this.options?.[Number(value)] ?? '';
      this.status = this.shadowRoot.querySelector('small');
      this.shadowRoot.querySelector('.control').addEventListener('click', event => event.stopPropagation());
      this.slider.addEventListener('change', () => this.saveOption());
    }
    this.row.config = {entity:config.entity};
    this.render();
  }

  set hass(hass) {
    this.homeAssistant = hass;
    this.render();
  }

  render() {
    if (!this.slider || !this.homeAssistant) return;
    this.row.hass = this.homeAssistant;
    const entity = this.homeAssistant.states[this.config.entity];
    this.options = entity?.attributes.options ?? [];
    const selected = this.options.indexOf(entity?.state);
    this.slider.disabled = selected < 0;
    this.slider.max = Math.max(0, this.options.length - 1);
    const name = entity?.attributes.friendly_name ?? 'Strompreis höchstens';
    this.slider.setAttribute('aria-label', name);
    Promise.resolve(this.slider.updateComplete).then(() => {
      this.slider.shadowRoot?.querySelector('[role=slider]')?.setAttribute('aria-label', name);
    });
    if (!this.slider.matches(':active') && !this.saving) this.slider.value = Math.max(0, selected);
  }


  async saveOption() {
    const option = this.options[Number(this.slider.value)];
    if (!option) return;
    this.pending = option;
    if (this.saving) return;
    this.saving = true;
    this.status.hidden = true;
    try {
      while (this.pending !== undefined) {
        const requested = this.pending;
        this.pending = undefined;
        if (requested !== this.homeAssistant.states[this.config.entity]?.state) {
          await this.homeAssistant.callService('input_select','select_option',{entity_id:this.config.entity,option:requested});
        }
      }
    } catch {
      this.pending = undefined;
      this.status.textContent = 'Preisgrenze konnte nicht gespeichert werden.';
      this.status.hidden = false;
    } finally {
      this.saving = false;
      this.render();
    }
  }
}

if (!customElements.get('tuerstation-price-slider')) {
  customElements.define('tuerstation-price-slider', TuerstationPriceSlider);
}
