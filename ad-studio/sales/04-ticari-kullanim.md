# Ticari kullanım kontrol listesi

Kısa cevap: **Evet, gelir elde edebilirsin.** Müşteri işinde **fotoğraf modu** (Ollama + ElevenLabs ücretli plan + FFmpeg) lisans açısından temiz yoldur.
Sistem Durumu → **Ticari kullanım** grubu aşağıdakilerin çoğunu otomatik denetler.

## Sıfır maliyetli kurulum
Ayarlar → **Ücretsiz profili uygula**: lokal ses (Chatterbox) + SDXL; Stüdyo'da **İşletmenin fotoğrafları**.
1. Ses: `D:\voicestudio` açıkken Ayarlar → Seslendirme → **Lokal uygulama → Algıla**. Uygulama yoksa `pip install -r backend/requirements-local-tts.txt` (Chatterbox). Her iki durumda altyazı senkronu için `pip install faster-whisper`.
   voicestudio'nun kullandığı ses modelinin lisansına bak: XTTS-v2 ve F5-TTS ağırlıkları ticari değil; Chatterbox, Kokoro ticari kullanıma uygun.
2. Ayarlar → Seslendirme → kendi sesini 15-20 sn sessiz odada kaydedip **Referans ses yükle**.
3. İlk videoda Türkçe telaffuzu dinle. Yetersizse yalnızca o müşteri için ElevenLabs ücretli plana geç (paket fiyatı bunu karşılar).
Sistem Durumu → Ticari kullanım → **Video başı maliyet: 0 TL** görünmeli.

## Firma kurmanın gerçek sabit giderleri
| Kalem | Not |
|---|---|
| Vergi kaydı (şahıs şirketi / serbest meslek) | Açılış masrafı + aylık muhasebeci ücreti; muhasebeciden teklif al |
| Elektrik | RTX 5080 tam yükte ≈ 0,5 kWh/saat; reklam başı birkaç dakika |
| Telefon + internet | Zaten var |
| Opsiyonel: ElevenLabs ücretli plan | Sadece lokal ses yetmezse |
İlk müşterinin aylık paketi (3.000 TL+) bu giderleri karşılar.

## Lisanslar
| Bileşen | Ticari kullanım |
|---|---|
| AdForge kodu | Senin |
| Ollama (MIT), gemma3 (Gemma kullanım şartları), qwen2.5/qwen3 (çoğu boyut Apache 2.0) | Uygun |
| FFmpeg, ComfyUI (araç olarak), Chatterbox (MIT), faster-whisper (MIT), Montserrat (OFL) | Uygun |
| ElevenLabs **ücretsiz** plan | **Uygun değil**; Starter veya üstü ücretli plan gerekir |
| FLUX.1 [dev], FLUX.1 Kontext [dev] (ve bunları kullanan PuLID-Flux) | Ağırlıklar ticari olmayan lisanslı → müşteri işinde kullanma (ya da BFL'den ticari lisans al) |
| SDXL / Juggernaut XL, FLUX.1 [schnell], Qwen-Image, Wan 2.1/2.2 | Uygun (kullanmadan önce model sayfasındaki güncel lisansa bir kez bak) |
| Müzik | Yalnızca telifsiz kütüphaneler (YouTube Ses Kitaplığı, Pixabay Music vb.) |

## Her müşteri için
- [ ] Fotoğrafları işletme kendisi gönderdi veya yazılı izin verdi (sözleşme madde 3).
- [ ] Videoda tanınabilir kişi (çalışan/müşteri) varsa rızası alındı (KVKK).
- [ ] Fiyat, kampanya ve iddialar işletmenin onayından geçti (yanıltıcı reklam olmasın).
- [ ] Gerçekçi AI görüntü kullanıldıysa Instagram/TikTok/YouTube'da "AI ile oluşturuldu" etiketi açıldı.
- [ ] Ses başka bir kişinin sesinden klonlanmadı (yalnızca hazır sesler veya izinli kendi sesin).

## Senin tarafın
- [ ] ElevenLabs ücretli plan (müşteri işinden önce).
- [ ] Fatura kesebilmek için vergi kaydı: şahıs şirketi veya serbest meslek. 29 yaş altıysan "genç girişimci" istisnasını muhasebecine sor.
- [ ] Gelir ve tahsilatları AdForge → Firmalar → tahakkuk ile takip et.

## Kendi YouTube kanalların (belgesel/shorts)
- Para kazanmak için YouTube İş Ortağı Programı şartları (abone + izlenme süresi) gerekir.
- Tamamen otomatik, birbirine benzeyen videolar "tekrarlayan / yeniden kullanılmış içerik" sayılıp gelirden çıkarılabilir: her bölümde özgün senaryo, gerçek araştırma ve senin kurgu kararların olsun.
- Gerçekçi AI içerikte YouTube'un "değiştirilmiş veya sentetik içerik" beyanı zorunlu.

> Hukuki danışmanlık değildir; düzenli gelir başladığında muhasebeci/avukatla kontrol et.
