/* Dashboard and cards of Roborock Vision. English and French, in the language of the user.
 *   strategy  custom:roborock-vision              the whole dashboard
 *   card      custom:roborock-map-card            map with rooms and detected objects   (vacuum)
 *   card      custom:roborock-live-view-card      live video with arrows to drive       (entity)
 *   card      custom:roborock-start-card          start, pause or resume                (vacuum)
 *   card      custom:roborock-choice-card         buttons for a mode or the suction     (entity)
 */
const DOMAIN = "roborock_vision";
const REPEAT = 400; // ms between two moves; each one lasts 700 ms, then the vacuum stops by itself
const KEYS = { ArrowUp: "forward", ArrowLeft: "left", ArrowRight: "right" };
const TEXTS = {
  en: {
    title: "Live camera", forward: "Move forward", left: "Turn left", right: "Turn right", dock: "Return to dock", close: "Close",
    hint: "Hold an arrow to move the vacuum.", preparing: "The vacuum is getting ready…", docking: "The vacuum is returning to its dock.",
    move_failed: "Unable to move: ", dock_failed: "Unable to return to the dock: ", unavailable: "Camera unavailable",
    map: "Map: touch a room or an object", commands: "Controls", mode: "Cleaning mode", suction: "Suction", station: "Dock",
    status: "Status", clean_percent: "Progress", dirty_box_full: "Dirty water", clean_box_empty: "Clean water", mop_intensity: "Water flow",
    cleanings: "Cleaning history", maintenance: "Maintenance and settings", clean_all: "Clean everywhere", pause: "Pause", resume: "Resume",
    ask_all: "Start cleaning all the rooms?", ask_room: "Start cleaning: ", start: "Start", cancel: "Cancel", failed: "Unable to start: ",
    no_map: "Map unavailable", map_failed: "Map unavailable: ", loading: "Asking the vacuum for the photo…", no_photo: "No photo for this object.", photo_failed: "Photo unavailable: ",
    confidence: "Confidence: ", ignored: "Ignored in the Roborock app", unknown: "Unknown object, type ", no_vacuum: "No vacuum found. Check that the Roborock and Roborock Vision integrations are running.",
    cable: "Cable", pet_waste: "Pet waste", shoes: "Shoes", pedestal: "Pedestal", power_strip: "Power strip", scale: "Scale", fabric: "Fabric or paper",
    obstacle: "Unidentified obstacle", dustpan: "Dustpan", furniture: "Furniture with a crossbar", pet: "Pet", mirror: "Floor mirror", plant: "Plant",
    hanger: "Hanger", plastic_bag: "Plastic bag", bag: "Bag", card: "Card",
    d_dashboard: "Map, controls, live video, dock and maintenance of your Roborock vacuums",
    d_map: "Map of a Roborock vacuum: rooms to clean and detected objects with their photo", d_live: "Live video of a Roborock vacuum, with arrows to drive it",
  },
  fr: {
    title: "Caméra en direct", forward: "Avancer", left: "Tourner à gauche", right: "Tourner à droite", dock: "Retour à la base", close: "Fermer",
    hint: "Maintenir une flèche pour déplacer le robot.", preparing: "Le robot se prépare…", docking: "Le robot retourne à sa base.",
    move_failed: "Déplacement impossible : ", dock_failed: "Retour à la base impossible : ", unavailable: "Caméra indisponible",
    map: "Carte : toucher une pièce ou un objet", commands: "Commandes", mode: "Mode de nettoyage", suction: "Aspiration", station: "Station",
    status: "État", clean_percent: "Progression", dirty_box_full: "Eau sale", clean_box_empty: "Eau propre", mop_intensity: "Débit d'eau",
    cleanings: "Nettoyages", maintenance: "Entretien et réglages", clean_all: "Nettoyer partout", pause: "Pause", resume: "Reprendre",
    ask_all: "Lancer le nettoyage de toutes les pièces ?", ask_room: "Lancer le nettoyage : ", start: "Lancer", cancel: "Annuler", failed: "Démarrage impossible : ",
    no_map: "Carte indisponible", map_failed: "Carte indisponible : ", loading: "Récupération de la photo auprès du robot…", no_photo: "Pas de photo pour cet objet.", photo_failed: "Photo indisponible : ",
    confidence: "Certitude : ", ignored: "Ignoré dans l'application Roborock", unknown: "Objet inconnu, type ", no_vacuum: "Aucun robot trouvé. Vérifiez que les intégrations Roborock et Roborock Vision sont démarrées.",
    cable: "Câble", pet_waste: "Déjection d'animal", shoes: "Chaussures", pedestal: "Socle", power_strip: "Multiprise", scale: "Balance", fabric: "Tissu ou papier",
    obstacle: "Obstacle non identifié", dustpan: "Pelle", furniture: "Meuble à traverse", pet: "Animal", mirror: "Miroir au sol", plant: "Plante",
    hanger: "Cintre", plastic_bag: "Sac plastique", bag: "Sac", card: "Carte",
    d_dashboard: "Carte, commandes, vidéo en direct, station et entretien de vos robots Roborock",
    d_map: "Carte d'un robot Roborock : pièces à nettoyer et objets détectés avec leur photo", d_live: "Vidéo en direct d'un robot Roborock, avec des flèches pour le piloter",
  },
};
const OBJECTS = {
  0: "cable", 1: "pet_waste", 2: "shoes", 3: "pedestal", 4: "pedestal", 5: "power_strip", 9: "scale", 10: "fabric", 18: "obstacle",
  25: "dustpan", 26: "furniture", 27: "furniture", 34: "fabric", 42: "obstacle", 48: "cable", 49: "pet", 50: "pet", 51: "fabric",
  54: "mirror", 65: "plant", 66: "fabric", 67: "hanger", 69: "plastic_bag", 70: "bag", 81: "card",
};
const OBJECT_ICONS = {
  cable: "mdi:power-plug", pet_waste: "mdi:emoticon-poop", shoes: "mdi:shoe-sneaker", pedestal: "mdi:lamp", power_strip: "mdi:power-socket-eu",
  scale: "mdi:scale-bathroom", fabric: "mdi:tshirt-crew", obstacle: "mdi:help", dustpan: "mdi:broom", furniture: "mdi:table-furniture", pet: "mdi:paw",
  mirror: "mdi:mirror", plant: "mdi:flower", hanger: "mdi:hanger", plastic_bag: "mdi:shopping", bag: "mdi:shopping", card: "mdi:card",
};
const CHOICE_ICONS = {
  vac_and_mop: "mdi:robot-vacuum", vac_then_mop: "mdi:debug-step-over", vacuum: "mdi:vacuum", mop: "mdi:water", smart_mode: "mdi:auto-fix", custom: "mdi:tune",
  off: "mdi:fan-off", gentle: "mdi:fan-speed-1", quiet: "mdi:fan-speed-1", balanced: "mdi:fan-speed-2", turbo: "mdi:fan-speed-3", max: "mdi:fan", max_plus: "mdi:fan-plus",
};
const text = (hass, key) => (TEXTS[(hass?.locale?.language || navigator.language).split("-")[0]] || TEXTS.en)[key];

// Error in the language of the user when Home Assistant knows its translation.
async function errorText(hass, e) {
  if (e?.translation_key && e.translation_domain) {
    try {
      const localize = await hass.loadBackendTranslation("exceptions", e.translation_domain);
      const message = localize(`component.${e.translation_domain}.exceptions.${e.translation_key}.message`, e.translation_placeholders || {});
      if (message) return message;
    } catch (_) { /* the English message below is good enough */ }
  }
  return e?.message || String(e);
}

const BUTTON = `
  button { font: inherit; cursor: pointer; border: none; }
  .pill { padding: 10px 18px; border-radius: 20px; background: var(--secondary-background-color, #eee); color: var(--primary-text-color, #000); }
  .main { background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); }
  dialog { border: none; border-radius: 16px; padding: 16px; box-sizing: border-box; background: var(--card-background-color, #fff); color: var(--primary-text-color, #000); }
  dialog::backdrop { background: rgba(0,0,0,.6); }`;

const element = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
};
const icon = (name) => { const i = document.createElement("ha-icon"); i.icon = name; return i; };

// Asks before starting, then starts. The error, if any, is shown in the same window.
function askAndClean(root, hass, vacuum, question, rooms) {
  const message = element("p", { textContent: question });
  const cancel = element("button", { className: "pill", textContent: text(hass, "cancel") });
  const start = element("button", { className: "pill main", textContent: text(hass, "start") });
  const buttons = element("div", {}, cancel, start);
  buttons.style.cssText = "display:flex;justify-content:flex-end;gap:12px;margin-top:16px";
  message.style.cssText = "margin:0;font-size:16px";
  const d = element("dialog", {}, message, buttons);
  d.style.maxWidth = "min(92vw,420px)";
  d.addEventListener("close", () => d.remove());
  d.addEventListener("click", (e) => { if (e.target === d) d.close(); });
  cancel.addEventListener("click", () => d.close());
  start.addEventListener("click", async () => {
    start.disabled = true;
    try {
      await hass.callService(DOMAIN, "clean", { entity_id: vacuum, rooms }, undefined, false);
      d.close();
    } catch (e) {
      message.textContent = text(hass, "failed") + (await errorText(hass, e));
      start.disabled = false;
    }
  });
  root.append(d);
  d.showModal();
}

const vacuumForm = () => ({ schema: [{ name: "vacuum", required: true, selector: { entity: { filter: { integration: "roborock", domain: "vacuum" } } } }] });
const firstVacuum = (hass) => ({ vacuum: Object.keys(hass.entities || {}).find((id) => id.startsWith("vacuum.") && hass.entities[id].platform === "roborock") || "vacuum.my_vacuum" });
function needVacuum(config) {
  if (!config.vacuum?.startsWith("vacuum.")) throw new Error('Set a vacuum in "vacuum"');
}

class RoborockMapCard extends HTMLElement {
  setConfig(config) {
    needVacuum(config);
    this._config = config;
    if (this.shadowRoot) return;
    this.attachShadow({ mode: "open" }).innerHTML = `<style>${BUTTON}
      ha-card { overflow: hidden; }
      #zone { position: relative; }
      #zone[hidden], #empty[hidden], #zone img[hidden] { display: none; }
      #zone img { display: block; width: 100%; }
      #empty { padding: 16px; color: var(--secondary-text-color, #666); }
      .room, .object { position: absolute; transform: translate(-50%, -50%); color: #fff; }
      .room { padding: 4px 8px; border-radius: 12px; background: rgba(0,0,0,.6); font-weight: 500; font-size: clamp(9px, 2.6vw, 14px); white-space: nowrap; }
      .object { width: 26px; height: 26px; padding: 0; border: 2px solid #fff; border-radius: 50%; background: #37474f; display: flex; align-items: center;
        justify-content: center; box-shadow: 0 1px 4px rgba(0,0,0,.5); --mdc-icon-size: 16px; }
      .object::after { content: ""; position: absolute; inset: -6px; border-radius: 50%; }
      .pet { background: #d81b60; z-index: 1; }
      .ignored { opacity: .55; }
      #object { width: min(92vw, 520px); }
      h2 { margin: 0 0 4px; font-size: 20px; font-weight: 500; }
      #detail { margin: 0 0 12px; color: var(--secondary-text-color, #666); }
      #photo img { display: block; width: 100%; max-height: 65vh; object-fit: contain; border-radius: 8px; }
      #close { display: block; margin: 12px 0 0 auto; }
    </style><ha-card><div id="empty" hidden></div><div id="zone"><img hidden alt=""><div id="marks"></div></div></ha-card>
    <dialog id="object" aria-labelledby="kind"><h2 id="kind"></h2><p id="detail"></p><div id="photo"></div><button id="close" class="pill main"></button></dialog>`;
    const d = this._$("#object");
    this._$("#close").addEventListener("click", () => d.close());
    d.addEventListener("click", (e) => { if (e.target === d) d.close(); });
  }

  _$(selector) { return this.shadowRoot.querySelector(selector); }

  set hass(hass) {
    const before = this._hass;
    this._hass = hass;
    // The state of a map image is the time it was drawn: any new drawing may move things.
    const device = hass.entities?.[this._config.vacuum]?.device_id;
    const images = Object.keys(hass.states).filter((id) => id.startsWith("image.") && device && hass.entities[id]?.device_id === device);
    const key = JSON.stringify([images.map((id) => hass.states[id].state), hass.states[this._config.vacuum]?.state === "unavailable", hass.locale?.language]);
    if (key !== this._key) {
      this._key = key;
      this._load();
    }
    if (before && this._image) this._show();
  }

  connectedCallback() { if (this._failed && this._hass) this._load(); }
  disconnectedCallback() { clearTimeout(this._retry); }

  async _load() {
    const key = this._key;
    clearTimeout(this._retry);
    let map;
    try {
      map = await this._hass.callWS({ type: `${DOMAIN}/map`, entity_id: this._config.vacuum });
      this._failed = false;
    } catch (e) {
      const message = text(this._hass, "map_failed") + (await errorText(this._hass, e));
      if (key !== this._key) return;
      this._failed = true;
      this._$("#empty").textContent = message;
      this._$("#empty").hidden = false;
      // Home Assistant or the vacuum may still be starting.
      if (this.isConnected) this._retry = setTimeout(() => this._load(), 30000);
      return;
    }
    if (key !== this._key) return;
    this._image = map.image;
    this._show();
    const at = (node, place) => { node.style.left = `${place.left}%`; node.style.top = `${place.top}%`; return node; };
    this._$("#marks").replaceChildren(
      ...map.rooms.map((room) => {
        const b = at(element("button", { className: "room", textContent: room.name }), room);
        b.addEventListener("click", () => askAndClean(this.shadowRoot, this._hass, this._config.vacuum, `${text(this._hass, "ask_room")}${room.name}`, [room.id]));
        return b;
      }),
      ...map.objects.map((object) => {
        const kind = OBJECTS[object.type];
        const name = kind ? text(this._hass, kind) : text(this._hass, "unknown") + object.type;
        const b = at(element("button", { className: `object${kind === "pet" ? " pet" : ""}${object.ignored ? " ignored" : ""}`, title: name }, icon(OBJECT_ICONS[kind] || "mdi:help")), object);
        b.setAttribute("aria-label", name);
        b.addEventListener("click", () => this._openObject(object, name));
        return b;
      }),
    );
  }

  _show() {
    const picture = this._hass.states[this._image]?.attributes.entity_picture;
    const img = this._$("#zone img");
    img.hidden = !picture;
    this._$("#zone").hidden = !picture;
    this._$("#empty").hidden = !!picture;
    this._$("#empty").textContent = picture ? "" : text(this._hass, "no_map");
    if (!picture) return;
    const url = `${picture}${picture.includes("?") ? "&" : "?"}state=${encodeURIComponent(this._hass.states[this._image].state)}`;
    if (img.getAttribute("src") !== url) img.src = url;
  }

  async _openObject(object, name) {
    const request = (this._request = {});
    const hass = this._hass;
    this._$("#kind").textContent = name;
    this._$("#detail").textContent = [object.confidence ? `${text(hass, "confidence")}${object.confidence} %` : "", object.ignored ? text(hass, "ignored") : ""].filter(Boolean).join(" · ");
    this._$("#close").textContent = text(hass, "close");
    this._$("#photo").textContent = text(hass, object.photo ? "loading" : "no_photo");
    this._$("#object").showModal();
    if (!object.photo) return;
    try {
      const answer = await hass.callWS({ type: `${DOMAIN}/photo`, entity_id: this._config.vacuum, photo: object.photo });
      if (request === this._request) this._$("#photo").replaceChildren(element("img", { src: answer.image, alt: name }));
    } catch (e) {
      const message = text(hass, "photo_failed") + (await errorText(hass, e));
      if (request === this._request) this._$("#photo").textContent = message;
    }
  }

  static getConfigForm() { return vacuumForm(); }
  static getStubConfig(hass) { return firstVacuum(hass); }
  getCardSize() { return 8; }
  getGridOptions() { return { columns: "full" }; }
}

class RoborockStartCard extends HTMLElement {
  setConfig(config) {
    needVacuum(config);
    this._config = config;
    if (this.shadowRoot) return;
    this.attachShadow({ mode: "open" }).innerHTML = `<style>${BUTTON}
      #go { width: 100%; height: 56px; display: flex; align-items: center; justify-content: center; gap: 12px; font-weight: 500; border-radius: var(--ha-card-border-radius, 12px); }
      #go:disabled { opacity: .5; cursor: default; }
      #error { margin: 8px 16px; color: var(--error-color, #db4437); }
    </style><ha-card><button id="go" class="main"><ha-icon></ha-icon><span></span></button><p id="error" hidden></p></ha-card>`;
    this.shadowRoot.querySelector("#go").addEventListener("click", () => this._go());
  }

  set hass(hass) {
    this._hass = hass;
    const state = hass.states[this._config.vacuum]?.state;
    this._action = state === "cleaning" ? "pause" : state === "paused" ? "resume" : "clean_all";
    const b = this.shadowRoot.querySelector("#go");
    b.disabled = !state || state === "unavailable";
    b.querySelector("ha-icon").icon = this._action === "pause" ? "mdi:pause" : "mdi:play";
    b.querySelector("span").textContent = text(hass, this._action);
  }

  async _go() {
    const error = this.shadowRoot.querySelector("#error");
    error.hidden = true;
    if (this._action === "clean_all") {
      askAndClean(this.shadowRoot, this._hass, this._config.vacuum, text(this._hass, "ask_all"), []);
      return;
    }
    try {
      await this._hass.callService("vacuum", this._action === "pause" ? "pause" : "start", {}, { entity_id: this._config.vacuum }, false);
    } catch (e) {
      error.textContent = await errorText(this._hass, e);
      error.hidden = false;
    }
  }

  static getConfigForm() { return vacuumForm(); }
  static getStubConfig(hass) { return firstVacuum(hass); }
  getCardSize() { return 1; }
  getGridOptions() { return { columns: "full" }; }
}

class RoborockChoiceCard extends HTMLElement {
  setConfig(config) {
    if (!/^(select|vacuum)\./.test(config.entity || "")) throw new Error('Set a selector or a vacuum in "entity"');
    this._config = config;
    if (this.shadowRoot) return;
    this.attachShadow({ mode: "open" }).innerHTML = `<style>${BUTTON}
      #choices { display: grid; gap: 8px; }
      #choices button { display: flex; align-items: center; justify-content: center; gap: 8px; min-height: 40px; padding: 8px 4px; font-size: 13px; color: var(--primary-text-color);
        background: var(--ha-card-background, var(--card-background-color, #fff)); border: 1px solid var(--ha-card-border-color, var(--divider-color, #e0e0e0));
        border-radius: var(--ha-card-border-radius, 12px); --mdc-icon-size: 22px; overflow: hidden; }
      #choices.small button { flex-direction: column; gap: 4px; font-size: 12px; }
      #choices ha-icon { color: var(--secondary-text-color); }
      #choices button.active, #choices .active ha-icon { background: var(--primary-color); color: var(--text-primary-color, #fff); }
      #choices button:disabled { opacity: .6; cursor: default; }
      #error { margin: 8px 0 0; color: var(--error-color, #db4437); }
    </style><div id="choices"></div><p id="error" hidden></p>`;
  }

  set hass(hass) {
    this._hass = hass;
    const state = hass.states[this._config.entity];
    const fan = this._config.entity.startsWith("vacuum.");
    const options = (fan ? state?.attributes.fan_speed_list?.filter((o) => CHOICE_ICONS[o] && !["off", "smart_mode", "custom"].includes(o)) : state?.attributes.options) || [];
    const current = this._pending || (fan ? state?.attributes.fan_speed : state?.state);
    const key = JSON.stringify([options, current, this._pending, state?.state === "unavailable", hass.locale?.language]);
    if (key === this._key) return;
    this._key = key;
    const zone = this.shadowRoot.querySelector("#choices");
    const columns = this._config.columns || (fan ? Math.max(options.length, 1) : 2);
    zone.className = columns > 3 ? "small" : "";
    zone.style.gridTemplateColumns = `repeat(${columns}, minmax(0, 1fr))`;
    zone.replaceChildren(...options.map((option) => {
      const name = fan ? hass.formatEntityAttributeValue(state, "fan_speed", option) : hass.formatEntityState(state, option);
      const b = element("button", { className: option === current ? "active" : "", disabled: !!this._pending || state.state === "unavailable" }, icon(CHOICE_ICONS[option] || "mdi:circle-medium"), element("span", { textContent: name }));
      b.setAttribute("aria-pressed", option === current);
      b.addEventListener("click", () => this._choose(option, fan));
      return b;
    }));
  }

  async _choose(option, fan) {
    const error = this.shadowRoot.querySelector("#error");
    error.hidden = true;
    this._pending = option;
    this.hass = this._hass;
    try {
      await this._hass.callService(...(fan ? ["vacuum", "set_fan_speed", { fan_speed: option }] : ["select", "select_option", { option }]), { entity_id: this._config.entity }, false);
    } catch (e) {
      error.textContent = await errorText(this._hass, e);
      error.hidden = false;
    } finally {
      this._pending = undefined;
      this.hass = this._hass;
    }
  }

  static getConfigForm() {
    return { schema: [{ name: "entity", required: true, selector: { entity: { filter: [{ domain: "select" }, { domain: "vacuum", integration: "roborock" }] } } }, { name: "columns", selector: { number: { min: 1, max: 6, mode: "box" } } }] };
  }
  static getStubConfig(hass) { return { entity: firstVacuum(hass).vacuum }; }
  getCardSize() { return 2; }
  getGridOptions() { return { columns: "full" }; }
}

class RoborockLiveViewCard extends HTMLElement {
  setConfig(config) {
    if (!config.entity?.startsWith("camera.")) throw new Error("Set a camera in \"entity\"");
    this._config = config;
    this._found = undefined;
    if (this.shadowRoot) return;
    const arrow = (d, icon) => `<button class="arrow" data-direction="${d}"><ha-icon icon="${icon}"></ha-icon></button>`;
    this.attachShadow({ mode: "open" }).innerHTML = `<style>
      button { font: inherit; cursor: pointer; border: none; }
      #open { width: 100%; height: 56px; display: flex; align-items: center; gap: 12px; padding: 0 16px; background: none;
        color: var(--primary-text-color); font-weight: 500; }
      #open:disabled { opacity: .5; cursor: default; }
      #bottom button[hidden] { display: none; }
      #close { margin-left: auto; }
      #open ha-icon { color: var(--primary-color); }
      dialog { border: none; border-radius: 16px; padding: 12px; box-sizing: border-box; width: min(96vw, 900px); max-height: 96vh;
        background: var(--card-background-color, #fff); color: var(--primary-text-color, #000); }
      dialog::backdrop { background: rgba(0,0,0,.7); }
      #video { min-height: 120px; max-width: calc((96vh - 250px) * 16 / 9); margin: 0 auto; border-radius: 8px; overflow: hidden; background: #000; }
      #message { min-height: 20px; margin: 8px 0; text-align: center; color: var(--secondary-text-color, #666); }
      #arrows { display: grid; grid-template: 72px / 72px 72px 72px; gap: 20px; justify-content: center; }
      .arrow { border-radius: 50%; color: var(--text-primary-color, #fff); background: var(--primary-color, #03a9f4); --mdc-icon-size: 36px;
        touch-action: none; user-select: none; -webkit-user-select: none; -webkit-touch-callout: none; }
      .arrow ha-icon { pointer-events: none; }
      .arrow.pressed { filter: brightness(.75); transform: scale(.95); }
      #bottom { display: flex; justify-content: space-between; gap: 12px; margin-top: 12px; }
      #bottom button { display: flex; align-items: center; gap: 8px; padding: 10px 18px; border-radius: 20px; --mdc-icon-size: 20px;
        background: var(--secondary-background-color, #eee); color: var(--primary-text-color, #000); }
    </style>
    <ha-card><button id="open"><ha-icon icon="mdi:video"></ha-icon><span id="name"></span></button></ha-card>
    <dialog aria-labelledby="name"><div id="video"></div><p id="message" role="status"></p>
      <div id="arrows">${arrow("left", "mdi:arrow-left-top-bold")}${arrow("forward", "mdi:arrow-up-bold")}${arrow("right", "mdi:arrow-right-top-bold")}</div>
      <div id="bottom"><button id="dock"><ha-icon icon="mdi:home-import-outline"></ha-icon><span></span></button>
        <button id="close"></button></div></dialog>`;
    const $ = (s) => this.shadowRoot.querySelector(s);
    const d = $("dialog");
    $("#open").addEventListener("click", () => this._open());
    $("#close").addEventListener("click", () => d.close());
    $("#dock").addEventListener("click", () => this._dock());
    d.addEventListener("click", (e) => { if (e.target === d) d.close(); });
    d.addEventListener("close", () => this._close());
    this.shadowRoot.querySelectorAll(".arrow").forEach((b) => {
      b.addEventListener("pointerdown", (e) => {
        if (e.button) return;
        e.preventDefault();
        b.setPointerCapture(e.pointerId);
        this._press(b.dataset.direction);
      });
      for (const end of ["pointerup", "pointercancel", "lostpointercapture"]) b.addEventListener(end, () => this._release(b.dataset.direction));
      b.addEventListener("contextmenu", (e) => e.preventDefault());
    });
    d.addEventListener("keydown", (e) => {
      if (!KEYS[e.key]) return;
      e.preventDefault();
      if (!e.repeat) this._press(KEYS[e.key]);
    });
    d.addEventListener("keyup", (e) => KEYS[e.key] && this._release(KEYS[e.key]));
    this._onRelease = () => this._release();
  }

  set hass(hass) {
    const language = this._hass?.locale?.language;
    this._hass = hass;
    if (!this._translated || hass.locale?.language !== language) this._translate();
    this._update();
    if (this._stream) this._stream.hass = hass;
  }

  connectedCallback() {
    window.addEventListener("blur", this._onRelease);
    document.addEventListener("visibilitychange", this._onRelease);
  }

  disconnectedCallback() {
    window.removeEventListener("blur", this._onRelease);
    document.removeEventListener("visibilitychange", this._onRelease);
    this._close();
  }

  _translate() {
    this._translated = true;
    const $ = (s) => this.shadowRoot.querySelector(s);
    this.shadowRoot.querySelectorAll(".arrow").forEach((b) => {
      b.title = text(this._hass, b.dataset.direction);
      b.setAttribute("aria-label", b.title);
    });
    $("#dock span").textContent = text(this._hass, "dock");
    $("#close").textContent = text(this._hass, "close");
  }

  _update() {
    const state = this._hass.states[this._config.entity]?.state;
    const missing = !state || state === "unavailable";
    const $ = (s) => this.shadowRoot.querySelector(s);
    const name = missing ? text(this._hass, "unavailable") : this._config.name || text(this._hass, "title");
    if ($("#name").textContent !== name) $("#name").textContent = name;
    $("#open").disabled = missing;
    $("#dock").hidden = !this._vacuum();
  }

  _vacuum() { return this._config.vacuum || this._found; }

  // The vacuum that has this camera, unless the card names one.
  async _find() {
    if (this._vacuum()) return;
    const { vacuums } = await this._hass.callWS({ type: `${DOMAIN}/vacuums` }).catch(() => ({ vacuums: [] }));
    this._found = vacuums.find((v) => v.entities.camera === this._config.entity)?.entities.vacuum;
    this._update();
  }

  static getStubConfig(hass) {
    const entity = Object.keys(hass.entities || {}).find((id) => id.startsWith("camera.") && hass.entities[id].platform === "roborock_vision");
    return { entity: entity || "camera.my_vacuum_camera" };
  }

  static getConfigForm() {
    return {
      schema: [
        { name: "entity", required: true, selector: { entity: { filter: { integration: "roborock_vision", domain: "camera" } } } },
        { name: "vacuum", selector: { entity: { filter: { domain: "vacuum" } } } },
        { name: "name", selector: { text: {} } },
      ],
    };
  }

  getCardSize() { return 1; }
  getGridOptions() { return { columns: "full", rows: 1 }; }

  _message(message) { this.shadowRoot.querySelector("#message").textContent = message; }

  async _open() {
    const d = this.shadowRoot.querySelector("dialog");
    this._message(text(this._hass, "hint"));
    d.showModal();
    this._find();
    const stream = (await window.loadCardHelpers()).createCardElement({
      type: "picture-entity", entity: this._config.entity, camera_view: "live", show_name: false, show_state: false,
      aspect_ratio: "16:9", tap_action: { action: "none" }, hold_action: { action: "none" },
    });
    if (!d.open) return;
    stream.hass = this._hass;
    this._stream = stream;
    this.shadowRoot.querySelector("#video").replaceChildren(stream);
  }

  _close() {
    this._release();
    this._stream = undefined;
    this._ready = false;
    // Removing the video closes the session: Home Assistant then stops the camera and the driving.
    this.shadowRoot?.querySelector("#video").replaceChildren();
  }

  async _dock() {
    const button = this.shadowRoot.querySelector("#dock");
    this._release();
    button.disabled = true;
    this._message("");
    try {
      // Leave the remote control mode first; does nothing when it was not active.
      await this._hass.callWS({ type: "roborock_vision/drive", entity_id: this._config.entity, direction: "end" }).catch(() => {});
      this._ready = false;
      await this._hass.callService("vacuum", "return_to_base", {}, { entity_id: this._vacuum() }, false);
      this._message(text(this._hass, "docking"));
    } catch (e) {
      this._message(text(this._hass, "dock_failed") + (await errorText(this._hass, e)));
    } finally {
      button.disabled = false;
    }
  }

  _highlight() {
    this.shadowRoot.querySelectorAll(".arrow").forEach((b) => b.classList.toggle("pressed", b.dataset.direction === this._direction));
  }

  _release(direction) {
    if (direction && direction !== this._direction) return;
    this._direction = undefined;
    if (this.shadowRoot) this._highlight();
  }

  async _press(direction) {
    this._direction = direction;
    this._highlight();
    if (this._moving) return; // the running loop picks up the new direction
    this._moving = true;
    try {
      while (this._direction) {
        const start = Date.now();
        if (!this._ready) this._message(text(this._hass, "preparing"));
        await this._hass.callWS({ type: "roborock_vision/drive", entity_id: this._config.entity, direction: this._direction });
        if (!this._ready) this._message("");
        this._ready = true;
        await new Promise((r) => setTimeout(r, Math.max(0, REPEAT - (Date.now() - start))));
      }
    } catch (e) {
      this._ready = false;
      this._release();
      this._message(text(this._hass, "move_failed") + (await errorText(this._hass, e)));
    } finally {
      this._moving = false;
    }
  }
}
class RoborockVisionStrategy extends HTMLElement {
  // Title and icon proposed when the dashboard is added from the Home Assistant dialog.
  static async getCreateSuggestions(hass) {
    const { vacuums } = await hass.callWS({ type: `${DOMAIN}/vacuums` }).catch(() => ({ vacuums: [] }));
    return { title: vacuums.length === 1 ? vacuums[0].name : "Roborock", icon: "mdi:robot-vacuum" };
  }

  static async generate(config, hass) {
    let { vacuums } = await hass.callWS({ type: `${DOMAIN}/vacuums` });
    if (config.vacuums) vacuums = vacuums.filter((v) => config.vacuums.includes(v.entities.vacuum));
    if (!vacuums.length) return { views: [{ title: "Roborock", cards: [{ type: "markdown", content: text(hass, "no_vacuum") }] }] };
    return { views: vacuums.map((v) => RoborockVisionStrategy.view(v, hass)) };
  }

  static view({ name, entities: e }, hass) {
    const full = { grid_options: { columns: "full" } };
    // Shorter or clearer than the names of the built-in integration.
    const label = (id, role) => {
      const state = hass.states[id];
      const full = (role && text(hass, role)) || (state && hass.formatEntityName?.(state, { type: "entity" })) || state?.attributes.friendly_name || id;
      // While Home Assistant is still loading, its names start with the one of the vacuum.
      return name && full.startsWith(`${name} `) ? full.slice(name.length + 1) : full;
    };
    const heading = (key, icon, badge) => ({ type: "heading", heading: text(hass, key), icon, ...(badge && { badges: [{ type: "entity", entity: badge }] }) });
    const subtitle = (key) => ({ type: "heading", heading: text(hass, key), heading_style: "subtitle" });
    const tile = (role, more) => ({ type: "tile", entity: e[role], name: label(e[role], role), ...more });
    const list = (...roles) => {
      const rows = roles.filter((r) => e[r]).map((r) => ({ entity: e[r], name: label(e[r], r) }));
      return rows.length ? [{ type: "entities", entities: rows, ...full }] : [];
    };
    const mode = e.app_cleaning_mode || e.cleaning_mode;
    const section = (title, cards, more) => (cards.length ? [{ type: "grid", cards: [title, ...cards], ...more }] : []);
    const path = e.vacuum.split(".")[1].replaceAll("_", "-");
    return {
      title: name || label(e.vacuum), path, icon: "mdi:robot-vacuum", type: "sections", max_columns: 3,
      sections: [
        ...section(heading("map", "mdi:floor-plan", e.current_room), [{ type: "custom:roborock-map-card", vacuum: e.vacuum }], { column_span: 2 }),
        ...section(heading("commands", "mdi:robot-vacuum", e.battery), [
          { type: "tile", entity: e.vacuum, features: [{ type: "vacuum-commands", commands: ["stop", "clean_spot", "locate", "return_home"] }], ...full },
          ...(e.camera ? [{ type: "custom:roborock-live-view-card", entity: e.camera, vacuum: e.vacuum }] : []),
          { type: "custom:roborock-start-card", vacuum: e.vacuum },
          ...["status", "clean_percent"].filter((r) => e[r]).map((r) => tile(r)),
          ...(mode ? [subtitle("mode"), { type: "custom:roborock-choice-card", entity: mode }] : []),
          subtitle("suction"), { type: "custom:roborock-choice-card", entity: e.vacuum },
          ...list("scrub_intensity", "mop_intensity", "mop_mode", "selected_map"),
        ]),
        ...section(heading("station", "mdi:home-import-outline"), [
          ...["dust_emptying", "mop_washing", "mop_drying"].filter((r) => e[r]).map((r) => tile(r, full)),
          ...["dirty_box_full", "clean_box_empty"].filter((r) => e[r]).map((r) => tile(r)),
          ...list("dust_collection_mode", "mop_drying_remaining_time", "child_lock", "dock_error"),
        ]),
        ...section(heading("cleanings", "mdi:history"), list("vacuum_error", "water_shortage", "last_clean_start", "last_clean_end", "cleaning_time",
          "cleaning_area", "total_cleaning_count", "total_cleaning_time", "total_cleaning_area")),
        ...section(heading("maintenance", "mdi:wrench"), list("main_brush_time_left", "side_brush_time_left", "filter_time_left", "sensor_time_left",
          "strainer_time_left", "volume", "dnd_switch", "dnd_start_time", "dnd_end_time")),
      ],
    };
  }
}

const ELEMENTS = {
  "roborock-map-card": RoborockMapCard,
  "roborock-start-card": RoborockStartCard,
  "roborock-choice-card": RoborockChoiceCard,
  "roborock-live-view-card": RoborockLiveViewCard,
  "ll-strategy-dashboard-roborock-vision": RoborockVisionStrategy,
};
// Home Assistant replaces the registry of elements while it loads, and forgets those defined
// before. This file is often loaded first: wait for the main element, but not forever.
const LOADED = Date.now();
(function define() {
  if (!customElements.get("home-assistant") && Date.now() - LOADED < 4000) {
    setTimeout(define, 20);
    return;
  }
  for (const [name, type] of Object.entries(ELEMENTS)) if (!customElements.get(name)) customElements.define(name, type);
})();
window.customStrategies = window.customStrategies || [];
if (!window.customStrategies.some((s) => s.type === "roborock-vision")) {
  window.customStrategies.push({
    type: "roborock-vision", strategyType: "dashboard", name: "Roborock Vision", description: text(undefined, "d_dashboard"),
    documentationURL: "https://github.com/Avataar120/roborock-vision#dashboard",
  });
}
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "roborock-map-card")) {
  const documentationURL = "https://github.com/Avataar120/roborock-vision";
  window.customCards.push(
    { type: "roborock-map-card", name: "Roborock Vision Map", description: text(undefined, "d_map"), documentationURL },
    { type: "roborock-live-view-card", name: "Roborock Vision Live", description: text(undefined, "d_live"), documentationURL },
  );
}
