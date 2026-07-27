# PROJE DURUMU — Session Özeti ve Devam Rehberi

Bu doküman, bu projeye başka bir AI aracıyla (veya insan geliştiriciyle) devam edebilmek için
şu ana kadar konuşulan/karar verilen her şeyin özetidir. Yeni bir oturuma başlarken bu dosyayı
ve aşağıda listelenen diğer dokümanları paylaş.

## Bu hazırlık sürecinin amacı

Bu oturumların amacı **uygulamayı bitirmek değil**, projeyi bir AI kod aracının (Claude Code
vb.) hiçbir belirsizlikle karşılaşmadan, sorulmadan başlayıp kodlayabileceği bir noktaya
getirmek: netleşmiş mimari kararlar, tam bir API sözleşmesi, doğrulanmış SDK imzaları/model
desteği, tutarlı `.env`/config kuralları ve (varsa) çalıştığı doğrulanmış küçük bir iskelet.
Bu dosyadaki "Açık noktalar / bloklayıcılar" bölümü sıfıra inene kadar hazırlık aşaması bitmiş
sayılmaz.

## Proje nedir

OBSBOT Tiny 3 Lite kamera + OBSBOT libdev SDK (C++) + YOLO görüntü işleme + FastAPI backend +
React web paneli. Kamerayı web panelinden izleyip (video akışı) ve kontrol edip (zoom, gimbal,
AI takip) kullanmayı sağlayan bir sistem. İleride (bu fazın kapsamı dışında ama mimari buna
hazır) ROS2 ve robot köpek entegrasyonu düşünülüyor.

## Paylaşılması gereken dokümanlar (bu dosyayla birlikte)

| Dosya                                         | İçerik                                                                        |
| --------------------------------------------- | ----------------------------------------------------------------------------- |
| `docs/ARCHITECTURE.md`                        | Sistem mimarisi, bileşen sorumlulukları, protokoller, soyutlama katmanları    |
| `docs/API_CONTRACT.md`                        | Tüm REST/WebSocket/ZeroMQ mesaj şemaları                                      |
| `docs/SDK_FUNCTIONS.md`                       | OBSBOT SDK'den kullanılacak fonksiyonlar (kısmen doğrulanmış imzalar)         |
| `docs/SDK_SETUP.md`                           | OBSBOT libdev SDK'sinin (header + lib) repoda tam olarak nereye kopyalanacağı |
| `.env.example` (→ `python-core/.env.example`) | Tüm config değişkenleri                                                       |
| `CLAUDE.md`                                   | AI kod aracı için kurallar, kapsam sınırları, kod stili                       |
| Repo iskeleti (zip)                           | Yukarıdaki kararlara göre oluşturulmuş boş dosya/klasör yapısı                |

Bu dosyaların hepsi birbirini referans alacak şekilde yazıldı — biri güncellenirse diğerleri de
tutarlı kalacak şekilde elden geçirilmeli.

## Şu ana kadar alınan kararlar

| Konu                                                  | Karar                                                                                                                                                                                                                                            |
| ----------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| İlk geliştirme ortamı                                 | Windows, Docker'sız                                                                                                                                                                                                                              |
| C++ (`cpp-worker`) ↔ Python (`python-core`) protokolü | ZeroMQ (REQ/REP), JSON komutlar                                                                                                                                                                                                                  |
| YOLO çalışma şekli                                    | In-process (aynı Python sürecinde), `InferenceEngine` soyutlaması arkasında — çökme izolasyonu gerekirse ileride `SubprocessYolo`'ya, güçlü makineye offload gerekirse `RemoteYolo`'ya yükseltilebilir                                           |
| YOLO modeli                                           | Şimdi standart COCO (`yolov8n.pt`), sonra fine-tune edilmiş model — sadece `.env`'deki `YOLO_MODEL_PATH` değişir                                                                                                                                 |
| Kamera/kontrol soyutlaması                            | `DeviceBridge` arayüzü — şimdi `ZmqBridge` + `MockBridge`, ileride `Ros2Bridge`                                                                                                                                                                  |
| Kapsam                                                | Tek kamera, auth/login yok, ROS2/robot köpek/Docker bu fazda implemente edilmiyor (ama mimari hazır)                                                                                                                                             |
| Donanımsız geliştirme                                 | `BRIDGE_TYPE=mock` + laptop kamerası (`CAMERA_INDEX=0`) ile `cpp-worker`'a hiç ihtiyaç duymadan video+YOLO+web-panel akışı test edilebilir                                                                                                       |
| Video ↔ kontrol bağımsızlığı                          | Video akışı UVC/OpenCV üzerinden, SDK'dan tamamen bağımsız okunuyor — `cpp-worker` çökse bile video kesilmez                                                                                                                                     |
| Python sürümü (`python-core`)                         | **3.9+** (önceki taslakta yanlışlıkla 3.11+ yazılmıştı, düzeltildi). `X \| None`/`list[str]` gibi modern tip yazımının 3.9'da çalışması için her dosyanın başına `from __future__ import annotations` konuyor — bu kural `CLAUDE.md`'ye eklendi. |
| `web-panel` frontend teknolojisi                       | **React + Vite** (Next.js önerisi değerlendirildi, mevcut dokümanlarla tutarlılık için reddedildi — bkz. Adım 6 session notu). |
| `cpp-worker` bağımlılık yönetimi (ZeroMQ/JSON)         | **vcpkg (manifest modu)** — `cpp-worker/vcpkg.json` + `CMakePresets.json`, elle indirilmiş binary yok. |
| `cpp-worker` Windows derleyicisi                       | **Sadece MSVC** — `libdev.dll`'in STL ABI'si MinGW ile uyumsuz (bkz. `ARCHITECTURE.md` §3.4). `CMakePresets.json` generator'ı `Visual Studio 17 2022`'ye sabitler. |
| `cpp-worker` dinleme portu kaynağı                     | `.env` değil, işletim sistemi ortam değişkeni `CPP_PORT` (`std::getenv`, varsayılan `5555` — bkz. `ARCHITECTURE.md` §3.3). |

`CMakeLists.txt`'deki `target_link_libraries(cpp_worker PRIVATE dev)` satırını
`target_link_libraries(cpp_worker PRIVATE libdev)` yaptım

## Mevcut durum (bu session'ın sonunda)

- Repo iskeleti oluşturuldu (`cpp-worker/`, `python-core/`, `web-panel/`, `docs/`, `scripts/`).
- Tüm Python/C++/React dosyaları **placeholder** — sadece sorumluluk yorumları var, gerçek kod
  henüz yazılmadı.
- `dev.hpp`'den 10 fonksiyonun **gerçek, doğrulanmış** C++ imzası `SDK_FUNCTIONS.md`'ye işlendi
  (zoom, gimbal x2, ai-track x2, face-focus, wdr, dev-run-status, fov, gimbal-preset x2,
  take-photos, white-balance).

## Bu session'da yapılanlar (Adım 2 — mock-first akış tamamlandı)

- `python-core/app/config.py`: `.env`'i okuyan merkezi `Settings` dataclass'ı
  (`settings` singleton). `os.environ` başka hiçbir dosyada kullanılmıyor.
- `python-core/app/bridge/device_bridge.py`: `DeviceBridge` ABC'si +
  `CameraStatus`/`GimbalState`/`AiTrackState` veri sınıfları +
  `BridgeUnavailableError`/`DeviceNotFoundError` (adım 4'te `routes_camera.py`
  bunları yakalayıp 503'e çevirecek).
- `python-core/app/bridge/mock_bridge.py`: `MockBridge` implementasyonu —
  durumu bellekte tutar, `connected=True` sabit döner.
- `python-core/app/camera/capture.py`: `CameraCapture` — arka plan thread'i,
  `cv2.VideoCapture` ile UVC okuma, kuyruksuz "son kare" deposu, kamera
  koparsa otomatik yeniden bağlanmayı dener, event loop'u bloklamaz.
- `python-core/app/api/routes_health.py`: `GET /api/health` — `API_CONTRACT.md`
  #4 ile birebir.
- `python-core/app/main.py`: FastAPI `lifespan` içinde `CameraCapture` ve
  `DeviceBridge` (bridge_type'a göre `_build_bridge()`) başlatılıyor, CORS
  ayarlanıyor, `routes_health` bağlandı.
- **Smoke test edildi**: `TestClient` ile `/api/health` → `200`,
  `{"status":"ok","camera_connected":false,"cpp_worker_connected":true,"yolo_enabled":false}`
  (bu sandbox'ta fiziksel kamera olmadığı için `camera_connected=false` —
  laptopta gerçek kamerayla `true` dönmesi beklenir).
- `zmq_bridge.py` ve `ros2` seçenekleri `_build_bridge()` içinde bilinçli
  olarak `NotImplementedError` fırlatıyor (adım 6'ya kadar).

## Bu session'da yapılanlar (Adım 6 — ZeroMQ haberleşmesi kuruldu)

- **Web paneli kararı netleşti**: Next.js önerisi değerlendirildi ama mevcut
  dokümanlarla (CLAUDE.md/ARCHITECTURE.md/README) tutarlılık için **React + Vite**
  planına devam kararı verildi — hiçbir dosya değişmedi, `CORS_ORIGINS=...:5173`
  aynen kalıyor.
- **Dokümana işlenen yeni kararlar** (kod yazmadan önce):
  - `ARCHITECTURE.md` §3.3: `cpp-worker`'ın dinleme portunu `CPP_PORT` ortam
    değişkeninden (`std::getenv`, varsayılan `5555`) okuduğu netleşti.
  - `ARCHITECTURE.md` §3.4: Windows'ta `cpp-worker`'ın **sadece MSVC** ile
    derlenmesi gerektiği (MinGW ile `libdev.dll`'in STL ABI'si uyumsuz) kural
    olarak yazıldı.
  - `docs/SDK_SETUP.md` §8: ZeroMQ/JSON bağımlılıklarının (`cppzmq`,
    `nlohmann-json`) **vcpkg manifest modu** ile yönetileceği, kurulum adımları
    eklendi.
  - `CLAUDE.md` ve `API_CONTRACT.md` §6 bu kararlarla tutarlı hale getirildi.
- **`cpp-worker` implementasyonu**:
  - `vcpkg.json` (cppzmq + nlohmann-json, pinned `builtin-baseline`).
  - `CMakePresets.json` — generator `Visual Studio 17 2022`/`x64` sabitlendi,
    `VCPKG_ROOT` ortam değişkeninden toolchain dosyası okunuyor (MinGW'e kaçışı
    engellemek için).
  - `CMakeLists.txt` — `find_package(cppzmq)`/`find_package(nlohmann_json)`
    eklendi, `WIN32 AND NOT MSVC` durumunda erken ve açık `FATAL_ERROR`.
  - `src/main.cpp` — tam implementasyon: `Devices::get().setDevChangedCallback`
    ile cihaz keşfi (+ başlangıçta `getDevList()` ile mevcut cihazları da
    yakalama), ZMQ REP soketi (`tcp://*:{CPP_PORT}`, 500ms `rcvtimeo` ile
    `Ctrl+C`'ye duyarlı ana döngü), `zoom`/`gimbal`/`ai_track`/`device_info`/`ping`
    komutlarının `API_CONTRACT.md` §6 ile birebir eşleşen JSON dispatch'i,
    cihaz yokken `{"status":"error","detail":"no_device"}`, `ping` cihazdan
    bağımsız her zaman `ok`. **Henüz gerçek donanımda derlenip test edilmedi**
    (vcpkg bu sandbox'ta kurulu değil) — sıradaki adım budur.
- **`python-core` tarafı**:
  - `app/bridge/zmq_bridge.py` — `ZmqBridge(DeviceBridge)` tam implementasyonu:
    `asyncio.to_thread` ile senkron pyzmq çağrıları thread'e taşınıyor,
    `asyncio.Lock` ile REQ/REP sıralaması korunuyor, timeout/hata sonrası
    soket sıfırlanıyor (bilinen ZMQ REQ kısıtlaması) ve **exponential backoff**
    (`_MAX_RECONNECT_BACKOFF=30s`) ile bir sonraki deneme zamanı gelene kadar
    ağa hiç dokunmadan fail-fast davranıyor. `get_status()` zoom/gimbal/ai_track
    için son set edilen değerleri bellekte tutuyor (ZMQ protokolünde "tüm
    durumu getir" komutu olmadığı için — `MockBridge` ile aynı yaklaşım),
    `connected` her çağrıda gerçek bir `ping` ile doğrulanıyor.
  - `app/main.py` `_build_bridge()`: `BRIDGE_TYPE=zmq` artık `ZmqBridge`'i
    gerçekten kuruyor (önceki `NotImplementedError` kaldırıldı).
  - **Smoke test edildi** (geçici, repoya eklenmedi): (1) cpp-worker hiç
    çalışmıyorken `connect()`/`get_status()` çökmedi, `set_zoom` beklenen
    `BridgeUnavailableError` ile başarısız oldu; (2) sahte bir ZMQ REP sunucusu
    ile `set_zoom`/`set_gimbal`/`set_ai_track` uçtan uca çalıştı ve `get_status()`
    doğru state'i yansıttı; (3) sahte sunucu `no_device` modundayken
    `DeviceNotFoundError` doğru fırlatıldı; (4) tam FastAPI uygulaması
    `BRIDGE_TYPE=zmq` ile `TestClient` üzerinden `/api/health` çağrıldı,
    `cpp_worker_connected: true` doğru döndü.
  - `python-core/.venv` bu oturumda oluşturuldu ve `requirements.txt` kuruldu
    (daha önce hiç yoktu).

## Açık noktalar / bloklayıcılar

1. ~~Cihaz keşif/bağlantı fonksiyonları (`devs.hpp`) henüz görülmedi~~ → **ÇÖZÜLDÜ**.
   `getDevBySn`, `getDevList`, `setDevChangedCallback`, `productType()` hepsi doğrulandı;
   `ObsbotProdTiny3Lite = 19` enum değeri de doğrulandı. Detaylar: `SDK_FUNCTIONS.md`.

2. ~~Gimbal fonksiyonları Tiny 3 Lite'ta destekleniyor mu~~ → **ÇÖZÜLDÜ (önceki sonuç
   düzeltildi)**: `dev.hpp`/`devs.hpp`'nin tamamı satır satır tarandı ve ayrıca gerçek ürün
   özellikleri (üretici kılavuzu + bağımsız incelemeler) kontrol edildi. **Tiny 3 Lite'ta
   fiziksel 2 eksenli gimbal gerçekten var** — önceki oturumun "gimbal yok" sonucu, `@category`
   etiketlerinin bu SDK sürümünde tiny3 için güncellenmemiş olmasından kaynaklanan yanlış bir
   çıkarımdı (aynı eksik etiketleme `cameraSetZoomAbsoluteR` gibi kesin çalıştığı bilinen
   fonksiyonlarda da var). **Madde 4'teki karar artık gereksiz, iptal edildi.** Detaylar:
   `SDK_FUNCTIONS.md` "ÖNEMLİ DÜZELTME".

3. **`ai_track` için fonksiyon — en olası aday belirlendi, donanımda doğrulanacak.**
   `cameraSetAiModeU(AiWorkModeType mode, int32_t sub_mode_or_from = 0)` kullanılacak
   (`AiWorkModeType` enum'ında Tiny3'e özel değerler var: `AiWorkModeSpeech`,
   `AiWorkModePortraitTrack`). Fonksiyonun kendi dokümantasyonu sadece "tiny2" dese de,
   madde 2'deki aynı doküman-gecikmesi nedeniyle bu güvenilir bir ret sebebi değil. Alternatif
   yollar (`PresetsAction` struct'ı, `AiStatus` getter'ı, `auto_frame` alanı) kontrol edildi ve
   hiçbirinin canlı bir "ai-track'i ayarla" fonksiyonu olmadığı görüldü — bu yüzden
   `cameraSetAiModeU` tek makul aday. Kod tarafında bu **best-effort** olarak işaretlenecek:
   SDK çağrısı hata dönerse endpoint `503 AI_TRACK_NOT_SUPPORTED` döner, sistem çökmez. Gerçek
   kamerayla test edilene kadar bu varsayım olarak kalacak. Detaylar: `SDK_FUNCTIONS.md`.

~~4. Gimbal/auto-frame kararı~~ → **İPTAL EDİLDİ** (bkz. madde 2).

## SDK'nin repoda fiziksel yeri — netleşti (ve düzeltildi)

**Düzeltme**: SDK paketinin gerçek klasör haritası paylaşıldı — üst seviye `windows/`,
`linux/`, `macos/` (önceki varsayılan `lib/win64-release/...` yapısı değil). `SDK_SETUP.md`
bu gerçek haritaya göre tamamen yeniden yazıldı; `CMakeLists.txt`'e macOS derleme desteği
(APPLE branch) ve Windows DLL kopyalama adımı (`add_custom_command POST_BUILD`) eklendi —
önceden bu sadece TODO yorumuydu, artık otomatik.

`dev.hpp`/`devs.hpp` zaten `cpp-worker/include/dev/`'e yerleştirildi (kullanıcı paylaştı).
Kalan: `comm.hpp` → `cpp-worker/include/util/`, Windows lib/dll → `cpp-worker/lib/win64-release/`.

**Ayrıca fark edildi ve düzeltildi**: Önceki oturum ".gitignore güncellendi" ve "`.gitkeep`
dosyaları zaten var" diyordu, ama **ikisi de gerçekte iskelette yoktu** — `.gitignore` hiç
oluşturulmamış, `lib/` altındaki klasörler boştu (`.gitkeep` yoktu). İkisi de bu oturumda
gerçekten eklendi; ayrıca `lib/macos-arm64-release/` ve `lib/macos-x86_64-release/` klasörleri
(önceden hiç yoktu, SDK paketinde macOS desteği olduğu ortaya çıkınca eklendi) ve
`lib/win64-debug/` eklendi.

**Açık nokta**: SDK paketinde `OBSBOT_Sample/main.cpp` (676 satır, 21 komutu gerçek cihazda
test eden çalışan bir örnek) var — bu paylaşılırsa `ai_track`/gimbal için "en olası aday"
durumundaki fonksiyonlar kesin doğrulanmış hale gelir. Henüz paylaşılmadı, `SDK_FUNCTIONS.md`
madde 3'teki best-effort yaklaşım bu yüzden hâlâ geçerli.

## Sıradaki adımlar (önerilen sıra)

1. ~~SDK fonksiyon/gimbal belirsizlikleri~~ → **TAMAMLANDI**.
2. ~~Mock-first akışla başla~~ → **TAMAMLANDI**.
3. ~~ZeroMQ haberleşmesi (cpp-worker ↔ python-core)~~ → **KOD TAMAMLANDI, DONANIMDA
   DOĞRULANMADI** (bkz. yukarıdaki "Adım 6"). Python tarafı sahte bir ZMQ sunucusuyla
   uçtan uca test edildi; `cpp-worker` tarafı ise gerçek donanım/vcpkg kurulumu bu
   ortamda mevcut olmadığı için **derlenmedi**. **[SIRADAKİ]** vcpkg kurulup
   (`docs/SDK_SETUP.md` §8) `cmake --preset windows-release` ile derlenmeli, ardından
   gerçek OBSBOT kamerasıyla `zoom`/`gimbal`/`ai_track`/`device_info` komutları
   doğrulanmalı — özellikle `cameraSetAiModeU`'nun Tiny3Lite'ta gerçekten `RM_RET_OK`
   dönüp dönmediği (bkz. madde 3, "Açık noktalar").
4. **Video akışını tamamla**: `app/streaming/mjpeg.py` + `web-panel` içinde
   `VideoFeed.tsx` → laptop kamerasıyla web panelinde görüntü akışını gör.
5. **Kontrol akışını tamamla**: `app/api/routes_camera.py` (artık gerçek `ZmqBridge`'i
   de kullanabilir) + `ControlPanel.tsx` → uçtan uca zoom/gimbal butonlarını test et.
6. **YOLO'yu ekle**: `app/ai/inference_engine.py`, `app/ai/inprocess_yolo.py`,
   `.env`'de `ENABLE_YOLO=true` → tespit kutuları video akışında görünsün.
7. **(Bu fazın dışında, ama hazır olsun)**: ROS2/robot köpek entegrasyonu istenirse
   `Ros2Bridge` eklenir — `api/routes_camera.py` değişmez.

## Yeni AI oturumuna nasıl başlanır

Şu dosyaları paylaş (bu sırayla okunması önerilir):

1. Bu dosya (`PROJECT_STATUS.md`)
2. `CLAUDE.md`
3. `docs/ARCHITECTURE.md`
4. `docs/API_CONTRACT.md`
5. `docs/SDK_FUNCTIONS.md`
6. `.env.example`
7. Repo iskeleti (zip veya doğrudan repo)

Ardından "Sıradaki adımlar" bölümündeki 1. maddeden devam edilir.
