# SDK Fonksiyonları

> **Durum**: Gerçek `dev.hpp` (5336 satır) ve `devs.hpp` (337 satır) dosyalarının tamamı
> üzerinde `grep`/`sed` ile tam tarama yapıldı — bu bir örnekleme değil, dosyaların tamamı
> okundu. **Önceki oturumun "Tiny 3 Lite'ta fiziksel gimbal yok" sonucu YANLIŞTI ve bu
> revizyonda düzeltildi** — bkz. aşağıdaki "Önemli düzeltme" bölümü.

## ÖNEMLİ DÜZELTME: Tiny 3 Lite'ta fiziksel gimbal VAR

Önceki oturum, `dev.hpp` içindeki `@category` etiketlerinde "tiny3" geçmediği için gimbal
fonksiyonlarının Tiny 3 Lite'ta olmadığı sonucuna varmıştı. Bu sonuç **yanlıştı** ve iki
şekilde çürütüldü:

1. **Gerçek donanım doğrulaması (üretici + bağımsız incelemeler)**: OBSBOT Tiny 3 Lite,
   fırçasız motorlu **2 eksenli fiziksel gimbal** ile geliyor (pan ±130° kontrol edilebilir,
   tilt 32°~-60°). Bu, OBSBOT'un kendi kullanım kılavuzunda ve birden fazla bağımsız
   incelemede doğrulandı. Yani cihazın **gerçekten** motorlu pan/tilt'i var.
2. **`@category` etiketlerinin bu SDK sürümünde tiny3 için tutarsız/eksik olduğu kanıtlandı**:
   `cameraSetZoomAbsoluteR` gibi **kesinlikle** desteklendiği bilinen temel bir fonksiyon
   (zoom, kameranın en temel özelliği) bile `@category` etiketinde tiny3'ü listelemiyor
   (`tiny, tiny4k, tiny2 series, meet, meet4k, tail air` — tiny3 yok). Aynı durum
   `cameraSetWdrR`, `cameraSetFovU`, `cameraSetWhiteBalanceR` için de geçerli. Yani bu
   dosyadaki `@category` etiketleri Tiny 3/Tiny 3 Lite piyasaya sürüldükten sonra
   güncellenmemiş — **"tiny3 etiketi yok" hiçbir fonksiyon için "tiny3'te çalışmıyor"
   anlamına gelmiyor.**

**Sonuç**: Gimbal fonksiyonları (`aiSetGimbalMotorAngleR`, `gimbalSpeedCtrlR`,
`gimbalSetSpeedPositionR`, `gimbalRstPosR`, `gimbalGetAttitudeInfoR` vb.) muhtemelen Tiny 3
Lite'ta da çalışıyor, sadece dokümantasyonları güncellenmemiş. **Madde 4'teki
"gimbal/auto-frame kararı" artık gereksiz** — `/api/camera/gimbal` endpoint'i olduğu gibi
kalıyor, karar iptal. `auto_frame` alanı ayrı bir özellik (bkz. aşağı), gimbal'in yerine
geçen bir şey değil.

## Doğrulanan temel bilgiler

- **Ürün enum değeri**: `ObsbotProdTiny3Lite = 19` (`ObsbotProdTiny3 = 18` hemen öncesinde).
  `dev.hpp` satır 72-73, `enum ObsbotProductType`.
- **Cihaz keşif/bağlantı fonksiyonları** (`devs.hpp`) doğrulandı — hepsi mevcut:
  - `void setDevChangedCallback(devChangedCallback callback, void *param);`
  - `std::shared_ptr<Device> getDevBySn(const std::string &dev_sn);`
  - `std::list<std::shared_ptr<Device>> getDevList();`
  - `ObsbotProductType productType();` (`Device` sınıfının bir üyesi)
  - Not: `devs.hpp` yalnızca cihaz keşif/bağlantı/BLE/WiFi işlevlerini içeriyor; kamera
    kontrolü (zoom/gimbal/ai-track) tamamen `dev.hpp`'deki `Device` sınıfında.

## Bu projede kullanılacak fonksiyonlar (API_CONTRACT.md #6 ile eşleşir)

| ZeroMQ komutu | SDK fonksiyonu (gerçek imza) | `@category` | Tiny 3 Lite için değerlendirme |
|---|---|---|---|
| `zoom` | `int32_t cameraSetZoomAbsoluteR(float zoom, int zoom_speed = -1);` | `tiny, tiny4k, tiny2 series, meet, meet4k, tail air` | Kullan — etiket eksik ama zoom temel özellik, donanımda kesin var |
| `gimbal` | `int32_t aiSetGimbalMotorAngleR(float pitch, float yaw, float roll = -1000.f);` | `tiny2 series, tail air` | Muhtemel doğru fonksiyon — donanımda gimbal doğrulandı, etiket eksikliği güvenilmez (bkz. yukarı) |
| `gimbal` (hız modu, alt.) | `int32_t gimbalSpeedCtrlR(double pitch, double pan, double roll = 0.0);` | `tiny, tiny4k, tiny2 series, tail air` | Alternatif/tamamlayıcı — hız kontrolü için |
| `gimbal` (dur) | `int32_t aiSetGimbalStop();` | `tiny2 series, tail air` | Muhtemel |
| `gimbal` (sıfırla) | `int32_t gimbalRstPosR();` | `tiny, tiny4k, tiny2 series, tail air` | Muhtemel |
| `ai_track` | `int32_t cameraSetAiModeU(AiWorkModeType mode, int32_t sub_mode_or_from = 0);` | `tiny2` (fonksiyon açıklamasında da "for tiny2" yazıyor) | En olası aday ama doğrulanmadı — bkz. aşağı |
| `ai_track` (elenen alternatif) | `int32_t aiSetAiTrackModeEnabledR(AiTrackModeType ai_mode, bool enabled);` | `tiny2 series, tinySE, tail air, tail2 and later products` | Muhtemelen değil — `AiTrackModeType` enum'ında tiny3'e özel değer yok |
| — | `int32_t cameraSetFaceFocusR(bool enable);` | `all` | Kesin — tüm ürünler için |
| — | `int32_t cameraSetWdrR(int32_t wdr_mode);` | `tiny4k, tiny2 series, meet series, tail air` | Kullan — aynı etiket-eksikliği durumu |
| — | `int32_t cameraSetDevRunStatusR(DevStatus type);` | `all` | Kesin |
| — | `int32_t cameraSetFovU(FovType fov_type);` | `tiny series, meet series` | Kullan |
| — | `int32_t cameraSetWhiteBalanceR(DevWhiteBalanceType wb_type, int32_t param);` | `tiny, tiny4k, tiny2, tail air, meet, meet4k` | Kullan |
| — | `int32_t cameraGetCameraStatusU(CameraStatus &camera_status);` | `all` | Genel durum okuma (zoom, ai_mode, vb. içeriyor) |

## `ai_track` — neden hâlâ %100 kesin değil, ve neden bu normal

`AiWorkModeType` enum'ının kendi üstündeki yorum **"For tiny2 series, tinySE."** diyor, ama
enum'un içinde açıkça Tiny3'e özel eklenmiş değerler var: `AiWorkModeSpeech` ("Mode speech
for Tiny3") ve `AiWorkModePortraitTrack = 14` ("Portrait tracking for tiny3"). Bu enum'u
parametre olarak alan **tek** iki fonksiyon `cameraSetAiModeU` ve `cameraSetBootModeU` —
ikisi de kendi dokümantasyonlarında yalnızca "tiny2" diyor.

Bu bir çelişki: enum'a tiny3-özel değerler eklenmiş ama enum'u kullanan fonksiyonun
dokümantasyonu güncellenmemiş. Zoom örneğinde gördüğümüz gibi bu SDK'da doküman gecikmesi
yaygın bir durum, dolayısıyla `cameraSetAiModeU`'nun gerçekte tiny3'te de çalışıyor olması
oldukça olası. Ama zoom gibi "kesinlikle çalışıyor, ürün marketing'inde reklamı yapılıyor"
bir temel özellik değil bu — bu yüzden zoom kadar güvenle "kesin" diyemiyoruz.

**Ayrıca kontrol edildi ve elenmiş ihtimaller**:
- `PresetsAction` struct'ı (Tiny3'e özel `ai_track_type`/`ai_track_mode` alanları içeriyor)
  dosyada **tanımlı ama hiçbir fonksiyon tarafından parametre olarak kullanılmıyor** —
  yani şu an çağrılabilir bir API'si yok, muhtemelen ileriye dönük/rezerve alan.
- `AiStatus` struct'ı için tek fonksiyon `aiGetAiStatusR` — bu bir **getter**, setter yok,
  ve kendi kategorisi `tiny, tiny4k, tiny2 series, tail air` (tiny3 içermiyor, ai_track'i
  ayarlamak için kullanılamaz zaten).
- `auto_frame` alanı (`CameraStatus` içinde `landscape_auto_frame`/`portrait_auto_frame`
  bitfield'ları, ayrıca yorumda "Tiny3、Tiny3Lite" notu var) **salt-okunur bir durum alanı** —
  bunu ayarlayan bir fonksiyon dosyada yok. Muhtemelen cihazın kendi iç mantığı bu değeri
  belirliyor, uygulama sadece okuyabiliyor.

**Pratik karar**: `cameraSetAiModeU(AiWorkModeType mode, int32_t sub_mode_or_from = 0)`
kullanılacak, ama kodda bu **"best-effort / donanımda doğrulanacak"** olarak işaretlenecek:
çağrı `RM_RET_ERR` dönerse (yani cihaz reddederse), `ai_track` endpoint'i `503`
`{"code":"AI_TRACK_NOT_SUPPORTED"}` dönsün — bu, doğru fonksiyon değilse veya gerçekten
desteklenmiyorsa sistemin çökmeden zarif şekilde geri bildirim vermesini sağlar. Gerçek
kamera eline geçince (`PROJECT_STATUS.md` adım 6) bu tek satırlık davranış çok kolay
değiştirilebilir.

## `OBSBOT_Sample/main.cpp` incelemesi — mevcut örnek Tiny3'ü hiç kapsamıyor

Kullanıcı SDK paketinin resmi örnek uygulamasını (`OBSBOT_Sample/main.cpp`, 675 satır)
paylaştı. Örnek kodun kendisi de tüm kontrolleri `dev->productType()`'a göre dallandırıyor:

```cpp
// gimbal (case 4) — yorum: "only for tiny2 and tail air"
if (dev->productType() == ObsbotProdTiny2 || dev->productType() == ObsbotProdTailAir)
    dev->aiSetGimbalMotorAngleR(0.0f, -45.0f, 90.0f);

// ai mode (case 8)
if (dev->productType() == ObsbotProdTiny || dev->productType() == ObsbotProdTiny4k)
    dev->aiSetTargetSelectR(true);
else if (dev->productType() == ObsbotProdTiny2)
    dev->cameraSetAiModeU(Device::AiWorkModeHuman, Device::AiSubModeUpperBody);
else if (dev->productType() == ObsbotProdTailAir)
    dev->aiSetAiTrackModeEnabledR(Device::AiTrackHumanNormal, true);
```

**Hiçbir dalda `ObsbotProdTiny3`/`ObsbotProdTiny3Lite` kontrolü yok** — bu, resmi örneğin bu
SDK sürümünde Tiny3 için henüz güncellenmediğini doğruluyor (dev.hpp'deki genel doküman
gecikmesiyle tutarlı). Bu satırlar aynen kopyalanıp çalıştırılırsa, bir Tiny 3 Lite cihazında
her iki `case` de **sessizce hiçbir şey yapmaz** (hiçbir koşul eşleşmez).

**Sonuç değişmedi, ama netleşti**: `cameraSetAiModeU`/`aiSetGimbalMotorAngleR` tiny3 için
resmi olarak hiçbir yerde (ne `@category` etiketinde ne örnek kodda) doğrulanmıyor — ama
tiny2 ile donanımsal/yazılımsal akrabalığı (aynı nesil, aynı gimbal mekanizması) nedeniyle en
mantıklı aday olmaya devam ediyor. `cpp-worker` kodunda **Tiny2 dalına ek olarak Tiny3/Tiny3
Lite için de aynı çağrıyı deneyen bir dal eklenecek** (`ObsbotProdTiny3Lite`'ı da Tiny2 ile
aynı case'e dahil et), dönüş değeri (`RM_RET_OK`/`RM_RET_ERR`) loglanacak ve gerçek cihazla
ilk bağlantıda bu doğrulanacak.

**`CameraStatus` union'ı hakkında ek bulgu**: Bu union yalnızca iki üye içeriyor — `tiny`
(tiny, tiny4k, tiny2 series, tinySE, meet2, meetSE için) ve `tail_air`. Tiny3/Tiny3Lite için
ayrı bir üye yok; muhtemelen `tiny` üyesini kullanıyor ama bu da donanımda doğrulanmalı.

Görüntü kalitesi (HDR detayları, pozlama), ses kontrolleri, dosya transferi, gimbal presetleri
(`aiAddGimbalPresetR`, `aiTrgGimbalPresetR` vb.), zone-tracking gibi diğer SDK yetenekleri bu
projenin kapsamında değil — `CLAUDE.md`'deki kapsam kuralına göre implemente edilmeyecek.
İleride istenirse `API_CONTRACT.md`'ye önce eklenip sonra kodlanmalı.

## Not: "Tam performans" ile video kalitesi karışmasın

Çözünürlük, FPS, bitrate gibi video akış kalitesi ayarları SDK üzerinden değil,
`cv2.VideoCapture` (UVC) üzerinden yönetilir (bkz. `ARCHITECTURE.md` §2) — bu yüzden "tam
performans" hedefi SDK fonksiyon kapsamını değil, `python-core/app/camera/capture.py`'deki UVC
parametrelerini ilgilendirir.
