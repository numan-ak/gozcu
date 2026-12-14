# Gözcü for Chrome: privacy policy

*Last updated: 14 December 2026*

**In short: the extension collects nothing. Your text is checked on your device and is never sent anywhere or stored.**

## What the extension reads

- **Text you paste** into the chat box on chatgpt.com, gemini.google.com and copilot.microsoft.com, at the moment you paste it.
- **Text you select** on a page and choose to scan with the right-click menu (*Scan with Gözcü*).
- **Text you paste into the extension window** and scan by hand.

This text is passed to the detection model that ships inside the extension (`model.json`) and is checked in your browser. The result card is shown on the page. The text is then discarded.

## What the extension stores

Only three values, kept in Chrome's local extension storage on your device:

- whether paste checks are switched on,
- how many texts were scanned,
- how many of them were flagged.

No text, no result, no address of the page you were on.

## What the extension sends

Nothing. The extension makes no network request; its only `fetch` loads the bundled model file from inside the extension. There are no analytics, no tracking and no third parties. Nothing is sold or shared, because nothing is collected.

## Permissions

| Permission | Why |
|---|---|
| `storage` | The on/off switch and the two counters above. |
| `contextMenus` | The *Scan with Gözcü* item when you right-click selected text. |
| `activeTab`, `scripting` | To show the result card on the page you right-clicked, only after you choose the menu item. |
| Content script on the three chat sites | To check text at the moment you paste it into the chat box. |

## Contact

Questions: open an issue at https://github.com/numan-ak/gozcu/issues

---

# Gözcü Chrome eklentisi: gizlilik politikası

*Son güncelleme: 14 Aralık 2026*

**Kısaca: eklenti hiçbir veri toplamaz. Metniniz cihazınızda kontrol edilir; hiçbir yere gönderilmez ve saklanmaz.**

## Eklentinin okudukları

- chatgpt.com, gemini.google.com ve copilot.microsoft.com'da sohbet kutusuna **yapıştırdığınız metin**, yapıştırdığınız anda.
- Bir sayfada **seçip** sağ tık menüsünden (*Gözcü ile tara*) taramayı seçtiğiniz metin.
- Eklenti penceresine **yapıştırıp** elle taradığınız metin.

Bu metin eklentinin içinde gelen algılama modeline (`model.json`) verilir ve tarayıcınızda kontrol edilir. Sonuç kartı sayfada gösterilir, ardından metin atılır.

## Eklentinin sakladıkları

Yalnızca üç değer, cihazınızdaki Chrome eklenti deposunda:

- yapıştırma kontrolünün açık olup olmadığı,
- kaç metnin tarandığı,
- bunlardan kaçının işaretlendiği.

Metin, sonuç ya da bulunduğunuz sayfanın adresi saklanmaz.

## Eklentinin gönderdikleri

Hiçbir şey. Eklenti hiçbir ağ isteği yapmaz; tek `fetch` çağrısı eklentinin içindeki model dosyasını yükler. Analitik, izleme ya da üçüncü taraf yoktur. Hiçbir veri satılmaz ya da paylaşılmaz, çünkü hiçbir veri toplanmaz.

## İzinler

| İzin | Neden |
|---|---|
| `storage` | Aç/kapa düğmesi ve yukarıdaki iki sayaç. |
| `contextMenus` | Seçili metne sağ tıklayınca çıkan *Gözcü ile tara* seçeneği. |
| `activeTab`, `scripting` | Sonuç kartını, yalnızca menüden seçtiğinizde, sağ tıkladığınız sayfada göstermek. |
| Üç sohbet sitesinde içerik betiği | Sohbet kutusuna yapıştırdığınız anda metni kontrol etmek. |

## İletişim

Sorular için: https://github.com/numan-ak/gozcu/issues
