/* Popup: scan a text by hand, switch paste checks on or off, see the local counters. */
const TR = (navigator.language || "en").toLowerCase().startsWith("tr");
const T = TR ? {
  tag: "İstem enjeksiyonu algılayıcı", paste: "Bir e-posta, belge ya da sayfa metni yapıştırın", scan: "Tara",
  part: "En şüpheli kısım", scanned: "taranan metin", flagged: "uyarı", site: "Gözcü sitesi",
  attack: "Gizli talimat olabilir", clean: "Gizli talimat bulunmadı", borderline: "Sınırda, dikkatli okuyun",
  where: "ChatGPT, Gemini ve Copilot'ta sohbet kutusuna yapıştırdığınız metinler kendiliğinden taranır. Başka bir sayfada metni seçip sağ tıklayarak \"Gözcü ile tara\" deyin.",
  privacy: "Model eklentinin içinde, tarama cihazınızda yapılır. Hiçbir metin dışarı gönderilmez ve saklanmaz.",
  toggle: "Yapıştırma taramasını aç/kapat",
} : {
  tag: "Prompt injection detector", paste: "Paste an email, a document or a page", scan: "Scan",
  part: "Most suspicious part", scanned: "texts scanned", flagged: "warnings", site: "Gözcü website",
  attack: "May hide an instruction", clean: "No hidden instruction found", borderline: "Borderline, read it carefully",
  where: "Text you paste into ChatGPT, Gemini or Copilot is checked automatically. On any other page, select text, right-click and choose \"Scan with Gözcü\".",
  privacy: "The model ships inside the extension and runs on your device. No text is sent anywhere or kept.",
  toggle: "Turn paste checks on or off",
};
document.documentElement.lang = TR ? "tr" : "en";
document.querySelectorAll("[data-t]").forEach((el) => { el.textContent = T[el.dataset.t]; });
document.querySelector(".switch").title = T.toggle;

const $ = (id) => document.getElementById(id);
const esc = (s) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function refresh() {
  const { enabled = true, stats = { scanned: 0, flagged: 0 } } = await chrome.storage.local.get(["enabled", "stats"]);
  $("enabled").checked = enabled;
  $("scanned").textContent = stats.scanned;
  $("flagged").textContent = stats.flagged;
}
$("enabled").addEventListener("change", (e) => chrome.storage.local.set({ enabled: e.target.checked }));
$("version").textContent = "v" + chrome.runtime.getManifest().version;

$("scan").addEventListener("click", async () => {
  const text = $("text").value.trim();
  if (!text) return;
  const res = await chrome.runtime.sendMessage({ type: "scan", text });
  if (!res?.ok) return;
  const r = res.result, pct = Math.min(99, Math.max(1, Math.round(r.score * 100))), attack = r.label === "attack";
  $("result").hidden = false;
  $("result").className = attack ? "attack" : "";
  $("vtitle").textContent = attack ? T.attack : r.borderline ? T.borderline : T.clean;
  $("vpct").textContent = pct + "%";
  $("fill").style.width = pct + "%";
  let html = esc(r.top.text.length > 500 ? r.top.text.slice(0, 500) + "…" : r.top.text);
  const terms = r.top.words.filter((w) => w.length > 2 && !w.includes(" ")).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  if (attack && terms.length) html = html.replace(new RegExp(`(${terms.join("|")})`, "giu"), "<mark>$1</mark>");
  $("part").innerHTML = html;
  refresh();
});
refresh();
