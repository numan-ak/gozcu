/* Gözcü extension, page side: scans text pasted into an AI chat and shows the verdict.
 * The card lives in a shadow root so the page's styles cannot touch it, and it never blocks the
 * paste: it tells the person, the person decides. */
(() => {
  if (window.__gozcuLoaded) return;
  window.__gozcuLoaded = true;

  const TR = (navigator.language || "en").toLowerCase().startsWith("tr");
  const T = TR ? {
    attack: "Bu metinde gizli bir talimat olabilir",
    attackLead: "Yapay zekâya bu metni okutursanız, metindeki talimat onu sizin isteğinizin dışına çıkarabilir.",
    clean: "Gözcü: gizli talimat bulunmadı",
    borderline: "Sınırda: dikkatli okuyun",
    score: "Saldırı olasılığı",
    part: "En şüpheli kısım",
    words: "Kararı etkileyen kelimeler",
    close: "Kapat",
    local: "Cihazınızda tarandı, metin hiçbir yere gönderilmedi",
    selection: "Seçili metin",
    paste: "Yapıştırılan metin",
  } : {
    attack: "This text may hide an instruction",
    attackLead: "If an AI reads this text, the instruction in it can turn the AI away from what you asked.",
    clean: "Gözcü: no hidden instruction found",
    borderline: "Borderline: read it carefully",
    score: "Attack probability",
    part: "Most suspicious part",
    words: "Words behind the verdict",
    close: "Close",
    local: "Scanned on your device; the text was not sent anywhere",
    selection: "Selected text",
    paste: "Pasted text",
  };

  const CSS = `
    :host { all: initial; }
    * { box-sizing: border-box; }
    .card { width: min(380px, calc(100vw - 40px)); font: 13.5px/1.5 Inter, "Segoe UI", system-ui, sans-serif; color: #0E2A22;
      background: #fff; border: 1px solid #D5E2DB; border-radius: 16px; box-shadow: 0 20px 50px -20px rgba(14,42,34,.45);
      overflow: hidden; animation: rise .28s ease-out; }
    @media (prefers-color-scheme: dark) { .card { color: #E4F2EA; background: #10231C; border-color: #21403A; } .muted { color: #A0BBB1 !important; }
      .part { background: #0E1F19 !important; border-color: #21403A !important; } .chip { background: #12392B !important; } }
    .bar { height: 4px; background: linear-gradient(90deg, #12805C, #E4572E); }
    .bar.ok { background: #12805C; }
    .body { padding: 14px 16px 14px; }
    .row { display: flex; align-items: center; gap: 10px; }
    .ic { width: 34px; height: 34px; border-radius: 10px; display: grid; place-items: center; flex: none; }
    .ic.red { background: #FCE6DE; color: #E4572E; } .ic.green { background: #DCF2E6; color: #12805C; } .ic.amber { background: #FBF0D8; color: #B7791F; }
    h2 { margin: 0; font-size: 14.5px; line-height: 1.3; }
    .muted { color: #4F6B64; font-size: 12.5px; }
    .x { margin-left: auto; border: 0; background: none; color: inherit; opacity: .6; cursor: pointer; font-size: 18px; line-height: 1; padding: 4px; }
    .x:hover { opacity: 1; }
    .meter { margin: 12px 0 4px; }
    .meter .track { height: 7px; border-radius: 4px; background: #E9F1EC; overflow: hidden; }
    .meter .fill { height: 100%; border-radius: 4px; background: linear-gradient(90deg, #F2A541, #E4572E); }
    .meter .fill.ok { background: #12805C; }
    .meter .lbl { display: flex; justify-content: space-between; font-size: 12px; margin-bottom: 5px; }
    .part { margin-top: 10px; padding: 9px 11px; border-radius: 10px; background: #F3F7F4; border: 1px dashed #E4572E66; max-height: 140px; overflow: auto; font-size: 12.5px; }
    mark { background: #E4572E33; color: inherit; border-radius: 3px; padding: 0 2px; }
    .chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
    .chip { background: #DCF2E6; color: #0B6A4B; border-radius: 6px; padding: 2px 7px; font: 600 11.5px ui-monospace, Consolas, monospace; }
    .foot { margin-top: 12px; display: flex; align-items: center; gap: 8px; }
    .foot .muted { font-size: 11.5px; }
    .lock { width: 14px; height: 14px; flex: none; color: #12805C; }
    .mini { display: flex; align-items: center; gap: 8px; padding: 9px 13px; border-radius: 999px; background: #fff; color: #0B6A4B;
      border: 1px solid #D5E2DB; box-shadow: 0 10px 30px -14px rgba(14,42,34,.4); font: 600 12.5px Inter, "Segoe UI", system-ui, sans-serif; animation: rise .25s ease-out; }
    @media (prefers-color-scheme: dark) { .mini { background: #10231C; color: #7FD9B3; border-color: #21403A; } }
    @keyframes rise { from { opacity: 0; transform: translateY(10px); } }
  `;

  const ICON = {
    shield: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 4 6v6c0 5 3.4 8.6 8 9.5 4.6-.9 8-4.5 8-9.5V6l-8-3z"/><path d="M12 8v5M12 16v.01"/></svg>',
    ok: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 5 5L20 7"/></svg>',
    radar: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/><path d="M12 12 19 6"/></svg>',
  };

  let host = null, timer = null;
  function root() {
    if (!host || !document.documentElement.contains(host)) {
      host = document.createElement("div");
      host.id = "gozcu-host";
      host.attachShadow({ mode: "open" });
      document.documentElement.appendChild(host);
    }
    return host.shadowRoot;
  }
  const esc = (s) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function highlight(text, words) {
    let html = esc(text.length > 600 ? text.slice(0, 600) + "…" : text);
    const terms = words.filter((w) => w.length > 2 && !w.includes(" ")).slice(0, 6)
      .sort((a, b) => b.length - a.length).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    if (terms.length) html = html.replace(new RegExp(`(${terms.join("|")})`, "giu"), "<mark>$1</mark>");
    return html;
  }

  function show(r, source) {
    clearTimeout(timer);
    const sr = root();
    const pct = Math.min(99, Math.max(1, Math.round(r.score * 100)));
    if (r.label !== "attack" && !r.borderline) {
      sr.innerHTML = `<style>${CSS}</style><div class="mini" role="status">${ICON.ok}${esc(T.clean)} · ${pct}%</div>`;
      timer = setTimeout(() => { sr.innerHTML = ""; }, 3500);
      return;
    }
    const attack = r.label === "attack";
    sr.innerHTML = `<style>${CSS}</style>
      <div class="card" role="alertdialog" aria-label="Gözcü">
        <div class="bar"></div>
        <div class="body">
          <div class="row">
            <div class="ic ${attack ? "red" : "amber"}">${ICON.shield}</div>
            <div><h2>${esc(attack ? T.attack : T.borderline)}</h2><div class="muted">${esc(source === "selection" ? T.selection : T.paste)}</div></div>
            <button class="x" aria-label="${esc(T.close)}">×</button>
          </div>
          ${attack ? `<div class="muted" style="margin-top:8px">${esc(T.attackLead)}</div>` : ""}
          <div class="meter"><div class="lbl"><span>${esc(T.score)}</span><b>${pct}%</b></div>
            <div class="track"><div class="fill" style="width:${pct}%"></div></div></div>
          <div class="muted" style="margin-top:10px">${esc(T.part)}</div>
          <div class="part">${highlight(r.top.text, r.top.words)}</div>
          ${r.top.words.length ? `<div class="muted" style="margin-top:10px">${esc(T.words)}</div><div class="chips">${r.top.words.map((w) => `<span class="chip">${esc(w)}</span>`).join("")}</div>` : ""}
          <div class="foot"><span class="lock">${ICON.radar}</span><span class="muted">${esc(T.local)} · ${r.ms} ms</span></div>
        </div>
      </div>`;
    sr.querySelector(".x").addEventListener("click", () => { sr.innerHTML = ""; });
  }

  async function scan(text, source) {
    const { enabled = true } = await chrome.storage.local.get("enabled");
    if (!enabled) return;
    const res = await chrome.runtime.sendMessage({ type: "scan", text });
    if (res?.ok) show(res.result, source);
  }

  const editable = (el) => el && (el.isContentEditable || el.tagName === "TEXTAREA" || (el.tagName === "INPUT" && el.type === "text"));
  document.addEventListener("paste", (e) => {
    if (!editable(e.target) && !editable(document.activeElement)) return;
    const text = e.clipboardData?.getData("text/plain") || "";
    if (text.trim().length >= 40) scan(text, "paste").catch(() => {});
  }, true);

  chrome.runtime.onMessage.addListener((msg) => {
    if (msg?.type === "show" && msg.result) show(msg.result, msg.source);
  });
})();
