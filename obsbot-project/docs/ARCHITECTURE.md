# Mimari Dokümanı

Bu doküman, projenin tüm bileşenlerinin sorumluluklarını, aralarındaki iletişim protokollerini ve tasarım prensiplerini tanımlar. Kod yazan herkes (insan veya AI aracı) önce bu dosyayı okumalıdır.

## 1. Bileşenler ve Sorumluluklar

| Bileşen | Dil | Sorumluluk |
|---|---|---|
| `cpp-worker` | C++11+ | OBSBOT SDK üzerinden kamerayı kontrol eder (zoom, gimbal, AI-track). ZeroMQ üzerinden komut dinler. |
| `python-core` | Python (FastAPI) | Kamera görüntüsünü UVC üzerinden okur, web paneline yayınlar, kontrol komutlarını `cpp-worker`'a iletir, YOLO çıkarımını (varsa) tetikler. |
| `web-panel` | React | Kullanıcı arayüzü: video izleme + kontrol butonları. |

## 2. Temel Tasarım Prensibi: İki Bağımsız Kanal

Sistem **Video Akışı** ve **Kamera Kontrolü** olmak üzere birbirinden tamamen bağımsız iki kanaldan oluşur.

- **Video Akışı**: `python-core`, kamerayı işletim sisteminin standart UVC arayüzünden okur (`cv2.VideoCapture` — Windows'ta DirectShow, Linux'ta V4L2). **OBSBOT SDK'sını hiç kullanmaz.**
- **Kamera Kontrolü**: Zoom, gimbal, AI-track gibi komutlar `cpp-worker` üzerinden SDK'ya gider.

**Sonuç**: `cpp-worker` (ve içindeki Beta SDK) çökerse, video akışı kesilmez — sadece kontrol komutları geçici olarak çalışmaz. `cpp-worker` otomatik yeniden başlar (bkz. §6), sistem birkaç saniye içinde toparlanır.

## 3. İletişim Protokolleri

### 3.1 Web paneli ↔ python-core

| Amaç | Protokol | Endpoint |
|---|---|---|
| Video izleme | HTTP (MJPEG stream) | `GET /video-feed` |
| Kontrol komutları | REST | `POST /api/camera/{zoom,gimbal,ai-track}` |
| Gerçek zamanlı kontrol (opsiyonel, ileride) | WebSocket | `WS /ws/control` |
| Sistem durumu | REST | `GET /api/health` |

Detaylı şema için bkz. `API_CONTRACT.md`.

### 3.2 python-core ↔ cpp-worker

**Protokol: ZeroMQ (REQ/REP)**, JSON mesaj formatı.

ZeroMQ seçildi çünkü: (a) düşük gecikmeli, hafif; (b) ileride ROS2'ye geçişte pub/sub mesajlaşma mantığına (`rclcpp`/`rclpy` topic'leri) kavramsal olarak çok yakın — geçiş sırasında iş mantığı değişmeden sadece transport katmanı değişir.

```json
// python-core → cpp-worker
{"cmd": "zoom", "value": 2.0}
{"cmd": "gimbal", "yaw": 0, "pitch": -20, "roll": 0}
{"cmd": "ai_track", "mode": "human", "enabled": true}

// cpp-worker → python-core
{"status": "ok"}
{"status": "error", "detail": "..."}
```

Bağımlılık yönetimi: `python-core` tarafında `pyzmq` (bkz. `requirements.txt`), `cpp-worker`
tarafında `libzmq`/`cppzmq` **vcpkg manifest modu** ile yönetilir (`cpp-worker/vcpkg.json`) —
elle indirilmiş binary yok, `cmake --preset` çalıştırıldığında vcpkg otomatik indirip
derler. JSON ayrıştırma için `cpp-worker` tarafında `nlohmann-json` (header-only, vcpkg ile)
kullanılır. Detaylar: `docs/SDK_SETUP.md` §8.

### 3.3 `cpp-worker` — dinleme adresi/portu nereden okur

`python-core` tarafı `CPP_HOST`/`CPP_PORT`'u `.env` üzerinden `config.py` ile okur (bkz. §8).
`cpp-worker` bir Python süreci değil, `.env` dosyasını ayrıştırmaz — bunun yerine **aynı isimli
işletim sistemi ortam değişkeni** `CPP_PORT`'u `std::getenv("CPP_PORT")` ile okur:

- `CPP_PORT` ortam değişkeni tanımlıysa ve geçerli bir sayıysa: REP soketi
  `tcp://*:{CPP_PORT}` adresine bağlanır.
- Tanımlı değilse veya geçersizse: varsayılan `5555` kullanılır (bkz. `API_CONTRACT.md` §6).

Bu, "aptal donanım" prensibiyle tutarlıdır: `cpp-worker` bir config dosyası ayrıştırma
mantığına ihtiyaç duymaz, tek bir ortam değişkenini okur. Docker'sız yerel geliştirmede
`cpp_worker.exe`'yi başlatmadan önce (örn. `scripts/start_dev.ps1` içinde) `CPP_PORT` ortam
değişkeni `python-core/.env`'deki `CPP_PORT` değeriyle aynı olacak şekilde set edilmelidir;
aksi halde iki taraf farklı portlarda dinleyip/bağlanmaya çalışır ve `BRIDGE_UNAVAILABLE`
hatası alınır. `CPP_HOST`, `cpp-worker` için anlamsızdır (REP soketi her zaman `*` üzerinde,
yani tüm arayüzlerde dinler) — sadece `python-core` tarafının hangi adrese bağlanacağını
belirler.

### 3.4 `cpp-worker` derleme araç zinciri (Windows)

**Kural: `cpp-worker` Windows'ta HER ZAMAN MSVC (Visual Studio) ile derlenir, MinGW/g++ ile
asla derlenmez.** Gerekçe: `dev.hpp`/`devs.hpp`, `DEV_EXPORT` (`__declspec(dllexport)`) ile
işaretli `Device`/`Devices` sınıflarında `std::string`, `std::shared_ptr<Device>`,
`std::list<...>` gibi STL tiplerini doğrudan DLL sınırından geçiriyor. `libdev.dll`/`.lib`
MSVC ile derlenmiş (yanındaki `.pdb` bunu doğruluyor); bu STL tipleri MSVC STL ile
libstdc++ (MinGW) arasında ikili düzeyde (ABI) uyumsuz. `cpp-worker`'ı MinGW ile derlemek
link hatalarına veya (daha kötüsü) sessiz bellek bozulmasına/çökmeye yol açar.

Geliştirme makinesinde birden fazla toolchain bulunabilir (örn. Strawberry Perl'in getirdiği
MinGW `g++`) — bu yüzden `cpp-worker/CMakePresets.json` generator'ı açıkça
`Visual Studio 17 2022` / `x64` olarak sabitler, varsayılan/otomatik seçime bırakmaz. Bkz.
`docs/SDK_SETUP.md` §8 (vcpkg + build talimatları).

## 4. Soyutlama Katmanları ("Aptal donanım, zeki yazılım")

`cpp-worker` kendi kendine karar vermez; sadece `python-core`'dan gelen komutları uygulayan bir "postacı"dır. Bu prensip iki soyutlama ile kod tarafında da uygulanır:

### 4.1 DeviceBridge

```python
class DeviceBridge(ABC):
    async def set_zoom(self, value: float): ...
    async def set_gimbal(self, yaw, pitch, roll): ...
    async def set_ai_track(self, mode: str, enabled: bool): ...

class ZmqBridge(DeviceBridge):   # şimdiki implementasyon
    ...

class MockBridge(DeviceBridge):  # donanımsız geliştirme (bkz. §4.1.1)
    ...

class Ros2Bridge(DeviceBridge):  # ileride — ROS2/robot köpek entegrasyonu
    ...
```

### 4.1.1 Donanımsız Geliştirme (Mock Mode)

Gerçek OBSBOT kamerası elinde olmadan (örn. laptop kamerasıyla) geliştirmeye başlayabilmek için `MockBridge` kullanılır: `BRIDGE_TYPE=mock` iken `python-core`, `cpp-worker`'a hiç bağlanmaz; kontrol komutlarına sahte ama tutarlı cevaplar döner (`{"status":"ok"}`). Video pipeline zaten SDK'dan bağımsız olduğu için (§2), bu mod ile **tüm sistem** (video + YOLO + web paneli kontrol akışı) laptop/herhangi bir UVC kamerayla uçtan uca test edilebilir. Gerçek kamera geldiğinde tek değişen `.env`'deki `BRIDGE_TYPE=zmq` değeridir.

**cpp-worker cihaz bulamazsa** (gerçek SDK çalışıyor ama OBSBOT kamerası takılı değil): çökmemeli, her komuta `{"status":"error","detail":"no_device"}` döner. `python-core` bunu `503 DEVICE_NOT_FOUND` olarak API'ye yansıtır (bkz. `API_CONTRACT.md` §0). Video akışı bundan etkilenmez.

API route'ları her zaman `DeviceBridge` arayüzüyle konuşur. Hangi implementasyonun aktif olduğu `.env`'den okunur (`BRIDGE_TYPE=zmq`). ROS2'ye geçişte sadece yeni bir implementasyon yazılır, `api/routes.py` değişmez.

### 4.2 InferenceEngine (YOLO)

```python
class InferenceEngine(ABC):
    def detect(self, frame) -> list[Detection]: ...

class InProcessYolo(InferenceEngine):   # varsayılan — aynı Python sürecinde
    ...
class SubprocessYolo(InferenceEngine):  # opsiyonel — çökme izolasyonu, aynı makine
    ...
class RemoteYolo(InferenceEngine):      # ileride — başka bir makineye/GPU'ya offload
    ...
```

`ENABLE_YOLO=false` iken bu katman hiç çağrılmaz, video ham geçer. Model dosyası (`YOLO_MODEL_PATH`) ve çalışma modu (`YOLO_BACKEND`) `.env`'den okunur. Şu an standart COCO modelleri (`yolov8n.pt`) kullanılacak; ileride fine-tune edilmiş modele geçiş sadece bu değişkeni değiştirmekle olur.

## 5. Video + YOLO Pipeline

```
Kamera (UVC) → capture thread (her zaman son kareyi tutar, kuyruk değil)
             → [ENABLE_YOLO=true ise] InferenceEngine.detect() → kutulu kare
             → MJPEG encoder → /video-feed
```

- Capture kendi thread'inde çalışır; event loop'u bloklamaz.
- YOLO çıkarımı CPU-yoğun bir iştir; `InProcessYolo` implementasyonu bunu bir `ProcessPoolExecutor` üzerinden çalıştırır ki FastAPI'nin async event loop'u kilitlenmesin.
- Düşük güçlü cihazlarda (Raspberry Pi) `ENABLE_YOLO=false` yapılıp sadece video+kontrol ile çalışılabilir.

## 6. Hata Toleransı

- `cpp-worker` bağlantısı koparsa, `ZmqBridge` exponential-backoff ile yeniden bağlanmayı dener.
- Docker ortamında: `restart: always`.
- Docker'sız ortamda: basit bir izleme scripti veya (Linux'ta) systemd servis tanımı.
- YOLO çökerse (`SubprocessYolo` kullanılıyorsa) sadece ilgili process yeniden başlar, video/kontrol etkilenmez.

## 7. Platform Matrisi

| Bileşen | Windows | Linux x86 | Raspberry Pi | Jetson |
|---|---|---|---|---|
| `python-core` kaynak kodu | aynı | aynı | aynı | aynı |
| OpenCV backend | DirectShow | V4L2 | V4L2 | V4L2 |
| SDK binary | `win64-release` | `linux-x86_64-release` | `linux-arm64-release` | `linux-arm64-release` |
| YOLO çalışma şekli | CPU/CUDA | CPU/CUDA | CPU, küçük model (nano) | GPU, TensorRT önerilir |

Kod tabanı platformlar arasında değişmez; değişen yalnızca hangi binary'ye link edildiği ve hangi runtime/model boyutunun seçildiğidir (`.env` ve derleme konfigürasyonu üzerinden).

## 8. Docker'lı / Docker'sız Çalışma

Kod içinde hiçbir sabit host/port yoktur; her şey `.env`'den okunur:

```
CPP_HOST=127.0.0.1      # lokal geliştirme
CPP_HOST=cpp_worker     # docker-compose network alias
```

İlk geliştirme aşaması (şu an: Windows) Docker'sız yürütülür. Sistem olgunlaşıp Linux/Raspberry Pi/Jetson'a taşınacağı zaman `docker-compose.yml` (ve platforma özel override dosyaları) eklenir; iş mantığı kodunda değişiklik gerekmez.

## 9. Gelecek Genişlemeler (şu an kapsam dışı, ama mimari buna hazır)

- **ROS2 / robot köpek entegrasyonu**: `Ros2Bridge` implementasyonu eklenir, `DeviceBridge` arayüzü sayesinde `api/routes.py` değişmez.
- **Uzak/güçlü makineye YOLO offload**: `RemoteYolo` implementasyonu eklenir.
- **Çoklu kamera desteği**: şu an kapsam dışı; ileride ihtiyaç olursa ayrı bir tasarım kararı olarak ele alınmalı.
