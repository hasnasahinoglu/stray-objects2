# CLAUDE.md

Bu dosya, bu repoda kod yazan her AI aracı (Claude Code, vb.) tarafından otomatik okunur. Kod yazmadan önce burada listelenen dokümanları ve kuralları dikkate al.

## Önce oku

1. `docs/ARCHITECTURE.md` — sistemin genel tasarımı, bileşen sorumlulukları, protokoller
2. `docs/API_CONTRACT.md` — tüm endpoint/mesaj şemaları (kaynak of truth)
3. `.env.example` — tüm config değişkenleri ve anlamları

Bu dosyalarla çelişen hiçbir varsayımda bulunma. Belirsizlik varsa kod yazmadan önce sor; tahmin ederek ilerleme.

## Kapsam (şu faz)

Şu an **sadece** şunlar üzerinde çalışılıyor: OBSBOT Tiny 3 Lite kamera kontrolü, YOLO görüntü işleme, FastAPI backend, React web paneli. Tek kamera, auth/login yok.

**Kapsam dışı (bu fazda kod yazma, sadece hazır bırak):** ROS2 entegrasyonu, robot köpek/gövde kontrolü, çoklu kamera, kullanıcı girişi, Docker (geliştirme şu an Windows'ta Docker'sız yürütülüyor — `docker-compose.yml` placeholder olarak duruyor, doldurulmayacak).

Kapsam dışı bir özellik "ileride kolay eklenebilsin" diye soyutlama katmanı (§ Kırmızı çizgiler) her zaman düşünülür, ama o özelliğin kendisi implemente edilmez.

## Kırmızı çizgiler — bunlara asla dokunma

- **`DeviceBridge` arayüzü** (`app/bridge/device_bridge.py`): `api/routes_camera.py` her zaman bu arayüzle konuşur, asla `ZmqBridge`/`MockBridge` gibi somut sınıflarla değil. Yeni bir bridge eklerken arayüzü değiştirme, yeni sınıf ekle.
- **`InferenceEngine` arayüzü** (`app/ai/inference_engine.py`): aynı kural — çağıran kod her zaman arayüzle konuşur.
- **Video ve kontrol kanalları birbirinden bağımsızdır** (bkz. `ARCHITECTURE.md` §2). `cpp-worker`/SDK ile ilgili hiçbir kod, `camera/capture.py` veya `streaming/mjpeg.py` içine sızmamalı.
- **`API_CONTRACT.md`'de tanımlanmayan bir endpoint/komut ekleme.** Önce dokümanı güncelle (veya güncellenmesini iste), sonra kodla.

## Geliştirme akışı (mock-first)

Gerçek OBSBOT kamerası olmadan geliştiriliyor. Varsayılan `.env`: `BRIDGE_TYPE=mock`, `CAMERA_INDEX=0` (laptop kamerası). Kod yazarken şunu varsay: kontrol komutları çoğu zaman `MockBridge` üzerinden sahte cevap dönüyor olacak — bu normaldir, hata değildir. `cpp-worker`/gerçek SDK kodunu yazarken bile, `MockBridge` akışını bozmayacak şekilde yaz.

## Kod stili

**Python (`python-core`)**
- Python 3.9+ (hedef sürüm; alt sınır 3.9, üst sınır proje kapsamı boyunca sabit tutulur).
- Her dosyanın en üstünde `from __future__ import annotations` bulunur — bu sayede
  `X | None`, `list[str]` gibi modern tip belirteci yazımı 3.9'da da (annotation'lar lazy/string
  olarak değerlendirildiği için) hatasız çalışır. Yeni bir dosya eklenirken bu satır atlanmamalı.
- Tip belirteçleri (type hints) zorunlu.
- Async/await tercih edilir; bloklayan I/O (kamera okuma, YOLO inference) her zaman thread/process havuzunda çalıştırılır, event loop'u bloklamaz.
- Config sadece `app/config.py` üzerinden okunur; `os.environ` doğrudan başka hiçbir dosyada kullanılmaz.
- Her modülün başında (mevcut iskelet dosyalarında olduğu gibi) kısa bir sorumluluk yorumu bulunur.

**C++ (`cpp-worker`)**
- C++17, CMake ≥ 3.16.
- `cpp-worker` iş mantığı içermez — sadece gelen komutu SDK fonksiyonuna yönlendirir (bkz. "aptal donanım, zeki yazılım" prensibi, `ARCHITECTURE.md` §4).
- Cihaz bulunamazsa asla çökme; her komuta `{"status":"error","detail":"no_device"}` dön (bkz. `ARCHITECTURE.md` §4.1.1).
- **Windows'ta derleme HER ZAMAN MSVC (Visual Studio) ile yapılır, MinGW/g++ ile asla değil** — `libdev.dll`'in DLL sınırından geçirdiği STL tipleri (`std::string`, `std::shared_ptr`, `std::list`) derleyiciler arası ABI uyumsuzluğuna çok duyarlı (bkz. `ARCHITECTURE.md` §3.4). Her zaman `cmake --preset windows-release` kullan, elle `cmake -G "MinGW Makefiles"` gibi komutlar çalıştırma.
- Açık kaynak C++ bağımlılıkları (ZeroMQ/`cppzmq`, `nlohmann-json`) **vcpkg manifest modu** ile yönetilir (`cpp-worker/vcpkg.json` + `CMakePresets.json`) — proprietary SDK gibi elle repoya kopyalanmaz (bkz. `docs/SDK_SETUP.md` §8).
- `cpp-worker`, kendi dinleme portunu `.env` değil işletim sistemi ortam değişkeni `CPP_PORT`'tan okur (`std::getenv`, varsayılan `5555` — bkz. `ARCHITECTURE.md` §3.3). `os.environ`/`.env` kuralı sadece Python tarafı içindir.

**React (`web-panel`)**
- TypeScript, fonksiyonel bileşenler.
- FastAPI ile tüm iletişim `src/api/client.ts` üzerinden geçer — bileşenler doğrudan `fetch`/`axios` çağırmaz.

## Build / çalıştırma komutları

> Not: Proje henüz iskelet aşamasında; aşağıdaki komutlar hedef akıştır, ilgili dosyalar dolduruldukça geçerli olur.

```bash
# python-core
cd python-core
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload

# web-panel
cd web-panel
npm install
npm run dev

# cpp-worker (Windows, CMake + vcpkg, bkz. docs/SDK_SETUP.md #8)
cd cpp-worker
cmake --preset windows-release
cmake --build --preset windows-release
```

## Değişiklik disiplini

- Yeni bir endpoint/komut → önce `API_CONTRACT.md`, sonra kod.
- Yeni bir mimari karar (örn. yeni bir bridge türü, yeni bir servis) → önce `ARCHITECTURE.md`, sonra kod.
- Bu dosyaların güncel tutulması, kodun kendisi kadar önemlidir.
