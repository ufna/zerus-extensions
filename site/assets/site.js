"use strict";

const query = document.querySelector("#query");
if (query && document.querySelector("article")) {
  const language = document.documentElement.lang;
  const plural = new Intl.PluralRules(language);
  const words = language === "ru"
    ? { one: "расширение", few: "расширения", many: "расширений", other: "расширения" }
    : { one: "extension", other: "extensions" };
  const lower = text => text.toLowerCase().replaceAll("ё", "е");
  const cards = [...document.querySelectorAll("article")].map(node => ({
    node, text: lower(node.dataset.search), slots: node.dataset.slots.split(" ")
  }));
  const filters = [...document.querySelectorAll("[data-slot]")];
  const empty = document.querySelector("#empty");
  const clear = document.querySelector(".search button");
  const shortcut = document.querySelector("kbd");
  const otherLanguage = document.querySelector(".languages a");
  const count = document.querySelector(".tools output");
  const params = new URLSearchParams(location.hash.slice(1));
  let slot = filters.find(btn => btn.dataset.slot === params.get("view"))?.dataset.slot || "All";
  query.value = (params.get("q") || "").slice(0, query.maxLength);

  function filter() {
    const terms = lower(query.value.trim()).split(/\s+/);
    let total = 0;
    for (const { node, text, slots } of cards) {
      node.hidden = (slot !== "All" && !slots.includes(slot)) || !terms.every(term => text.includes(term));
      if (!node.hidden) total++;
    }
    for (const button of filters) button.setAttribute("aria-pressed", String(button.dataset.slot === slot));
    count.textContent = total + " " + words[plural.select(total)];
    empty.hidden = total !== 0;
    clear.hidden = !query.value;
    shortcut.hidden = !!query.value;

    // Keep searches in the fragment so they stay out of server request logs.
    const state = new URLSearchParams();
    if (slot !== "All") state.set("view", slot);
    if (query.value) state.set("q", query.value);
    const hash = state.toString() ? "#" + state.toString() : "";
    otherLanguage.hash = hash;
    if (location.hash !== hash && location.protocol !== "file:") {
      history.replaceState(null, "", location.pathname + location.search + hash);
    }
  }

  for (const button of filters) button.addEventListener("click", () => {
    slot = button.dataset.slot;
    filter();
  });
  function reset() {
    query.value = "";
    query.focus();
    filter();
  }
  clear.addEventListener("click", reset);
  empty.querySelector("button").addEventListener("click", () => { slot = "All"; reset(); });
  query.addEventListener("input", filter);
  document.addEventListener("keydown", event => {
    if (event.key === "/" && !event.ctrlKey && !event.altKey && !event.metaKey && event.target !== query) {
      event.preventDefault();
      query.focus();
    }
  });
  document.querySelector(".search").hidden = false;
  document.querySelector(".tools").hidden = false;
  filter();
}

const dialog = document.querySelector("dialog");
if (dialog?.showModal) {
  document.querySelector("figure a").addEventListener("click", event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    dialog.showModal();
  });
  dialog.addEventListener("click", event => {
    if (event.target === dialog || event.target.closest("button")) dialog.close();
  });
}

const copy = document.querySelector(".copy");
if (copy && navigator.clipboard?.writeText) {
  const result = document.querySelector(".facts output");
  copy.hidden = false;
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(document.querySelector("#id").textContent);
      result.textContent = copy.dataset.copied;
    } catch {
      result.textContent = copy.dataset.error;
    }
  });
}

// Let the browser hand off the original link. We cannot detect whether an app
// opened or installed anything. Offer the manual path without an automatic retry.
const manual = document.querySelector("#manual");
if (location.hash === "#manual") manual.open = true;
for (const link of document.querySelectorAll(".install")) {
  link.addEventListener("click", () => {
    const hint = link.closest("article")?.querySelector(".hint");
    if (hint) hint.hidden = false;
    else manual.open = true;
  });
}
