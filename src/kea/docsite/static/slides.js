/* Presentations (Kea 1.41, docsite/slides.py): the slide sorter, Build slides, a slide's Change and Drop, the
 * requests waiting on a presentation, and the full-screen show with its presenter view.
 *
 * Served by kea serve or a Kea hub, the sorter's order holds at once (POST api/cycle/order, kept in the cycle log
 * until deck.md records it) and Build slides wakes Claude (POST api/cycle/slides; kea watch exits 40). Both go
 * through cycle.js (window.keaCyclePost: the iteration password dialog). Requests are comment threads on the
 * presentation's pages (tags slide, new-deck, slide-change, slide-drop). As a static file, everything here but the
 * show stays off.
 */
(function () {
  "use strict";
  const script = document.currentScript;
  const BASE = script.src.replace(/_assets\/slides\.js.*$/, "");
  const SECTION = "presentations";
  const served = /^https?:/.test(location.protocol);

  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs || {})) {
      if (key === "class") node.className = value;
      else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value);
    }
    for (const child of children) if (child !== null && child !== undefined)
      node.append(child instanceof Node ? child : document.createTextNode(String(child)));
    return node;
  }
  function named() {
    const status = window.keaStatus || {};
    if (status.you || status.account || /(?:^|; )fb_name=[^;]/.test(document.cookie)) return true;
    const name = (prompt("Your name (shown with your comments and requests):") || "").trim();
    if (!name) return false;
    document.cookie = "fb_name=" + encodeURIComponent(name) + "; max-age=" + 365 * 86400 + "; path=/; samesite=lax";
    return true;
  }
  async function api(method, path, body) {
    const headers = body ? { "Content-Type": "application/json" } : {};
    if (method !== "GET") headers["X-Kea-Request"] = Math.random().toString(36).slice(2) + Date.now().toString(36);
    const response = await fetch(BASE + path, { method, credentials: "same-origin", headers,
      body: body ? JSON.stringify(body) : undefined });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || ("HTTP " + response.status));
    return data;
  }
  async function cyclePost(action, body) {
    if (window.keaCyclePost) return window.keaCyclePost(action, body);
    try { return await api("POST", "api/cycle/" + action, body); } catch (error) { alert(error.message); return null; }
  }
  async function request(page, title, text, tags) {
    if (!named()) return null;
    try {
      return await api("POST", "api/threads", { page, page_title: title, text, tags });
    } catch (error) { alert(error.message); return null; }
  }
  function when(iso) {
    if (!iso) return "";
    const date = new Date(iso);
    return date.toLocaleDateString(undefined, { day: "numeric", month: "short" }) + " " +
      date.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
  }
  const onStatus = callback => {
    if (window.keaStatus) callback(window.keaStatus);
    window.addEventListener("kea-status", event => callback(event.detail));
  };
  /* The order kept on the hub (the sorter, or Claude's last build) over the order the page was built with. */
  function applyOrder(container, selector, order) {
    if (!order || !order.length) return false;
    const items = [...container.querySelectorAll(selector)];
    const byId = new Map(items.map(item => [item.dataset.id, item]));
    const sorted = order.filter(id => byId.has(id)).map(id => byId.get(id))
      .concat(items.filter(item => !order.includes(item.dataset.id)));
    if (sorted.every((item, index) => item === items[index])) return false;
    sorted.forEach(item => container.append(item));
    return true;
  }
  function renumber(container) {
    [...container.querySelectorAll(":scope > li")].forEach((item, index) => {
      const number = String(index + 1);
      item.querySelectorAll(".ks-n, .ks-num").forEach(node => { node.textContent = number; });
    });
  }

  /* Build slides: one button, Claude starts at once (no harvest, no plan). Shows who asked and when. */
  function buildBox(deck, label) {
    const button = el("button", { class: "ks-build", title: "Claude makes the requested slides now: no harvest, no plan" }, label);
    const line = el("span", { class: "ks-live" });
    button.addEventListener("click", async () => {
      button.disabled = true;
      const done = await cyclePost("slides", { deck });
      if (!done) button.disabled = false;
    });
    onStatus(status => {
      const asked = ((status.cycle || {}).slides_requested || {})[deck];
      const watcher = status.watcher || {};
      button.disabled = !!asked;
      button.textContent = asked ? "Building…" : label;
      line.textContent = asked ? "Asked by " + (asked.by || "?") + " at " + when(asked.at) + (watcher.state === "working"
        ? "; Claude is on it." : watcher.state === "watching" ? "; Claude starts in a moment." : "; Claude starts when its session runs.") : "";
    });
    return [button, line];
  }

  /* The requests still open on a presentation (its page and its slides), from the comment threads. */
  async function showRequests(box, deck) {
    let data;
    try { data = await api("GET", "api/threads"); } catch (error) { return; }
    const prefix = deck === "new" ? SECTION : SECTION + "/" + deck;
    const open = (data.threads || []).filter(thread => (deck === "new" ? thread.page === SECTION
      : thread.page === prefix || thread.page.startsWith(prefix + "/")) && thread.status === "open");
    if (!open.length) { box.replaceChildren(); return; }
    box.replaceChildren(el("b", {}, open.length + " request(s) wait for Build slides"),
      el("ul", {}, ...open.map(thread => {
        const where = thread.page.slice(prefix.length + 1);
        const text = (thread.text || "").replace(/\[\[([^\]]+)\]\]/g, "$1").split("\n")[0];
        return el("li", {}, (thread.author || "?") + (where ? " on " : ": "),
          where ? el("a", { href: where + ".html" }, where) : null,
          where ? ": " : null, text.slice(0, 160));
      })));
  }

  /* ---------------------------------------------------------------- the presentation page: sorter and buttons */
  function deckPage(bar) {
    const deck = bar.dataset.deck;
    const sorter = document.querySelector(".ks-sorter");
    const requests = document.getElementById("ks-requests");
    let dragging = null;
    if (sorter) {
      onStatus(status => {
        if (dragging) return;
        if (applyOrder(sorter, ":scope > li", ((status.cycle || {}).deck_orders || {})[deck])) renumber(sorter);
      });
    }
    if (!served) return;
    let polled = false;
    onStatus(() => { if (!polled) { polled = true; bar.append(...buildBox(deck, "⚙ Build slides")); showRequests(requests, deck); } });
    if (!sorter) return;
    sorter.addEventListener("dragstart", event => {
      dragging = event.target.closest("li");
      if (!dragging) return;
      dragging.classList.add("ks-dragging");
      event.dataTransfer.effectAllowed = "move";
      event.dataTransfer.setData("text/plain", dragging.dataset.id);
    });
    sorter.addEventListener("dragover", event => {
      const over = event.target.closest("li");
      if (!dragging || !over || over === dragging) return;
      event.preventDefault();
      sorter.querySelectorAll(".ks-over").forEach(item => item.classList.remove("ks-over"));
      over.classList.add("ks-over");
    });
    sorter.addEventListener("drop", async event => {
      const over = event.target.closest("li");
      event.preventDefault();
      sorter.querySelectorAll(".ks-over").forEach(item => item.classList.remove("ks-over"));
      if (!dragging || !over || over === dragging) return;
      const items = [...sorter.children];
      sorter.insertBefore(dragging, items.indexOf(dragging) < items.indexOf(over) ? over.nextSibling : over);
      renumber(sorter);
      await cyclePost("order", { deck, order: [...sorter.children].map(item => item.dataset.id) });
    });
    sorter.addEventListener("dragend", () => {
      if (dragging) dragging.classList.remove("ks-dragging");
      dragging = null;
    });
  }

  /* ---------------------------------------------------------------- Presentations: a new presentation */
  function indexPage(box) {
    if (!served) return;
    // one button: the request (a new-deck thread) and Build at once; Build alone had nothing to build (1.41.1)
    const area = el("textarea", { placeholder: "Title, audience, date, length, and what it should show (e.g. \"Lab " +
      "meeting 4 Dec, 20 min: Q1 to Q3, the PIT results, end on C2\")" });
    const requests = el("div", { class: "ks-requests" });
    const line = el("span", { class: "ks-live" });
    const go = el("button", { class: "ks-go", onclick: async () => {
      const text = area.value.trim();
      if (!text) { line.textContent = "Say first what the presentation is for."; area.focus(); return; }
      go.disabled = true;
      if (await request(SECTION, "Presentations", text, ["new-deck"])) {
        area.value = "";
        line.textContent = (await cyclePost("slides", { deck: "new" })) ? "Asked: Claude makes it now." : "";
        showRequests(requests, "new");
      }
      go.disabled = false;
    } }, "Make it now");
    const form = el("div", { class: "ks-new" }, el("h2", {}, "New presentation"), area,
      el("div", { class: "ks-actions" }, go, line));
    let added = false;
    onStatus(status => {
      const asked = ((status.cycle || {}).slides_requested || {}).new;
      if (!asked || !line.textContent || line.textContent.startsWith("Asked")) line.textContent = asked
        ? "Asked by " + (asked.by || "?") + " at " + when(asked.at) + "; Claude makes it now." : "";
      if (added) return;
      added = true;
      box.append(form, requests);
      showRequests(requests, "new");
    });
  }

  /* ---------------------------------------------------------------- a slide: Change, Drop, Build */
  function slidePage(box) {
    if (!served) return;
    const deck = box.dataset.deck, slide = box.dataset.slide;
    const page = SECTION + "/" + deck + "/" + slide;
    const title = document.title;
    const area = el("textarea", { placeholder: "What should change on this slide? (text, figure, order of points, notes …)" });
    const said = el("span", { class: "ks-live" });
    const ask = el("button", { onclick: async () => {
      const text = area.value.trim();
      if (!text) { area.hidden = false; area.focus(); return; }
      if (await request(page, title, text, ["slide-change"])) { area.value = ""; said.textContent = "Asked: Claude changes it at Build slides."; }
    } }, "✎ Ask for a change");
    const drop = el("button", { onclick: async () => {
      if (!confirm("Take this slide out of the presentation (at the next Build slides)?")) return;
      if (await request(page, title, "Drop this slide.", ["slide-drop"])) said.textContent = "Asked: the slide goes at Build slides.";
    } }, "✕ Drop slide");
    let added = false;
    onStatus(() => {
      if (added) return;
      added = true;
      box.append(area, el("div", { class: "ks-actions" }, ask, drop, ...buildBox(deck, "⚙ Build slides"), said));
    });
  }

  /* ---------------------------------------------------------------- the show */
  function show(stage) {
    const params = new URLSearchParams(location.search);
    const presenter = params.has("presenter");
    const deck = stage.dataset.deck;
    const slides = () => [...stage.querySelectorAll(".kslide")];
    let current = Math.max(0, (parseInt(location.hash.slice(1), 10) || 1) - 1);
    const channel = "BroadcastChannel" in window ? new BroadcastChannel("kea-show-" + deck) : null;
    let side = null, nextBox = null, notesBox = null, clock = null;
    const started = Date.now();
    if (presenter) {
      document.body.classList.replace("ks-show", "ks-presenter");
      nextBox = el("div", { class: "ks-next" });
      notesBox = el("div", { class: "ks-pnotes" });
      clock = el("div", { class: "ks-clock" });
      side = el("div", { class: "ks-side" }, clock, el("small", {}, "Next"), nextBox, notesBox);
      document.body.append(side);
      setInterval(tick, 1000);
    }
    function tick() {
      const seconds = Math.floor((Date.now() - started) / 1000);
      const time = new Date().toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
      clock.replaceChildren(el("span", {}, Math.floor(seconds / 60) + ":" + String(seconds % 60).padStart(2, "0")),
        el("small", {}, "slide " + (current + 1) + " of " + slides().length + " · " + time));
    }
    function go(index, quiet) {
      const all = slides();
      if (!all.length) return;
      current = Math.max(0, Math.min(all.length - 1, index));
      all.forEach((slide, number) => slide.classList.toggle("on", number === current));
      history.replaceState(null, "", location.pathname + location.search + "#" + (current + 1));
      if (presenter) {
        const next = all[current + 1];
        nextBox.replaceChildren(next ? next.cloneNode(true) : el("p", {}, "End of the presentation."));
        const notes = all[current].querySelector(".ks-notes-src");
        notesBox.innerHTML = notes && notes.innerHTML.trim() ? notes.innerHTML : "<p><i>No notes for this slide.</i></p>";
        tick();
      }
      if (channel && !quiet) channel.postMessage({ slide: current });
    }
    if (channel) channel.onmessage = event => go(event.data.slide, true);
    document.addEventListener("keydown", event => {
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      const key = event.key;
      if (["ArrowRight", "PageDown", " ", "n", "Enter"].includes(key)) go(current + 1);
      else if (["ArrowLeft", "PageUp", "Backspace", "P"].includes(key)) go(current - 1);
      else if (key === "Home") go(0);
      else if (key === "End") go(slides().length - 1);
      else if (key === "f" && document.documentElement.requestFullscreen) {
        if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen();
      } else if (key === "p" && !presenter) window.open(location.pathname + "?presenter#" + (current + 1), "kea-presenter");
      else if (key === "Escape" && !document.fullscreenElement && !presenter) location.href = stage.dataset.back;
      else return;
      event.preventDefault();
    });
    stage.addEventListener("click", event => {
      if (event.target.closest("a")) return;
      const box = stage.getBoundingClientRect();
      go(event.clientX < box.left + box.width / 3 ? current - 1 : current + 1);
    });
    const hint = document.querySelector(".ks-hint");
    if (hint) setTimeout(() => hint.classList.add("off"), 3500);
    go(current, true);
    if (served) {
      fetch(BASE + "api/status", { credentials: "same-origin" }).then(response => response.ok ? response.json() : null)
        .then(status => {
          const order = status && ((status.cycle || {}).deck_orders || {})[deck];
          if (applyOrder(stage, ":scope > .kslide", order)) {
            slides().forEach((slide, index) => { const number = slide.querySelector(".ks-num"); if (number) number.textContent = index + 1; });
            go(current, true);
          }
        }).catch(() => {});
    }
    if (params.has("print")) {
      const images = [...stage.querySelectorAll("img")];
      Promise.all(images.map(image => image.complete ? null : new Promise(done => { image.onload = image.onerror = done; })))
        .then(() => setTimeout(() => window.print(), 300));
    }
  }

  function start() {
    const stage = document.getElementById("ks-stage");
    if (stage) return show(stage);
    const deck = document.getElementById("ks-deck");
    if (deck) deckPage(deck);
    const index = document.getElementById("ks-index");
    if (index) indexPage(index);
    const slide = document.getElementById("ks-slide");
    if (slide) slidePage(slide);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
