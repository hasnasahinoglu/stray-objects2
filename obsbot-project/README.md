# OBSBOT Tiny 3 Lite — Akıllı Kamera Kontrol Sistemi

OBSBOT Tiny 3 Lite kamerasını web üzerinden izlemek (canlı video + YOLO nesne tespiti) ve
kontrol etmek (zoom, gimbal, AI takip) için geliştirilen, birbirinden izole üç modülden oluşan
bir sistem.

Bu dosya projeyi **sıfırdan kurup çalıştırmak** ve **kaldığımız yerden geliştirmeye devam
etmek** için tek referans noktasıdır. Kod yazmadan önce mutlaka [`CLAUDE.md`](CLAUDE.md)'yi de
okuyun — bu depoda çalışan her AI aracı/geliştirici için bağlayıcı kurallar içerir.

> **Geliştirme fazı**: Tek kamera, auth/login yok. ROS2, robot köpek entegrasyonu, çoklu kamera
> ve Docker bu fazın kapsamı dışında (mimari buna hazır, ama implemente edilmiyor — bkz. §1.4).

---

## İçindekiler

1. [🏗️ Proje Mimarisi ve Teknoloji Seçim Nedenleri](#️-proje-mimarisi-ve-teknoloji-seçim-nedenleri)
2. [🚀 Sıfırdan Kurulum Rehberi (Windows)](#-sıfırdan-kurulum-rehberi-windows)
3. [🛠️ Geliştirmeye Nereden Devam Edilecek?](#️-geliştirmeye-nereden-devam-edilecek-current-status--next-steps)
4. [📁 Proje Yapısı](#-proje-yapısı)
5. [📚 Doküman Haritası](#-doküman-haritası)

---

## 🏗️ Proje Mimarisi ve Teknoloji Seçim Nedenleri

### 1.1 Üç bağımsız modül

Sistem, aralarında **hiçbir kod paylaşımı olmayan**, sadece ağ üzerinden (ZeroMQ/HTTP)
konuşan üç ayrı süreç/uygulamadan oluşur:

| Modül | Dil / Framework | Sorumluluk |
|---|---|---|
| **`cpp-worker`** — Donanım İşçisi | C++17 | OBSBOT libdev SDK'sı üzerinden kamerayı kontrol eder (zoom, gimbal, AI-track). ZeroMQ üzerinden JSON komut dinler. Kendi başına hiçbir karar vermez — "aptal donanım, zeki yazılım" prensibiyle sadece gelen komutu SDK fonksiyonuna yönlendirir. |
| **`python-core`** — Zekâ ve Yayın Köprüsü | Python 3.9+ / FastAPI | Kamera görüntüsünü UVC (`cv2.VideoCapture`) üzerinden okur, YOLO ile işler, MJPEG olarak web paneline yayınlar; web'den gelen kontrol isteklerini ZeroMQ üzerinden `cpp-worker`'a köprüler. |
| **`web-panel`** — Web Paneli | React + Vite (TypeScript) | Kullanıcı arayüzü: canlı video izleme + zoom/gimbal/AI-takip kontrol butonları. |

```mermaid
flowchart LR
    subgraph Tarayıcı
        WP["web-panel<br/>(React + Vite)"]
    end
    subgraph "python-core (FastAPI)"
        API["REST / WS API"]
        CAP["Kamera Capture<br/>(UVC, cv2.VideoCapture)"]
        YOLO["InferenceEngine<br/>(YOLO, opsiyonel)"]
        BRIDGE["DeviceBridge<br/>(ZmqBridge / MockBridge)"]
    end
    subgraph "cpp-worker (C++17)"
        REP["ZeroMQ REP soketi"]
        SDK["OBSBOT libdev SDK"]
    end
    CAM["OBSBOT Tiny 3 Lite<br/>(UVC video + USB kontrol)"]

    WP -- "HTTP REST /api/*" --> API
    WP -- "MJPEG GET /video-feed" --> API
    CAP -- "video kare" --> YOLO --> API
    API -- "zoom/gimbal/ai_track" --> BRIDGE
    BRIDGE -- "ZeroMQ REQ/REP (JSON)" --> REP
    REP --> SDK
    SDK -. "USB kontrol" .-> CAM
    CAP -. "UVC video" .-> CAM
```

**Kritik tasarım kararı — video ve kontrol kanalları tamamen bağımsızdır:** `python-core`
kamerayı işletim sisteminin standart UVC arayüzünden okur, OBSBOT SDK'sını video için hiç
kullanmaz. Zoom/gimbal/AI-takip gibi kontrol komutları ise ayrı bir kanaldan (`ZeroMQ`)
`cpp-worker`'a gider. Sonuç: `cpp-worker` çökerse video akışı **hiç kesilmez**, sadece
kontrol komutları geçici olarak çalışmaz — sistem birkaç saniye içinde kendini toparlar.
Detaylar için bkz. [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) §2.

### 1.2 Neden tek parça (monolit) değil, mikroservis mimarisi?

OBSBOT'un sağladığı `libdev` SDK'sı **kapalı kaynak, C++ ve göreceli olarak olgunlaşmamış**
bir üçüncü parti kütüphane — dokümantasyonu eksik/güncel değil (bkz.
[`docs/SDK_FUNCTIONS.md`](docs/SDK_FUNCTIONS.md)), bazı fonksiyonların davranışı donanımda
doğrulanana kadar kesin değil. Bu SDK'yı doğrudan ana Python/FastAPI sürecine (örn. bir Python
C-extension olarak) gömmek, SDK'da oluşabilecek bir çökme veya kilitlenmenin **tüm sistemi**
(video akışı, YOLO işleme, web paneli) beraberinde götürmesi anlamına gelir.

Bunun yerine `cpp-worker`'ı **ayrı bir işletim sistemi süreci** olarak izole ettik ve
`python-core` ile aralarına ZeroMQ tabanlı bir sınır koyduk:

- `cpp-worker` çökerse/donarsa, `python-core` bunu sadece bir ZMQ timeout'u olarak görür —
  kontrol endpoint'leri `503 BRIDGE_UNAVAILABLE` döner, ama **video akışı ve YOLO kesintisiz
  devam eder**.
- `cpp-worker` yeniden başlatıldığında (veya kamera OBSBOT donanımı takılı değilken/geldiğinde)
  `ZmqBridge` exponential-backoff ile otomatik yeniden bağlanır — hiçbir manuel müdahale
  gerekmez (bkz. [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) §6).
- Bu izolasyon, bileşenlerin **bağımsız olarak** geliştirilmesini, test edilmesini ve
  (ileride) ayrı makinelere/konteynerlere dağıtılmasını da mümkün kılar.

Kısacası: mikroservis ayrımı burada "moda" olduğu için değil, **hata toleransı
(fault-tolerance)** sağlamak için seçildi — en kırılgan bileşen (üçüncü parti donanım SDK'sı)
en izole yerde tutuluyor.

### 1.3 Neden FastAPI, neden ZeroMQ?

| Seçim | Gerekçe |
|---|---|
| **FastAPI** (`python-core`) | MJPEG video akışı ve YOLO çıkarımı gibi I/O-yoğun ve CPU-yoğun işleri aynı anda, event loop'u bloklamadan yürütmek gerekiyor. FastAPI'nin native `async`/`await` desteği + `StreamingResponse` (MJPEG için) + kolayca `ProcessPoolExecutor`/thread'e devredilebilen bloklayan işler (kamera okuma, YOLO) bu senaryoya doğrudan uyuyor. Ayrıca otomatik OpenAPI şeması, web paneli entegrasyonunu hızlandırıyor. |
| **ZeroMQ** (`python-core` ↔ `cpp-worker`) | Ham TCP soket yönetimini (bağlantı kopması, yeniden bağlanma, mesaj sınırlama) elle yazmak yerine, ZeroMQ'nun REQ/REP deseni bunu hazır ve **kanıtlanmış şekilde** sağlıyor: düşük gecikme, dayanıklı (kopma sonrası kendini toparlayan) soket katmanı, basit JSON mesaj çerçeveleme. Ayrıca ZeroMQ'nun pub/sub mesajlaşma felsefesi, ileride ROS2'ye (`rclcpp`/`rclpy` topic'leri) geçişte kavramsal olarak çok yakın bir zemin sağlıyor — geçiş sırasında sadece transport katmanı değişir, iş mantığı aynı kalır (bkz. `ARCHITECTURE.md` §3.2 ve §9). |

### 1.4 Şu an neden Docker yok — ama mimari neden "Docker-Ready"

Geliştirme şu an **Windows'ta, Docker olmadan** yürütülüyor çünkü bu fazın en kritik işi
donanım hata ayıklamasıdır: OBSBOT kamerasının USB/UVC bağlantısını, SDK'nın cihaz keşfini ve
gerçek zamanlı video akışını debug etmek gerekiyor. Docker Desktop'ın Windows'ta USB
aygıtlarını (ve DirectShow/UVC video cihazlarını) konteynere geçirmesi ekstra bir sürtünme
katmanı (WSL2 USB/IP yönlendirmesi, sürücü uyumluluğu vb.) ekliyor — bu da donanım
hatalarıyla altyapı hatalarını birbirine karıştırmayı kolaylaştırıyor. Bu yüzden ilk faz
bilinçli olarak Docker'sız tutuluyor (bkz. [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) §8).

Ancak mimari **baştan platform bağımsız** tasarlandı, kod hiçbir yerde sabit host/port/işletim
sistemi varsayımı içermiyor:

- Tüm ayarlar `.env`'den okunur (`CPP_HOST=127.0.0.1` yerel geliştirmede,
  `CPP_HOST=cpp_worker` ise docker-compose network alias'ı olarak — kod değişmez).
- `cpp-worker/CMakeLists.txt` zaten Linux (x86_64/arm64) ve macOS derlemesini de destekliyor
  (bkz. [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) §7 Platform Matrisi) — Raspberry Pi ve
  Jetson gibi Edge AI/robotik hedefler için sadece doğru SDK binary'sine link edilmesi yeterli.
  `docker-compose.yml` bugün bilinçli olarak boş bir placeholder olarak duruyor; sistem
  Linux/Raspberry Pi/Jetson'a taşınacağı zaman doldurulacak, **iş mantığı kodunda hiçbir
  değişiklik gerekmeyecek**.
- `DeviceBridge`/`InferenceEngine` soyutlama katmanları sayesinde ileride ROS2/robot köpek
  entegrasyonu (`Ros2Bridge`) veya uzak GPU'ya YOLO offload'u (`RemoteYolo`) gibi genişlemeler,
  mevcut kodu bozmadan yeni bir sınıf eklenerek yapılabilir (bkz. `ARCHITECTURE.md` §4, §9).

---

## 🚀 Sıfırdan Kurulum Rehberi (Windows)

### 0) Ön koşullar

| Araç | Neden gerekli |
|---|---|
| [Git](https://git-scm.com/) | Depoyu ve `vcpkg`'yi klonlamak için |
| **Visual Studio 2022** (Community yeterli) veya **Visual Studio Build Tools 2022+**, "Desktop development with C++" iş yükü | `cpp-worker`'ı derlemek için — **sadece MSVC**, MinGW/g++ değil (bkz. §1.1 not, gerekçe: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) §3.4) |
| **CMake ≥ 3.21** | `cpp-worker` build sistemi (Visual Studio kurulumunda genelde birlikte gelir) |
| **Python 3.9+** | `python-core` |
| **Node.js 18+ / npm** | `web-panel` |
| OBSBOT `libdev` SDK paketi | Üçüncü parti/lisanslı, bu depoya dahil değil — ayrıca temin edilip yerleştirilmeli (bkz. [`docs/SDK_SETUP.md`](docs/SDK_SETUP.md)) |

```powershell
git clone <bu-repo-url> obsbot-project
cd obsbot-project
```

### 1) `cpp-worker` — C++ Donanım İşçisi

**a) OBSBOT SDK'sını yerleştirin** (üçüncü parti, repoya dahil değil — indirip elle
kopyalamanız gerekir). Tam adım adım harita için [`docs/SDK_SETUP.md`](docs/SDK_SETUP.md)'ye
bakın; özetle:

```powershell
# SDK paketinden bu depoya kopyalanacaklar:
#   include/dev/dev.hpp, devs.hpp   -> cpp-worker/include/dev/
#   include/util/comm.hpp           -> cpp-worker/include/util/
#   windows/win64-release/*.dll,.lib -> cpp-worker/lib/win64-release/
```

**b) vcpkg'yi kurun** (tek seferlik, makine başına bir kez — bkz.
[`docs/SDK_SETUP.md`](docs/SDK_SETUP.md) §8). ZeroMQ (`cppzmq`) ve JSON (`nlohmann-json`)
bağımlılıkları vcpkg manifest modu ile yönetiliyor, elle indirmenize gerek yok:

```powershell
git clone https://github.com/microsoft/vcpkg C:\dev\vcpkg
C:\dev\vcpkg\bootstrap-vcpkg.bat
setx VCPKG_ROOT C:\dev\vcpkg
# Bu noktadan sonra terminali kapatıp yeniden açın (ortam değişkeninin geçerli olması için)
```

**c) Derleyin** — generator `Visual Studio 17 2022`/`x64` olarak `CMakePresets.json`'da
sabitlenmiş, bu yüzden yanlışlıkla farklı bir toolchain (örn. sistemdeki bir MinGW kurulumu)
seçilme riski yok:

```powershell
cd cpp-worker
cmake --preset windows-release
cmake --build --preset windows-release
```

İlk çalıştırmada vcpkg, `cppzmq`/`nlohmann-json`'ı (ve bağımlılığı `libzmq`'yu) otomatik indirip
derleyeceği için birkaç dakika sürebilir. Derleme çıktısı:
`cpp-worker/build/windows-release/Release/cpp_worker.exe` (gerekli `libdev.dll` ve
`w32-pthreads.dll` build sonrası otomatik olarak aynı klasöre kopyalanır).

**d) Çalıştırın** (opsiyonel — gerçek donanım olmadan da `python-core` mock modda çalışabilir,
bkz. §3):

```powershell
$env:CPP_PORT = "5555"   # python-core/.env'deki CPP_PORT ile aynı olmalı
.\build\windows-release\Release\cpp_worker.exe
```

### 2) `python-core` — FastAPI Zekâ ve Yayın Köprüsü

```powershell
cd python-core

python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt

copy .env.example .env
# .env'i açıp gerekirse düzenleyin (varsayılan: BRIDGE_TYPE=mock, CAMERA_INDEX=0 — bkz. §3)

uvicorn app.main:app --reload
```

Sunucu `http://localhost:8000` üzerinde ayağa kalkar. Doğrulama:

```powershell
curl http://localhost:8000/api/health
# {"status":"ok","camera_connected":true,"cpp_worker_connected":true,"yolo_enabled":false}
```

### 3) `web-panel` — React Web Paneli

Bu klasör henüz scaffold edilmedi (sadece iskelet dosyalar mevcut). İlk kurulumda:

```powershell
cd web-panel
npm create vite@latest . -- --template react-ts
npm install
npm run dev
```

Panel `http://localhost:5173` üzerinde açılır (`python-core/.env.example`'daki
`CORS_ORIGINS` bu portla eşleşecek şekilde ayarlı).

### Hepsini bir arada çalıştırma (mock modda, donanım olmadan)

Gerçek OBSBOT kamerası elinizde olmasa bile `BRIDGE_TYPE=mock` (varsayılan) ile tüm sistemi
(laptop kamerasıyla video + kontrol akışı) uçtan uca test edebilirsiniz — `cpp-worker`'ı hiç
çalıştırmanıza gerek yok:

1. `python-core`: `uvicorn app.main:app --reload`
2. `web-panel`: `npm run dev`
3. Tarayıcıda `http://localhost:5173`'ü açın.

Gerçek kamerayla çalışmak için `python-core/.env`'de `BRIDGE_TYPE=zmq` yapıp `cpp-worker.exe`'yi
de ayrıca başlatmanız gerekir (bkz. §3.2 aşağıda).

---

## 🛠️ Geliştirmeye Nereden Devam Edilecek? (Current Status & Next Steps)

### Şu anki durum

- **Mimari ve API sözleşmesi tamamen netleşti** — [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
  ve [`docs/API_CONTRACT.md`](docs/API_CONTRACT.md) kaynak of truth.
- **Mock-first akış çalışıyor**: `config.py`, `DeviceBridge`/`MockBridge`, `CameraCapture`,
  `/api/health` yazıldı ve doğrulandı.
- **ZeroMQ haberleşmesi (Python tarafı) kodlandı ve smoke-test edildi**: `ZmqBridge`
  implementasyonu — asenkron (`asyncio.to_thread` ile non-blocking), REQ/REP sıralamasını
  koruyan kilit mekanizması ve **exponential-backoff ile otomatik yeniden bağlanma** mantığı —
  sahte (fake) bir ZMQ REP sunucusuna karşı üç senaryoda (bağlantı yok / başarılı komut akışı /
  `no_device` hatası) test edildi ve **kusursuz çalıştı**. Ayrıca tam FastAPI uygulaması
  `BRIDGE_TYPE=zmq` ile uçtan uca doğrulandı (`/api/health` → `cpp_worker_connected: true`).
- **`cpp-worker` (C++) tarafı da kodlandı** (`vcpkg.json`, `CMakePresets.json`,
  `CMakeLists.txt`, `src/main.cpp` — cihaz keşfi + ZMQ REP + `zoom`/`gimbal`/`ai_track`/
  `device_info`/`ping` komut dispatch'i) **ama henüz gerçek donanımda derlenip
  doğrulanmadı** — bu, bilinen tek eksik halka.
- **`web-panel` henüz scaffold edilmedi**, `app/api/routes_camera.py`, `app/streaming/mjpeg.py`
  ve YOLO katmanı (`app/ai/*`) hâlâ placeholder.

Detaylı oturum geçmişi ve kararlar için: [`PROJECT_STATUS.md`](PROJECT_STATUS.md).

### 🥇 İlk adım: `cpp-worker`'ı derleyip gerçek kamerayla doğrulamak

Yeni bir bilgisayarda kurulum bittikten sonra atılacak **ilk adım**, `cpp-worker`'ı yukarıdaki
§2.1'deki gibi derleyip gerçek OBSBOT Tiny 3 Lite kamerasını USB ile bağlayarak donanım API'sini
uçtan uca doğrulamaktır:

1. `cmake --preset windows-release && cmake --build --preset windows-release`
2. Kamerayı USB ile bağlayın, `cpp_worker.exe`'yi çalıştırın — konsolda cihazın bulunduğuna
   dair log görmelisiniz (`[cpp-worker] cihaz bulundu: <SN>`).
3. `python-core/.env`'de `BRIDGE_TYPE=zmq` yapıp `uvicorn`'u başlatın.
4. `POST /api/camera/zoom`, `/api/camera/gimbal` gibi komutları (henüz yazılmadıysa doğrudan
   `zmq`/`curl` ile de test edilebilir) deneyin.
5. **En kritik doğrulama**: `ai_track` komutu (`cameraSetAiModeU`) gerçekten `RM_RET_OK` döndürüyor
   mu? Bu fonksiyon Tiny 3 Lite için SDK dokümantasyonunda resmi olarak doğrulanmamış "en olası
   aday" durumda (bkz. [`docs/SDK_FUNCTIONS.md`](docs/SDK_FUNCTIONS.md) — "ai_track" bölümü) —
   gerçek donanımla ilk elden doğrulama burada yapılmalı.

### 🥈 İkinci adım: YOLO görüntü işleme + Web Paneli entegrasyonu

`cpp-worker` donanımda doğrulandıktan sonra sıradaki öncelik:

1. `app/streaming/mjpeg.py` + `web-panel`'de `VideoFeed.tsx` → canlı video akışını web
   panelinde göster.
2. `app/api/routes_camera.py` + `ControlPanel.tsx` → zoom/gimbal/AI-takip butonlarını uçtan
   uca (gerçek `ZmqBridge` ile) bağla.
3. `app/ai/inference_engine.py` + `app/ai/inprocess_yolo.py` (OpenCV + Ultralytics YOLO) →
   `.env`'de `ENABLE_YOLO=true` yapıldığında video akışında tespit kutularının görünmesini
   sağla.

---

## 📁 Proje Yapısı

```
obsbot-project/
├── cpp-worker/              # C++17 - Donanım İşçisi
│   ├── include/dev/         # OBSBOT SDK header'ları (proprietary, .gitignore'da)
│   ├── lib/win64-release/   # Derlenmiş SDK binary'leri (proprietary, .gitignore'da)
│   ├── src/main.cpp         # ZMQ REP + SDK komut dispatch
│   ├── vcpkg.json           # cppzmq + nlohmann-json bağımlılık manifesti
│   └── CMakePresets.json    # MSVC + vcpkg toolchain sabitlemesi
├── python-core/             # Python 3.9+ / FastAPI - Zekâ ve Yayın Köprüsü
│   ├── app/
│   │   ├── api/             # REST/WS route'ları
│   │   ├── bridge/          # DeviceBridge arayüzü + Mock/Zmq implementasyonları
│   │   ├── camera/          # UVC video capture (SDK'dan bağımsız)
│   │   ├── ai/              # InferenceEngine (YOLO) soyutlaması
│   │   └── streaming/       # MJPEG encoder
│   └── requirements.txt
├── web-panel/                # React + Vite (TypeScript) - Web Paneli
│   └── src/{api,components}/
├── docs/                     # Mimari, API sözleşmesi, SDK dokümanları
├── scripts/                   # Docker'sız geliştirme başlatma scriptleri
├── docker-compose.yml         # Placeholder - bu fazda doldurulmuyor (bkz. §1.4)
├── PROJECT_STATUS.md           # Oturum bazlı ilerleme/karar geçmişi
└── CLAUDE.md                    # AI kod aracı kuralları, kapsam, kod stili
```

---

## 📚 Doküman Haritası

| Doküman | İçerik |
|---|---|
| [`CLAUDE.md`](CLAUDE.md) | Kod yazmadan önce okunması zorunlu kurallar: kapsam sınırları, kırmızı çizgiler, kod stili |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Sistem mimarisi, bileşen sorumlulukları, protokoller, soyutlama katmanları |
| [`docs/API_CONTRACT.md`](docs/API_CONTRACT.md) | Tüm REST/WebSocket/ZeroMQ mesaj şemaları (kaynak of truth) |
| [`docs/SDK_SETUP.md`](docs/SDK_SETUP.md) | OBSBOT libdev SDK'sının repoda nereye yerleştirileceği + vcpkg kurulumu |
| [`docs/SDK_FUNCTIONS.md`](docs/SDK_FUNCTIONS.md) | Kullanılacak SDK fonksiyonlarının doğrulanmış/best-effort imzaları |
| [`python-core/.env.example`](python-core/.env.example) | Tüm config değişkenleri ve anlamları |
| [`PROJECT_STATUS.md`](PROJECT_STATUS.md) | Oturum bazlı ilerleme özeti, alınan kararlar, sıradaki adımlar |

Yeni bir geliştirme oturumuna başlarken bu dosyaları yukarıdaki sırayla okumanız önerilir.
