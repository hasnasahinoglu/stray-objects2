# API Sözleşmesi

Bu doküman `web-panel`, `python-core` ve `cpp-worker` arasındaki tüm arayüzleri tanımlar. Kapsam: **tek kamera, auth/login yok**. Herhangi bir endpoint/mesaj eklenecekse önce bu dosya güncellenir.

## 0. Ortak Kurallar

- Tüm REST istek/cevap gövdeleri JSON.
- Başarılı cevaplar: `{"status": "ok", ...}`
- Hatalı cevaplar (4xx/5xx): `{"status": "error", "error": {"code": "...", "message": "..."}}`
- `cpp-worker` bağlantısı yoksa (koptu/çöktü), kontrol endpoint'leri `503` döner: `{"status":"error","error":{"code":"BRIDGE_UNAVAILABLE","message":"cpp-worker bağlantısı yok"}}`. Video akışı bundan etkilenmez (§1'e bakınız — video ve kontrol bağımsız kanallardır).
- `cpp-worker` çalışıyor ama OBSBOT kamerası fiziksel olarak takılı değilse, kontrol endpoint'leri `503` döner: `{"status":"error","error":{"code":"DEVICE_NOT_FOUND","message":"OBSBOT kamerası bulunamadı"}}`. Bu durumda da video akışı etkilenmez (laptop/başka bir UVC kamera ile devam edebilir).
- Donanımsız geliştirme için `BRIDGE_TYPE=mock` kullanılabilir — bu modda kontrol endpoint'leri gerçek donanım olmadan `{"status":"ok"}` döner (bkz. `ARCHITECTURE.md` §4.1.1).

## 1. Video Akışı

### `GET /video-feed`
- **Cevap**: `multipart/x-mixed-replace; boundary=frame` (MJPEG stream)
- `ENABLE_YOLO=true` ise kareler tespit kutularıyla, `false` ise ham gelir. Ayrı bir "ham video" endpoint'i yok — tek akış, sunucu tarafında flag'e göre karar verilir.
- Kamera bağlı değilse: `503`, `{"error":{"code":"CAMERA_NOT_FOUND"}}`

## 2. Kamera Kontrolü (`cpp-worker` üzerinden)

### `POST /api/camera/zoom`
```json
// İstek
{"value": 2.0}          // 1.0 - 4.0 arası (modele göre değişebilir)
// Cevap
{"status": "ok", "current_zoom": 2.0}
```

### `POST /api/camera/gimbal`
```json
// İstek
{"yaw": 0.0, "pitch": -20.0, "roll": 0.0}
// Cevap
{"status": "ok"}
```

### `POST /api/camera/ai-track`
```json
// İstek
{"mode": "human", "enabled": true}   // mode: "human" | "none" — ileride genişler
// Cevap
{"status": "ok"}
```
> Not: Bu, OBSBOT SDK'sının **kendi** AI takip özelliğidir (YOLO'dan bağımsız). Şu fazda kullanılmayacak ama endpoint hazır dursun.

### `GET /api/camera/status`
```json
{
  "status": "ok",
  "connected": true,
  "zoom": 2.0,
  "gimbal": {"yaw": 0.0, "pitch": -20.0, "roll": 0.0},
  "ai_track": {"mode": "none", "enabled": false}
}
```

## 3. YOLO Kontrolü

### `GET /api/yolo/config`
```json
{
  "status": "ok",
  "enabled": false,
  "backend": "inprocess",       // inprocess | subprocess | remote
  "model": "yolov8n.pt",
  "device": "cpu"                // cpu | cuda | tensorrt
}
```

### `POST /api/yolo/toggle`
```json
// İstek
{"enabled": true}
// Cevap
{"status": "ok", "enabled": true}
```

### `POST /api/yolo/model` *(iskelet — şu fazda UI'dan çağrılmayabilir ama arayüz hazır)*
```json
// İstek
{"model_path": "models/yolov8n.pt"}
// Cevap
{"status": "ok", "model": "models/yolov8n.pt"}
```
- Geçersiz dosya yolu → `400`, `{"error":{"code":"MODEL_NOT_FOUND"}}`

## 4. Sistem Durumu

### `GET /api/health`
```json
{
  "status": "ok",
  "camera_connected": true,
  "cpp_worker_connected": true,
  "yolo_enabled": false
}
```
Web paneli bu endpoint'i periyodik (örn. 5 sn) polling ile çağırıp durum göstergesi (bağlı/bağlı değil) gösterir.

## 5. WebSocket — Gerçek Zamanlı Kontrol *(ileri faz, iskelet olarak tanımlı)*

### `WS /ws/control`

Client → Server:
```json
{"type": "command", "cmd": "zoom", "value": 2.0}
{"type": "command", "cmd": "gimbal", "yaw": 0, "pitch": -20, "roll": 0}
```

Server → Client:
```json
{"type": "ack", "cmd": "zoom", "status": "ok"}
{"type": "status", "connected": true, "zoom": 2.0}
```

`cmd` değerleri REST'teki komutlarla birebir aynı isimlendirmeyi kullanır — iki arayüz arasında tutarlılık için.

## 6. python-core ↔ cpp-worker (ZeroMQ REQ/REP)

Soket: `tcp://{CPP_HOST}:{CPP_PORT}` (varsayılan port: `5555`). `python-core` bu değerleri
`.env`'den (`config.py`), `cpp-worker` ise aynı `CPP_PORT` değerini işletim sistemi ortam
değişkeninden okuyup `tcp://*:{CPP_PORT}` üzerinde dinler — iki tarafın aynı port değerini
kullandığından emin olun (bkz. `ARCHITECTURE.md` §3.3).

| Komut | İstek | Cevap (başarılı) | Cevap (hata) |
|---|---|---|---|
| Zoom ayarla | `{"cmd":"zoom","value":2.0}` | `{"status":"ok"}` | `{"status":"error","detail":"..."}` |
| Gimbal açısı | `{"cmd":"gimbal","yaw":0,"pitch":-20,"roll":0}` | `{"status":"ok"}` | aynı |
| AI takip aç/kapa | `{"cmd":"ai_track","mode":"human","enabled":true}` | `{"status":"ok"}` | aynı |
| Cihaz bilgisi | `{"cmd":"device_info"}` | `{"status":"ok","model":"Tiny 3 Lite","fw":"..."}` | aynı |
| Sağlık kontrolü | `{"cmd":"ping"}` | `{"status":"ok"}` | — (timeout = worker down) |

- Her istek-cevap çifti senkron (REQ/REP) — `python-core` bir sonraki komutu, öncekinin cevabı gelmeden göndermez.
- Timeout: 2 saniye. Timeout olursa `ZmqBridge` bağlantıyı `disconnected` işaretler ve exponential-backoff ile yeniden bağlanmayı dener (bkz. `ARCHITECTURE.md` §6).

## 7. Dahili Veri Yapıları (API dışına sızmaz, ama tutarlılık için tanımlı)

```python
# YOLO tespiti
class Detection:
    label: str        # örn. "person"
    confidence: float # 0-1
    bbox: tuple[int, int, int, int]  # x1, y1, x2, y2
```

## 8. Değişiklik Kuralı

Yeni bir endpoint/komut eklenecekse: önce bu dosyaya eklenir → sonra ilgili katmanda (route, bridge, cpp-worker handler) implemente edilir. Tersi sırayla ilerlemek (önce kod, sonra doküman) AI araçlarının farklı oturumlarda tutarsız arayüzler üretmesine yol açar.
