/* Dashboard and cards of Roborock Vision. English and French, in the language of the user.
 *   strategy  custom:roborock-vision              the whole dashboard
 *   card      custom:roborock-map-card            map with rooms and detected objects   (vacuum)
 *   card      custom:roborock-live-view-card      live video with arrows to drive       (entity)
 *   card      custom:roborock-start-card          start, pause or resume                (vacuum)
 *   card      custom:roborock-pets-card           pets photographed by the vacuum        (vacuum)
 *   card      custom:roborock-choice-card         buttons for a mode or the suction     (entity)
 */
const DOCUMENTATION = "https://github.com/Avataar120/roborock-vision";
const DOMAIN = "roborock_vision";
const REPEAT = 400; // ms between two moves; each one lasts 700 ms, then the vacuum stops by itself
const KEYS = { ArrowUp: "forward", ArrowLeft: "left", ArrowRight: "right" };
const TEXTS = {
  en: {
    title: "Live camera", forward: "Move forward", left: "Turn left", right: "Turn right", dock: "Return to dock", close: "Close",
    hint: "Hold an arrow to move the vacuum.", preparing: "The vacuum is getting ready…", docking: "The vacuum is returning to its dock.",
    move_failed: "Unable to move: ", dock_failed: "Unable to return to the dock: ", unavailable: "Camera unavailable",
    map: "Map: touch a room or an object", commands: "Controls", mode: "Cleaning mode", ask_routine: "Start the routine \"{name}\"?",
    no_runs: "No known cleaning yet.", done: "Finished", interrupted: "Interrupted", stale: "The vacuum does not answer: the latest cleanings may be missing.",
    runs_note: "Cleanings started from Home Assistant or by the schedule of the routine. The vacuum does not tell which routine was started from the Roborock app.", history_failed: "History unavailable: ", suction: "Suction", station: "Dock",
    status: "Status", clean_percent: "Progress", dirty_box_full: "Dirty water", clean_box_empty: "Clean water", mop_intensity: "Water flow",
    cleanings: "Cleaning history", maintenance: "Maintenance and settings", clean_all: "Clean everywhere", pause: "Pause", resume: "Resume",
    ask_all: "Start cleaning all the rooms?", ask_room: "Start cleaning: ", start: "Start", cancel: "Cancel", failed: "Unable to start: ",
    no_map: "Map unavailable", map_failed: "Map unavailable: ", loading: "Asking the vacuum for the photo…", no_photo: "No photo for this object.", photo_failed: "Photo unavailable: ",
    confidence: "Confidence: ", ignored: "Ignored in the Roborock app", unknown: "Unknown object, type ", no_vacuum: "No vacuum found. Check that the Roborock and Roborock Vision integrations are running.",
    cable: "Cable", pet_waste: "Pet waste", shoes: "Shoes", pedestal: "Pedestal", power_strip: "Power strip", scale: "Scale", fabric: "Fabric or paper",
    obstacle: "Unidentified obstacle", dustpan: "Dustpan", furniture: "Furniture with a crossbar", pet: "Pet", mirror: "Floor mirror", plant: "Plant",
    hanger: "Hanger", plastic_bag: "Plastic bag", bag: "Bag", card: "Card",
    pets: "Pets", to_sort: "Who is it?", question: "?", all: "All", select: "Select photos", select_all: "Select all", selected: "Selected: ", name_them: "Who are they?", no_photos: "No photo yet.", other: "Someone else…", choose: "Choose…", new_pet: "New pet…", not_a_pet: "Not a pet", pet_name: "Name of the pet",
    save: "Save", rename: "Rename", remove_pet: "Remove this pet", remove_ask: "Its photos will have to be sorted again.", remove: "Remove", delete_photo: "Delete this photo",
    confirm_all: "All correct", photo_one: "photo", photo_other: "photos", last_seen: "Last seen: ", nothing_to_sort: "No photo to sort.", no_pets: "The vacuum has not photographed any pet yet. Its photos will appear here after a cleaning.",
    sorted_alone: "Sorted automatically", show_more: "Show more", pets_failed: "Pets unavailable: ", off_title: "Pet recognition is not installed", by_hand: "For now, you sort every photo by hand. The free Roborock Vision Pets app recognizes your pets and sorts the photos for you. Everything stays at home.",
    add_repository: "Add the repository", step_add: "Press “Add the repository”, then confirm in the window that opens.", step_install: "In the list of apps, open “Roborock Vision Pets” and press “Install”. It takes several minutes.", step_start: "Press “Start”, then open this page again: the app is found automatically.",
    by_container: "Your Home Assistant cannot install apps: the app runs in Docker, on this computer or another one. The instructions give the commands to copy.", how: "Detailed instructions", how_page: "#recognize-your-pets", no_answer: "The Roborock Vision Pets app does not answer. Photos are sorted by hand meanwhile.",
    learning: "Learning. Photos to sort by hand before recognition starts: ", first_two: "Learning. Recognition starts with two pets that have this many photos sorted by hand: ", recognizing: "Recognition is on.", measured: "Tested on your photos: sorts {sorted} % by itself, {right} % of them right.",
    d_pets: "Pets photographed by a Roborock vacuum: sort the photos by pet and see where they were",
    d_dashboard: "Map, controls, live video, dock and maintenance of your Roborock vacuums",
    d_map: "Map of a Roborock vacuum: rooms to clean and detected objects with their photo", d_live: "Live video of a Roborock vacuum, with arrows to drive it",
  },
  fr: {
    title: "Caméra en direct", forward: "Avancer", left: "Tourner à gauche", right: "Tourner à droite", dock: "Retour à la base", close: "Fermer",
    hint: "Maintenir une flèche pour déplacer le robot.", preparing: "Le robot se prépare…", docking: "Le robot retourne à sa base.",
    move_failed: "Déplacement impossible : ", dock_failed: "Retour à la base impossible : ", unavailable: "Caméra indisponible",
    map: "Carte : toucher une pièce ou un objet", commands: "Commandes", mode: "Mode de nettoyage", ask_routine: "Lancer le programme « {name} » ?",
    no_runs: "Aucun nettoyage connu pour l'instant.", done: "Terminé", interrupted: "Interrompu", stale: "Le robot ne répond pas : les derniers nettoyages peuvent manquer.",
    runs_note: "Nettoyages lancés depuis Home Assistant ou par l'horaire du programme. Le robot n'indique pas quel programme a été lancé depuis l'application Roborock.", history_failed: "Historique indisponible : ", suction: "Aspiration", station: "Station",
    status: "État", clean_percent: "Progression", dirty_box_full: "Eau sale", clean_box_empty: "Eau propre", mop_intensity: "Débit d'eau",
    cleanings: "Nettoyages", maintenance: "Entretien et réglages", clean_all: "Nettoyer partout", pause: "Pause", resume: "Reprendre",
    ask_all: "Lancer le nettoyage de toutes les pièces ?", ask_room: "Lancer le nettoyage : ", start: "Lancer", cancel: "Annuler", failed: "Démarrage impossible : ",
    no_map: "Carte indisponible", map_failed: "Carte indisponible : ", loading: "Récupération de la photo auprès du robot…", no_photo: "Pas de photo pour cet objet.", photo_failed: "Photo indisponible : ",
    confidence: "Certitude : ", ignored: "Ignoré dans l'application Roborock", unknown: "Objet inconnu, type ", no_vacuum: "Aucun robot trouvé. Vérifiez que les intégrations Roborock et Roborock Vision sont démarrées.",
    cable: "Câble", pet_waste: "Déjection d'animal", shoes: "Chaussures", pedestal: "Socle", power_strip: "Multiprise", scale: "Balance", fabric: "Tissu ou papier",
    obstacle: "Obstacle non identifié", dustpan: "Pelle", furniture: "Meuble à traverse", pet: "Animal", mirror: "Miroir au sol", plant: "Plante",
    hanger: "Cintre", plastic_bag: "Sac plastique", bag: "Sac", card: "Carte",
    pets: "Animaux", to_sort: "Qui est-ce ?", question: " ?", all: "Tous", select: "Sélectionner des photos", select_all: "Tout sélectionner", selected: "Sélection : ", name_them: "Qui est-ce ?", no_photos: "Pas encore de photo.", other: "Un autre…", choose: "Choisir…", new_pet: "Nouvel animal…", not_a_pet: "Pas un animal", pet_name: "Nom de l'animal",
    save: "Enregistrer", rename: "Renommer", remove_pet: "Retirer cet animal", remove_ask: "Ses photos seront à classer de nouveau.", remove: "Retirer", delete_photo: "Supprimer cette photo",
    confirm_all: "Tout est juste", photo_one: "photo", photo_other: "photos", last_seen: "Vu : ", nothing_to_sort: "Aucune photo à classer.", no_pets: "Le robot n'a pas encore photographié d'animal. Ses photos apparaîtront ici après un nettoyage.",
    sorted_alone: "Classée automatiquement", show_more: "Afficher plus", pets_failed: "Animaux indisponibles : ", off_title: "La reconnaissance des animaux n'est pas installée", by_hand: "Pour l'instant, vous classez chaque photo à la main. L'application gratuite Roborock Vision Pets reconnaît vos animaux et classe les photos à votre place. Tout reste chez vous.",
    add_repository: "Ajouter le dépôt", step_add: "Appuyez sur « Ajouter le dépôt », puis confirmez dans la fenêtre qui s'ouvre.", step_install: "Dans la liste des applications, ouvrez « Roborock Vision Pets » et appuyez sur « Installer ». Cela prend plusieurs minutes.", step_start: "Appuyez sur « Démarrer », puis ouvrez de nouveau cette page : l'application est trouvée toute seule.",
    by_container: "Votre Home Assistant ne peut pas installer d'applications : celle-ci se lance avec Docker, sur cet ordinateur ou un autre. Le mode d'emploi donne les commandes à copier.", how: "Mode d'emploi détaillé", how_page: "/blob/main/README.fr.md#reconnaître-vos-animaux", no_answer: "L'application Roborock Vision Pets ne répond pas. En attendant, les photos se classent à la main.",
    learning: "Apprentissage en cours. Photos à classer à la main avant la reconnaissance : ", first_two: "Apprentissage en cours. La reconnaissance démarre avec deux animaux ayant chacun ce nombre de photos classées à la main : ", recognizing: "Reconnaissance active.", measured: "Mesure sur vos photos : {sorted} % classées toutes seules, dont {right} % justes.",
    d_pets: "Animaux photographiés par un robot Roborock : classer les photos par animal et voir où ils étaient",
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

// Long press on a routine: its cleanings.
async function showRoutine(hass, entityId, name) {
  const t = (key) => text(hass, key);
  const list = element("div", {}, element("p", { textContent: "…" }));
  const close = element("button", { className: "pill", textContent: t("close") });
  const d = element("dialog", {}, element("h2", { textContent: name }), list, element("p", { className: "note", textContent: t("runs_note") }), close);
  const host = element("div");
  host.attachShadow({ mode: "open" }).append(element("style", { textContent: `${BUTTON}
    dialog { width: min(92vw, 460px); max-height: 85vh; overflow: auto; font-family: var(--ha-font-family-body, Roboto, sans-serif); }
    h2 { margin: 0 0 12px; font-size: 20px; font-weight: 500; }
    .run { display: flex; justify-content: space-between; gap: 12px; padding: 10px 0; border-bottom: 1px solid var(--divider-color, #ddd); }
    .run > div:last-child { text-align: right; }
    .small, .note { font-size: 13px; color: var(--secondary-text-color, #666); }
  ` }), d);
  close.style.cssText = "display:block;margin-left:auto";
  close.addEventListener("click", () => d.close());
  // The end of the long press is a click too, sometimes outside the window.
  const opened = Date.now();
  d.addEventListener("click", (e) => { if (e.target === d && Date.now() - opened > 800) d.close(); });
  d.addEventListener("close", () => host.remove());
  document.body.append(host);
  d.showModal();
  try {
    const { runs, fresh } = await hass.callWS({ type: `${DOMAIN}/routine`, entity_id: entityId });
    const language = hass.locale?.language;
    const rows = runs.map((run) => element("div", { className: "run" },
      element("div", {}, element("div", { textContent: new Date(run.begin * 1000).toLocaleString(language, { dateStyle: "medium", timeStyle: "short" }) }),
        element("div", { className: "small", textContent: t(run.complete ? "done" : "interrupted") })),
      element("div", {}, element("div", { textContent: `${Math.max(1, Math.round(run.duration / 60))} min` }),
        element("div", { className: "small", textContent: `${run.area.toLocaleString(language, { maximumFractionDigits: 1 })} m²` }))));
    if (!rows.length) rows.push(element("p", { textContent: t("no_runs") }));
    if (!fresh) rows.unshift(element("p", { className: "small", textContent: t("stale") }));
    list.replaceChildren(...rows);
  } catch (e) {
    list.replaceChildren(element("p", { textContent: t("history_failed") + (await errorText(hass, e)) }));
  }
}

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
    this._$("#kind").textContent = object.name || name;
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
class RoborockPetsCard extends HTMLElement {
  setConfig(config) {
    needVacuum(config);
    const changed = this._config && this._config.vacuum !== config.vacuum;
    this._config = config;
    if (this.shadowRoot) {
      if (changed) this._restart();
      return;
    }
    this._images = new Map();
    this._shown = 24;
    this._filter = "";
    this._selecting = false;
    this._selected = new Set();
    this.attachShadow({ mode: "open" }).innerHTML = `<style>${BUTTON}
      ha-card { padding: 16px; }
      h2 { margin: 0; font-size: 20px; font-weight: 500; }
      h3 { margin: 24px 0 12px; font-size: 16px; font-weight: 500; }
      #status { margin: 0; color: var(--secondary-text-color, #666); }
      #status.warning { padding: 16px; border-radius: 12px; background: #ff9800; color: #000; line-height: 1.45; }
      #status.warning h2 { display: flex; align-items: center; gap: 8px; }
      #status.warning p { margin: 8px 0 0; }
      #status.warning ol { margin: 8px 0 0; padding-left: 24px; }
      #status.warning .row { align-items: center; gap: 16px; margin: 12px 0 0; }
      #status.warning a { color: #000; }
      #status.warning a.add { padding: 12px 20px; border-radius: 24px; background: #212121; color: #fff; font-weight: 500; text-decoration: none; }
      #status.warning a:focus-visible { outline: 3px solid #000; outline-offset: 2px; }
      #error { margin: 8px 0 0; color: var(--error-color, #db4437); }
      .grid { display: grid; gap: 12px; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); }
      .tile { display: flex; flex-direction: column; gap: 6px; padding: 8px; min-width: 0; box-sizing: border-box; border-radius: 12px; text-align: left;
        border: 1px solid var(--divider-color, #e0e0e0); background: none; color: var(--primary-text-color, #000); }
      .tile > .name { font-weight: 500; overflow-wrap: anywhere; }
      .tile > .small { font-size: 12px; color: var(--secondary-text-color, #666); }
      .photo { position: relative; display: block; width: 100%; aspect-ratio: 1; padding: 0; border-radius: 8px; overflow: hidden; background: var(--secondary-background-color, #eee); }
      .photo img { width: 100%; height: 100%; object-fit: cover; display: block; }
      .photo ha-icon { position: absolute; right: 6px; bottom: 6px; padding: 4px; border-radius: 50%; color: #fff; background: rgba(0,0,0,.6); --mdc-icon-size: 16px; }
      select, input { font: inherit; width: 100%; box-sizing: border-box; min-height: 40px; padding: 8px; border-radius: 8px; border: 1px solid var(--divider-color, #ccc);
        background: var(--card-background-color, #fff); color: var(--primary-text-color, #000); }
      .tile .pill { padding: 10px 8px; }
      .row { display: flex; flex-wrap: wrap; gap: 8px; margin: 12px 0; }
      .end { justify-content: flex-end; margin-bottom: 0; }
      button:disabled, select:disabled { opacity: .6; cursor: default; }
      dialog { width: min(96vw, 900px); max-height: 92vh; overflow: auto; }
      dialog.ask { width: min(92vw, 420px); }
      dialog > img { display: block; width: 100%; max-height: 65vh; object-fit: contain; border-radius: 8px; }
      .more { display: block; margin: 12px auto 0; }
      .pill[aria-pressed="true"] { background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); }
      .photo[aria-pressed] { outline-offset: -4px; }
      .photo[aria-pressed="true"] { outline: 4px solid var(--primary-color, #03a9f4); }
      .photo .check { right: auto; left: 6px; bottom: auto; top: 6px; }
      .photo[aria-pressed="false"] .check { opacity: .5; }
      .photo[aria-pressed="true"] .check { background: var(--primary-color, #03a9f4); }
      #bar { position: sticky; bottom: 0; z-index: 1; display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 16px -16px -16px; padding: 12px 16px;
        background: var(--card-background-color, #fff); border-top: 1px solid var(--divider-color, #ccc); border-radius: 0 0 12px 12px; }
      #bar[hidden] { display: none; }
      #bar select { flex: 1 1 160px; width: auto; }
    </style><ha-card><div id="status"></div><p id="error" role="alert" hidden></p><div id="filters" class="row"></div><div id="content"></div><div id="bar" hidden></div></ha-card>`;
    this._observer = new IntersectionObserver((entries) => entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      this._observer.unobserve(entry.target);
      this._picture(entry.target.dataset.photo, "small").then((url) => { entry.target.src = url; entry.target.hidden = false; }).catch(() => {});
    }), { rootMargin: "300px" });
  }

  _$(selector) { return this.shadowRoot.querySelector(selector); }
  _t(key) { return text(this._hass, key); }

  set hass(hass) {
    const language = this._hass?.locale?.language;
    const connection = this._hass?.connection;
    this._hass = hass;
    if (connection !== hass.connection) this._restart();
    else if (language !== hass.locale?.language) this._render();
  }

  connectedCallback() { this._restart(); }
  disconnectedCallback() { this._stop(); }

  _stop() {
    this._turn = (this._turn || 0) + 1;
    clearTimeout(this._retry);
    this._unsubscribe?.();
    this._unsubscribe = undefined;
  }

  async _restart() {
    this._stop();
    if (!this._hass || !this.isConnected) return;
    const turn = this._turn;
    try {
      const unsubscribe = await this._hass.connection.subscribeMessage(
        (library) => {
          if (turn !== this._turn) return;
          if (library.closed) { this._retry = setTimeout(() => this._restart(), 5000); return; }
          this._library = library;
          this._render();
        },
        { type: `${DOMAIN}/pets`, entity_id: this._config.vacuum },
      );
      if (turn === this._turn) this._unsubscribe = unsubscribe; else unsubscribe();
      this._fail();
    } catch (e) {
      const message = this._t("pets_failed") + (await errorText(this._hass, e));
      if (turn !== this._turn) return;
      this._fail(message);
      this._retry = setTimeout(() => this._restart(), 30000);
    }
  }

  _fail(message = "") {
    for (const node of this.shadowRoot.querySelectorAll("#error, dialog .error")) { node.textContent = message; node.hidden = !message; }
  }

  async _call(type, data) {
    try {
      await this._hass.callWS({ type: `${DOMAIN}/${type}`, entity_id: this._config.vacuum, ...data });
      this._fail();
      return true;
    } catch (e) {
      this._fail(await errorText(this._hass, e));
      return false;
    }
  }

  async _picture(photo, size) {
    const key = `${photo}.${size}`;
    if (!this._images.has(key)) {
      // The small photo is drawn again when the animal is found later: it is only kept for a while.
      if (this._images.size > 400) this._images.clear();
      const request = this._hass.callWS({ type: `${DOMAIN}/pet_photo`, entity_id: this._config.vacuum, photo, size }).then((answer) => answer.image);
      request.catch(() => this._images.delete(key));
      this._images.set(key, request);
    }
    return this._images.get(key);
  }

  _name(label) { return label === "not_a_pet" ? this._t("not_a_pet") : this._library.pets.find((pet) => pet.id === label)?.name; }

  _when(photo) {
    const date = new Date(photo.seen * 1000).toLocaleString(this._hass.locale?.language, { dateStyle: "short", timeStyle: "short" });
    return photo.room ? `${date} · ${photo.room}` : date;
  }

  _image(photo, open) {
    const img = element("img", { alt: this._name(photo.label) || this._t("to_sort"), hidden: true });
    img.dataset.photo = photo.id;
    this._observer.observe(img);
    const automatic = photo.label && !photo.manual;
    const mark = icon("mdi:auto-fix");
    mark.title = this._t("sorted_alone");
    const box = element(open ? "button" : "span", { className: "photo" }, img, ...(automatic && open ? [mark] : []));
    if (open && this._selecting) {
      const mark = icon("mdi:check");
      mark.className = "check";
      box.append(mark);
      box.dataset.select = photo.id;
      box.setAttribute("aria-label", this._when(photo));
      box.setAttribute("aria-pressed", this._selected.has(photo.id));
      box.addEventListener("click", () => {
        if (!this._selected.delete(photo.id)) this._selected.add(photo.id);
        this._showSelection();
      });
    } else if (open) {
      box.setAttribute("aria-label", this._when(photo));
      box.addEventListener("click", () => this._openPhoto(photo));
    }
    return box;
  }

  // The list of the pets, then a new one, then "not a pet". For one photo or several.
  _choice(photos, title, label) {
    const select = element("select", {}, element("option", { value: "", textContent: title }),
      ...this._library.pets.filter((pet) => pet.id !== label).map((pet) => element("option", { value: pet.id, textContent: pet.name })),
      element("option", { value: "+", textContent: `+ ${this._t("new_pet")}` }),
      ...(label === "not_a_pet" ? [] : [element("option", { value: "not_a_pet", textContent: this._t("not_a_pet") })]));
    select.setAttribute("aria-label", photos.length === 1 ? `${title} ${this._when(photos[0])}` : title);
    const ids = photos.map((photo) => photo.id);
    select.addEventListener("change", async () => {
      const pet = select.value;
      if (!pet) return;
      if (pet === "+") {
        select.value = "";
        this._askName(this._t("new_pet"), "", (name) => this._sort(ids, { name }));
        return;
      }
      select.disabled = true;
      if (!(await this._sort(ids, { pet }))) { select.disabled = false; select.value = ""; }
    });
    return select;
  }

  async _sort(photos, who) {
    const done = await this._call("sort_pets", { photos, ...who });
    if (done && this._selecting) this._select(false);
    return done;
  }

  _select(on) {
    this._selecting = on;
    this._selected.clear();
    this._render();
  }

  // Only touches what changes: photos do not blink at each choice.
  _showSelection() {
    const shown = [...this._$("#content").querySelectorAll("[data-select]")];
    for (const box of shown) box.setAttribute("aria-pressed", this._selected.has(box.dataset.select));
    const bar = this._$("#bar");
    bar.hidden = !this._selecting;
    if (!this._selecting) return;
    const photos = this._library.photos.filter((photo) => this._selected.has(photo.id));
    const all = element("button", { className: "pill", textContent: this._t("select_all") });
    all.addEventListener("click", () => { shown.forEach((box) => this._selected.add(box.dataset.select)); this._showSelection(); });
    const cancel = element("button", { className: "pill", textContent: this._t("cancel") });
    cancel.addEventListener("click", () => this._select(false));
    const choice = this._choice(photos, this._t("name_them"), this._filter);
    choice.disabled = !photos.length;
    const count = element("span", { textContent: this._t("selected") + photos.length });
    count.setAttribute("role", "status");
    bar.replaceChildren(count, all, choice, cancel);
  }

  _tileToSort(photo) {
    const guess = photo.guess && this._name(photo.guess);
    const tile = element("div", { className: "tile" }, this._image(photo, true), element("span", { className: "small", textContent: this._when(photo) }));
    if (this._selecting) {
      if (guess) tile.append(element("span", { className: "small", textContent: guess + this._t("question") }));
      return tile;
    }
    if (guess) {
      const yes = element("button", { className: "pill main", textContent: guess + this._t("question") });
      yes.addEventListener("click", async () => {
        yes.disabled = true;
        if (!(await this._call("sort_pets", { photos: [photo.id], pet: photo.guess }))) yes.disabled = false;
      });
      tile.append(yes);
    }
    tile.append(this._choice([photo], this._t(guess ? "other" : "choose")));
    return tile;
  }

  _tileSorted(photo) {
    const tile = element("div", { className: "tile" }, this._image(photo, true), element("span", { className: "small", textContent: this._when(photo) }));
    if (!this._selecting) tile.append(this._choice([photo], this._t("other"), photo.label));
    return tile;
  }

  _filters(groups) {
    const button = (label, name) => {
      const b = element("button", { className: "pill", textContent: name });
      b.setAttribute("aria-pressed", this._filter === label);
      b.addEventListener("click", () => { this._filter = label; this._shown = 24; this._selected.clear(); this._render(); });
      return b;
    };
    const select = element("button", { className: "pill", textContent: this._t("select") });
    select.addEventListener("click", () => this._select(true));
    this._$("#filters").replaceChildren(
      ...(groups.length ? [button("", this._t("all")), ...groups.map((label) => button(label, this._name(label)))] : []),
      ...(this._library.photos.length > 1 && !this._selecting ? [select] : []),
    );
  }

  _status() {
    const { recognition, pets, needed, accuracy } = this._library;
    if (recognition === "unreachable") return this._t("no_answer");
    const ready = pets.filter((pet) => pet.taught >= needed).length;
    if (ready < 2) return this._t("first_two") + needed;
    const missing = pets.filter((pet) => pet.taught < needed).map((pet) => `${pet.name} (${needed - pet.taught})`);
    const measured = accuracy ? this._t("measured").replace("{sorted}", Math.round(accuracy.sorted * 100)).replace("{right}", Math.round(accuracy.right * 100)) : "";
    return [this._t("recognizing"), measured, missing.length ? this._t("learning") + missing.join(", ") : ""].filter(Boolean).join(" ");
  }

  // The app is missing: says what it brings and how to install it.
  _install() {
    const how = element("a", { href: DOCUMENTATION + this._t("how_page"), target: "_blank", rel: "noreferrer", textContent: this._t("how") });
    const title = element("h2", {}, icon("mdi:alert"), element("span", { textContent: this._t("off_title") }));
    const nodes = [title, element("p", { textContent: this._t("by_hand") })];
    const components = this._hass.config?.components || [];
    if (components.includes("hassio")) {
      // Same page as the "My Home Assistant" links, without leaving this Home Assistant.
      const query = `?repository_url=${encodeURIComponent(DOCUMENTATION)}`;
      const add = element("a", { className: "add", textContent: this._t("add_repository") });
      if (components.includes("my")) add.href = `/_my_redirect/supervisor_add_addon_repository${query}`;
      else Object.assign(add, { href: `https://my.home-assistant.io/redirect/supervisor_add_addon_repository/${query}`, target: "_blank", rel: "noreferrer" });
      nodes.push(
        element("ol", {}, ...["step_add", "step_install", "step_start"].map((key) => element("li", { textContent: this._t(key) }))),
        element("div", { className: "row" }, add, how),
      );
    } else nodes.push(element("p", { textContent: this._t("by_container") }), element("div", { className: "row" }, how));
    return nodes;
  }

  _more(photos, shown, tile, grow) {
    const nodes = [element("div", { className: "grid" }, ...photos.slice(0, shown).map(tile))];
    if (photos.length > shown) {
      const more = element("button", { className: "pill more", textContent: `${this._t("show_more")} (${photos.length - shown})` });
      more.addEventListener("click", grow);
      nodes.push(more);
    }
    return nodes;
  }

  _render() {
    if (!this._library || !this._hass) return;
    const { photos, pets } = this._library;
    const status = this._$("#status");
    const missing = this._library.recognition === "off";
    status.className = missing || this._library.recognition === "unreachable" ? "warning" : "";
    status.replaceChildren(...(missing ? this._install() : [this._status()]));
    const groups = [...pets.map((pet) => pet.id), ...(photos.some((photo) => photo.label === "not_a_pet") ? ["not_a_pet"] : [])];
    if (!groups.includes(this._filter)) this._filter = "";
    const known = new Set(photos.map((photo) => photo.id));
    for (const id of this._selected) if (!known.has(id)) this._selected.delete(id);
    this._filters(groups);
    const filter = this._filter;
    const grow = () => { this._shown += 48; this._render(); };
    // With a name: the photos that could be this pet, then its own.
    const waiting = photos.filter((photo) => !photo.label && (!filter || photo.guess === filter));
    const nodes = [];
    if (!filter || waiting.length) nodes.push(element("h3", { textContent: `${this._t("to_sort")} (${waiting.length})` }));
    if (waiting.length) nodes.push(...this._more(waiting, this._shown, (photo) => this._tileToSort(photo), grow));
    else if (!filter) nodes.push(element("p", { textContent: this._t(photos.length ? "nothing_to_sort" : "no_pets") }));
    if (filter) {
      const own = photos.filter((photo) => photo.label === filter);
      nodes.push(element("h3", { textContent: `${this._name(filter)} (${own.length})` }));
      if (own.length) nodes.push(...this._more(own, this._shown, (photo) => this._tileSorted(photo), grow));
      else nodes.push(element("p", { textContent: this._t("no_photos") }));
    } else if (groups.length) {
      nodes.push(element("h3", { textContent: this._t("pets") }), element("div", { className: "grid" }, ...groups.map((label) => {
        const own = photos.filter((photo) => photo.label === label);
        const tile = element("button", { className: "tile" }, own.length ? this._image(own[0], false) : element("span", { className: "photo" }),
          element("span", { className: "name", textContent: this._name(label) }), element("span", { className: "small", textContent: `${own.length} ${this._t(`photo_${new Intl.PluralRules(this._hass.locale?.language).select(own.length) === "one" ? "one" : "other"}`)}` }));
        if (own.length && label !== "not_a_pet") tile.append(element("span", { className: "small", textContent: this._t("last_seen") + this._when(own[0]) }));
        tile.addEventListener("click", () => { if (this._selecting) this._select(false); this._openPet(label); });
        return tile;
      })));
    }
    this._$("#content").replaceChildren(...nodes);
    this._showSelection();
    this._gallery?.();
  }

  _dialog(title, className = "") {
    const d = element("dialog", { className }, element("h2", { textContent: title }), element("p", { className: "error", hidden: true }));
    d.querySelector(".error").style.color = "var(--error-color, #db4437)";
    d.addEventListener("click", (e) => { if (e.target === d) d.close(); });
    d.addEventListener("close", () => d.remove());
    this.shadowRoot.append(d);
    return d;
  }

  _buttons(d, ...actions) {
    const close = element("button", { className: "pill", textContent: this._t(actions.length ? "cancel" : "close") });
    close.addEventListener("click", () => d.close());
    return element("div", { className: "row end" }, close, ...actions.map(([key, run]) => {
      const b = element("button", { className: "pill main", textContent: this._t(key) });
      b.addEventListener("click", async () => {
        b.disabled = true;
        if (await run()) d.close(); else b.disabled = false;
      });
      return b;
    }));
  }

  _askName(title, value, save) {
    const d = this._dialog(title, "ask");
    const input = element("input", { value, maxLength: 40, placeholder: this._t("pet_name") });
    input.setAttribute("aria-label", this._t("pet_name"));
    const buttons = this._buttons(d, ["save", async () => !!input.value.trim() && save(input.value)]);
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") buttons.lastChild.click(); });
    d.append(element("div", { className: "row" }, input), buttons);
    d.showModal();
    input.focus();
  }

  _ask(title, question, key, run) {
    const d = this._dialog(title, "ask");
    d.append(element("p", { textContent: question }), this._buttons(d, [key, run]));
    d.showModal();
  }

  _openPet(label) {
    const d = this._dialog(this._name(label));
    const zone = element("div");
    let shown = 24;
    d.append(zone, this._buttons(d));
    this._gallery = () => {
      const name = this._name(label);
      if (!name) { d.close(); return; }
      d.querySelector("h2").textContent = name;
      const own = this._library.photos.filter((photo) => photo.label === label);
      const alone = own.filter((photo) => !photo.manual);
      const actions = element("div", { className: "row" });
      const add = (key, run) => {
        const b = element("button", { className: "pill", textContent: this._t(key) });
        b.addEventListener("click", run);
        actions.append(b);
      };
      if (alone.length) add("confirm_all", (e) => { e.target.disabled = true; this._call("sort_pets", { photos: alone.map((photo) => photo.id), pet: label }); });
      if (label !== "not_a_pet") {
        add("rename", () => this._askName(this._t("rename"), name, (value) => this._call("rename_pet", { pet: label, name: value })));
        add("remove_pet", () => this._ask(name, this._t("remove_ask"), "remove", () => this._call("remove_pet", { pet: label })));
      }
      zone.replaceChildren(actions, ...this._more(own, shown, (photo) => this._tileSorted(photo), () => { shown += 48; this._gallery(); }));
    };
    d.addEventListener("close", () => { this._gallery = undefined; });
    this._gallery();
    d.showModal();
  }

  async _openPhoto(photo) {
    const d = this._dialog(this._name(photo.label) || this._t("to_sort"));
    const img = element("img", { alt: "" });
    const erase = element("button", { className: "pill", textContent: this._t("delete_photo") });
    erase.addEventListener("click", async () => { erase.disabled = true; if (await this._call("delete_pet_photos", { photos: [photo.id] })) d.close(); else erase.disabled = false; });
    const buttons = this._buttons(d);
    buttons.prepend(erase);
    d.append(element("p", { textContent: this._when(photo) }), img, buttons);
    d.showModal();
    try {
      img.src = await this._picture(photo.id, "full");
    } catch (e) {
      this._fail(await errorText(this._hass, e));
    }
  }

  static getConfigForm() { return vacuumForm(); }
  static getStubConfig(hass) { return firstVacuum(hass); }
  getCardSize() { return 8; }
  getGridOptions() { return { columns: "full" }; }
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
    const views = vacuums.map((v) => RoborockVisionStrategy.view(v, hass));
    // One library for the account: the vacuums share it.
    const first = vacuums.find((v) => v.entities.pet_photos_to_sort);
    if (first) views.push({ title: text(hass, "pets"), path: "pets", icon: "mdi:paw", type: "panel", cards: [{ type: "custom:roborock-pets-card", vacuum: first.entities.vacuum }] });
    return { views };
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
    // The routines of the Roborock app are the only buttons without a translation key: their name is free.
    const device = hass.entities[e.vacuum]?.device_id;
    const routines = Object.values(hass.entities).filter((b) => device && b.device_id === device && b.platform === "roborock"
      && b.entity_id.startsWith("button.") && !b.translation_key && !b.entity_category && !b.hidden);
    const routine = ({ entity_id: id }, i) => {
      const title = label(id);
      const press = { action: "perform-action", perform_action: "button.press", target: { entity_id: id }, confirmation: { text: text(hass, "ask_routine").replace("{name}", () => title) } };
      const history = { action: "fire-dom-event", roborock_vision: { routine: id, name: title } };
      return { type: "tile", entity: id, name: title, icon: "mdi:play-circle-outline", hide_state: true, tap_action: press, icon_tap_action: press, hold_action: history, icon_hold_action: history,
        // Two per line; a last one alone takes the whole line.
        ...(i === routines.length - 1 && i % 2 === 0 && full) };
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
          ...routines.map(routine),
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
  "roborock-pets-card": RoborockPetsCard,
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
// Sent by the long press on a routine, see the strategy.
if (!window.roborockVisionRoutines) {
  window.roborockVisionRoutines = true;
  window.addEventListener("ll-custom", (e) => {
    const asked = e.detail?.roborock_vision;
    const hass = document.querySelector("home-assistant")?.hass;
    if (asked?.routine && hass) showRoutine(hass, asked.routine, asked.name);
  });
}
window.customStrategies = window.customStrategies || [];
if (!window.customStrategies.some((s) => s.type === "roborock-vision")) {
  window.customStrategies.push({
    type: "roborock-vision", strategyType: "dashboard", name: "Roborock Vision", description: text(undefined, "d_dashboard"),
    documentationURL: "https://github.com/Avataar120/roborock-vision#dashboard",
  });
}
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "roborock-map-card")) {
  const documentationURL = DOCUMENTATION;
  window.customCards.push(
    { type: "roborock-map-card", name: "Roborock Vision Map", description: text(undefined, "d_map"), documentationURL },
    { type: "roborock-live-view-card", name: "Roborock Vision Live", description: text(undefined, "d_live"), documentationURL },
    { type: "roborock-pets-card", name: "Roborock Vision Pets", description: text(undefined, "d_pets"), documentationURL },
  );
}
