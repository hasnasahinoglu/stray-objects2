# SDK Kurulumu — OBSBOT libdev SDK'yi Repoya Yerleştirme

Bu doküman, OBSBOT'tan indirilen **libdev SDK**'nın (C++ header + derlenmiş kütüphane) bu
repoda tam olarak nereye kopyalanacağını tanımlar. SDK'nın kendisi bu repoya **dahil
değildir** (üçüncü taraf/lisanslı SDK) — sen ayrıca indirip aşağıdaki gibi yerleştirmelisin.

> **Düzeltme notu**: Bu dosyanın önceki sürümü SDK paketinin klasör yapısını varsaymıştı
> (`lib/win64-release/...`). Gerçek paket (`libdev_v2.1.0_8`) farklı — üst seviyede
> `windows/`, `linux/`, `macos/` klasörleri var, `lib/` değil. Aşağıdaki tablo gerçek yapıya
> göre güncellendi.

## 1. SDK paketinin gerçek yapısı (`libdev_v2.1.0_8`)

```
libdev_v2.1.0_8/
├── include/
│   ├── dev/
│   │   ├── dev.hpp         ← ana API, tüm fonksiyonlar
│   │   └── devs.hpp        ← Devices sınıfı (cihaz yöneticisi)
│   └── util/
│       └── comm.hpp        ← log sistemi ve yardımcı tanımlar
├── OBSBOT_Sample/           ← ÖNEMLİ: çalışan örnek proje, 21 komutu test ediyor
│   ├── main.cpp             (676 satır)
│   └── CMakeLists.txt
├── windows/
│   ├── win64-release/
│   │   ├── OBSBOT_Sample.exe
│   │   ├── libdev.dll
│   │   ├── libdev.lib
│   │   ├── libdev.pdb
│   │   └── w32-pthreads.dll
│   └── win64-debug/
├── linux/
│   ├── arm64-release/
│   └── x86_64-release/
└── macos/
    ├── arm64-release/
    └── x86_64-release/
```

Sürüm numarası (`v2.1.0_8`) senin indirdiğin pakete göre değişebilir; klasör adları farklıysa
adımları kendi adlarına göre uyarla.

## 2. Bu repoda nereye kopyalanacak

Repo, SDK'nın kendi klasör isimlerini birebir kopyalamıyor — platforma göre kendi `lib/`
alt klasörlerimiz var. Kaynak (sol) → hedef (sağ):

| Kaynak (SDK paketinden)                  | Hedef (bu repoda)                                                                       |
| ---------------------------------------- | --------------------------------------------------------------------------------------- |
| `include/dev/dev.hpp`                    | `cpp-worker/include/dev/dev.hpp`                                                        |
| `include/dev/devs.hpp`                   | `cpp-worker/include/dev/devs.hpp`                                                       |
| `include/util/comm.hpp`                  | `cpp-worker/include/util/comm.hpp`                                                      |
| `windows/win64-release/libdev.dll`       | `cpp-worker/lib/win64-release/libdev.dll`                                               |
| `windows/win64-release/libdev.lib`       | `cpp-worker/lib/win64-release/libdev.lib`                                               |
| `windows/win64-release/libdev.pdb`       | `cpp-worker/lib/win64-release/libdev.pdb` _(opsiyonel, debug sembolleri)_               |
| `windows/win64-release/w32-pthreads.dll` | `cpp-worker/lib/win64-release/w32-pthreads.dll`                                         |
| `windows/win64-debug/*`                  | `cpp-worker/lib/win64-debug/` _(şimdilik boş kalabilir — sadece debug build gerekirse)_ |
| `linux/x86_64-release/*`                 | `cpp-worker/lib/linux-x86_64-release/` _(ileride Linux masaüstü)_                       |
| `linux/arm64-release/*`                  | `cpp-worker/lib/linux-arm64-release/` _(ileride Raspberry Pi/Jetson)_                   |
| `macos/arm64-release/*`                  | `cpp-worker/lib/macos-arm64-release/` _(ileride M1/M2/M3 Mac)_                          |
| `macos/x86_64-release/*`                 | `cpp-worker/lib/macos-x86_64-release/` _(ileride Intel Mac)_                            |

**Not**: `dev.hpp`/`devs.hpp` zaten `cpp-worker/include/dev/` içine kopyalanmış durumda
— sadece **`comm.hpp`**'yi ve Windows lib/dll dosyalarını
eklemen kaldı.

Şu an (Windows geliştirme fazı) **sadece `win64-release` klasörünü doldurmak yeterli** —
diğerleri (`win64-debug`, `linux-*`, `macos-*`) ileride doldurulacak, boş kalabilir
(içlerindeki `.gitkeep` bu yüzden duruyor — bu artık gerçekten repoda mevcut).

## 3. `OBSBOT_Sample/` — bu klasörü de kullan, ama farklı amaçla

SDK paketindeki `OBSBOT_Sample/main.cpp`, 21 komutu gerçek cihazda interaktif olarak test
eden **çalışan bir referans**. Bunu `cpp-worker/`'ın içine, kendi `main.cpp`'mizin yerine
**koyma** — CMake hedefiyle çakışır. Bunun yerine:

- Referans olarak repo dışında bir yerde tut (örn. `libdev_v2.1.0_8/OBSBOT_Sample/` olduğu
  gibi kalsın), veya istersen `docs/reference/OBSBOT_Sample/` altına salt-okunur kopyala.
- **Önerilir**: `main.cpp`'yi bana da paylaş — içinde gimbal ve AI-track için gerçekte hangi
  fonksiyonların çağrıldığı görülüyorsa, `SDK_FUNCTIONS.md`'deki "en olası aday, doğrulanacak"
  notlarını kesin doğrulanmış hale getirebiliriz (özellikle `cameraSetAiModeU` çağrısı gerçekten
  var mı, hangi parametrelerle — bunu görmek `ai_track` belirsizliğini tamamen kapatır).
- `OBSBOT_Sample.exe`'yi (paketle hazır gelen) cihazı elde ettiğinde SDK'nın doğru kurulduğunu
  hızlıca doğrulamak için çalıştırabilirsin — `cpp-worker` kodun bozuksa bile bu referans exe
  cihazla konuşabiliyorsa sorunun kendi kodunda olduğunu anlarsın.

## 4. `target_link_libraries` uyumu — dosya adına dikkat

`cpp-worker/CMakeLists.txt` şunu yapıyor:

```cmake
target_link_libraries(cpp_worker PRIVATE dev)
```

Bu, derleyiciye **`dev.lib`** (Windows) / **`libdev.so`** (Linux) adında bir dosya arattırır.
Paylaştığın haritada dosya adı **`libdev.lib`** olarak geçiyor (`dev.lib` değil) — bu durumda
iki seçenekten biri gerekiyor:

- `libdev.lib`'i `dev.lib` olacak şekilde yeniden adlandır, **veya**
- `CMakeLists.txt`'deki `target_link_libraries(cpp_worker PRIVATE dev)` satırını
  `target_link_libraries(cpp_worker PRIVATE libdev)` yap.

Hangisini seçtiğini `PROJECT_STATUS.md`'ye not düş ki sonraki AI oturumu şaşırmasın.

## 5. Windows'a özel: DLL'i exe'nin yanına kopyalama

`.lib` dosyası sadece **derleme** (link) zamanı gerekli; **çalışma zamanında** Windows,
`libdev.dll` ve `w32-pthreads.dll`'i **exe ile aynı klasörde** arar (`lib/win64-release/`
klasöründe değil). Bu artık `CMakeLists.txt` içinde otomatik yapılıyor
(`add_custom_command(... POST_BUILD ...)`) — elle kopyalamana gerek yok, build ettiğinde
DLL'ler otomatik olarak `cpp-worker/build/Release/` (veya derleyicine göre eşdeğer klasöre)
kopyalanacak. `libdev.pdb` opsiyonel (sadece Visual Studio'da debug için), kopyalanmasa da
program çalışır.

## 6. Git'e commit edilmeyecekler

`.gitignore` şunları hariç tutuyor: `*.dll`, `*.so`, `*.dylib`, `*.lib`, `*.a`, `*.pdb`, ve
`cpp-worker/include/**/*.hpp` (SDK header/lib'leri lisanslı, proprietary — repoya commit
edilmemeli). `.gitkeep` ve `.README.md` dosyaları hariç tutulmuyor, onlar kalıyor ki boş
klasör yapısı git'te görünsün.

## 7. Doğrulama

Dosyaları yerleştirdikten sonra hızlı kontrol (Windows PowerShell, repo kökünde):

```powershell
Test-Path .\cpp-worker\include\dev\dev.hpp        # zaten True olmalı
Test-Path .\cpp-worker\include\dev\devs.hpp       # zaten True olmalı
Test-Path .\cpp-worker\include\util\comm.hpp      # senin eklemen gereken
Get-ChildItem .\cpp-worker\lib\win64-release\      # libdev.dll/.lib/.pdb + w32-pthreads.dll
```

Hepsi dolu görünüyorsa, `cpp-worker/src/main.cpp` gerçek SDK koduyla yazılmaya hazır
(bkz. `PROJECT_STATUS.md` adım 6).

## 8. ZeroMQ/JSON bağımlılıkları — vcpkg kurulumu

`libdev` SDK'sının aksine, `libzmq`/`cppzmq` (ZeroMQ) ve `nlohmann-json` (JSON ayrıştırma)
proprietary değil, açık kaynak — bu yüzden elle indirip repoya yerleştirmek yerine
**vcpkg (manifest modu)** ile yönetiliyor. `cpp-worker/vcpkg.json` bu iki bağımlılığı
tanımlar; kurulumu yapan kişi sadece vcpkg'nin kendisini bir kere kurar, geri kalanı
CMake otomatik halleder.

### 8.1 Tek seferlik vcpkg kurulumu (Windows)

```powershell
# Herhangi bir sabit klasöre (repo dışı, örn. C:\dev\vcpkg) klonla
git clone https://github.com/microsoft/vcpkg C:\dev\vcpkg
C:\dev\vcpkg\bootstrap-vcpkg.bat

# VCPKG_ROOT'u kalıcı kullanıcı ortam değişkeni olarak ayarla (bir kere, sonra terminali yeniden aç)
setx VCPKG_ROOT C:\dev\vcpkg
```

`VCPKG_ROOT` her repo/proje için ortaktır — vcpkg'yi tekrar klonlamaya gerek yok, tek
makinede bir kere kurulur.

### 8.2 `cpp-worker` içinde derleme

`cpp-worker/CMakePresets.json`, `VCPKG_ROOT` ortam değişkenini otomatik okuyup CMake
toolchain dosyası olarak kullanır ve generator'ı açıkça `Visual Studio 17 2022`/`x64`
olarak sabitler (bkz. `ARCHITECTURE.md` §3.4 — MinGW ile karışmasın diye):

```powershell
cd cpp-worker
cmake --preset windows-release
cmake --build --preset windows-release
```

İlk `cmake --preset` çalıştırıldığında vcpkg, `vcpkg.json`'daki `cppzmq` ve
`nlohmann-json` paketlerini (ve bunların bağımlılığı olan `libzmq`'yu) otomatik indirip
derler — bu ilk seferde birkaç dakika sürebilir, sonraki derlemelerde (paketler
`cpp-worker/vcpkg_installed/` altında önbelleklendiği için) tekrar indirilmez.

**Not**: vcpkg'nin varsayılan Windows triplet'i (`x64-windows`) zaten MSVC ile derler,
bu yüzden `libdev.lib`/`.dll` ile ABI uyumu otomatik sağlanır — ayrıca bir ayar
gerekmez, ama build'i her zaman `cmake --preset` üzerinden başlatmak (elle
`cmake -G "MinGW Makefiles" ..` gibi komutlar çalıştırmamak) önemli.
