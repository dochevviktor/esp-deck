export const defaults = {image_url: "", image_revision: "", asset_id: "", text: "", font: 16,
  text_color: "#FFFFFF", outline_color: "#000000", background_color: "#000000", fit: "contain"};
export const positioning = {text_x: 3, text_y: 3, text_width: 66, text_height: 66, text_align: 1, text_valign: 2};
export const entityId = ref => typeof ref === "string" ? ref : ref?.entity_id || "";
export function selectAction(entity) {
  const domain = entity.split(".")[0];
  return ["select", "input_select"].includes(domain) ? `${domain}.select_option` : null;
}
export function boundSelectOption(key) {
  const source = key.state?.entity, action = selectAction(entityId(source));
  if (!action) return undefined;
  for (const binding of [key.press, key.release]) {
    if (binding?.action !== action || typeof binding.data?.option !== "string") continue;
    const matches = binding.target.entity_id.some(target => source.registry_id && target.registry_id
      ? source.registry_id === target.registry_id : entityId(source) === entityId(target));
    if (matches) return binding.data.option;
  }
}
export function newStateRule(entity) {
  if (selectAction(entityId(entity))) return {entity, selected: {background_color: "#176B32"},
    unavailable: {text: "Unavailable", background_color: "#5C2525"}};
  return {entity, on: {}, off: {}, unavailable: {}};
}
export function pageKeys(layout, page, overlay) {
  if (layout.version === 1) return layout.keys;
  const base = layout.pages.find(p => p.id === page)?.keys || layout.pages[0].keys;
  const layer = layout.overlays.find(p => p.id === overlay);
  if (!layer) return base;
  return base.map((key, i) => Object.hasOwn(layer.keys, i) ? layer.keys[i] === null ? blankKey() : structuredClone(layer.keys[i]) : structuredClone(key));
}
export function allKeys(layout) {
  return layout.version === 1 ? layout.keys : [...layout.pages.flatMap(p => p.keys), ...layout.overlays.flatMap(p => Object.values(p.keys).filter(Boolean))];
}
export const blankKey = () => ({visual: {...defaults}, mode: "managed", press: null, release: null, state: null});
export function rearrange(layout, from, to, operation) {
  if (![from, to].every(n => Number.isInteger(n) && n >= 0 && n < 15)) throw Error("Invalid key");
  const next = structuredClone(layout);
  if (from === to) return next;
  if (operation === "swap") [next.keys[from], next.keys[to]] = [next.keys[to], next.keys[from]];
  else if (operation === "copy") next.keys[to] = structuredClone(next.keys[from]);
  else if (operation === "move") next.keys.splice(to, 0, ...next.keys.splice(from, 1));
  else throw Error("Unknown operation");
  return next;
}
export function previewVisual(key, variant, states) {
  if (variant === "live" && key.state) {
    const state = states[entityId(key.state.entity)]?.state;
    if (state == null || state === "unknown" || state === "unavailable") variant = "unavailable";
    else if (key.state.selected) variant = state === boundSelectOption(key) ? "selected" : "base";
    else variant = ["on", "off"].includes(state) ? state : "unavailable";
  }
  return {...defaults, ...positioning, ...key.visual, ...(key.state?.[variant] || {})};
}
