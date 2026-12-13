/* Gözcü extension, background: loads the first stage once and answers scan requests.
 * Nothing leaves the device: no fetch to any server, the model ships inside the extension. */
importScripts("gozcu.js");

let detector = null;
async function getDetector() {
  if (!detector) {
    const model = await (await fetch(chrome.runtime.getURL("model.json"))).json();
    detector = new self.Gozcu.Detector(model);
  }
  return detector;
}

async function scan(text) {
  const d = await getDetector();
  const r = d.detect(text.slice(0, 20000));
  return {
    score: r.score, label: r.label, borderline: r.borderline, language: r.language, ms: r.ms,
    top: { text: r.top.text, whole_text: r.top.whole_text, parts: r.top.parts, words: r.top.words.map((w) => w.term) },
    version: d.version,
  };
}

async function count(label) {
  const { stats = { scanned: 0, flagged: 0 } } = await chrome.storage.local.get("stats");
  stats.scanned += 1;
  if (label === "attack") stats.flagged += 1;
  await chrome.storage.local.set({ stats });
}

chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  if (msg?.type === "scan" && typeof msg.text === "string") {
    scan(msg.text).then(async (r) => { await count(r.label); reply({ ok: true, result: r }); })
      .catch((e) => reply({ ok: false, error: String(e) }));
    return true; // answer asynchronously
  }
  return false;
});

chrome.runtime.onInstalled.addListener(async () => {
  chrome.contextMenus.create({ id: "gozcu-scan", title: chrome.i18n.getMessage("menu"), contexts: ["selection"] });
  const { enabled } = await chrome.storage.local.get("enabled");
  if (enabled === undefined) await chrome.storage.local.set({ enabled: true });
});

// Selected text on any page: scan it here, then show the card in that tab (activeTab allows it).
chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId !== "gozcu-scan" || !info.selectionText || !tab?.id) return;
  const result = await scan(info.selectionText);
  await count(result.label);
  await chrome.scripting.insertCSS({ target: { tabId: tab.id }, files: ["content.css"] }).catch(() => {});
  await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["content.js"] }).catch(() => {});
  chrome.tabs.sendMessage(tab.id, { type: "show", result, source: "selection" }).catch(() => {});
});
