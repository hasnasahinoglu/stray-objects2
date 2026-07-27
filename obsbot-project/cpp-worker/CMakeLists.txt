# cpp-worker derleme konfigurasyonu.
# ZMQ/JSON bagimliliklari vcpkg manifest modu ile yonetilir (bkz. vcpkg.json,
# CMakePresets.json, docs/SDK_SETUP.md #8). Bu dosyayi elle `cmake ..` ile degil,
# `cmake --preset windows-release` ile calistirin.
cmake_minimum_required(VERSION 3.21)
project(cpp_worker CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# ABI guvenligi (bkz. ARCHITECTURE.md #3.4): libdev.dll STL tiplerini (std::string,
# std::shared_ptr, std::list) DLL sinirindan gecirdigi icin sadece MSVC ile
# derlenebilir. Yanlislikla MinGW/g++ ile derleme denemesini erken ve acik bir
# hatayla durdur (aksi halde link hatasi ya da sessiz runtime bozulmasi olur).
if(WIN32 AND NOT MSVC)
    message(FATAL_ERROR
        "cpp-worker Windows'ta sadece MSVC ile derlenebilir (libdev.dll STL "
        "tiplerini DLL sinirindan geciriyor, MinGW ile ABI uyumsuz - bkz. "
        "ARCHITECTURE.md #3.4). 'cmake --preset windows-release' kullanin, "
        "MinGW/g++ toolchain'ini secmeyin.")
endif()

find_package(cppzmq CONFIG REQUIRED)
find_package(nlohmann_json CONFIG REQUIRED)

add_executable(cpp_worker src/main.cpp)

target_include_directories(cpp_worker PRIVATE
    ${CMAKE_SOURCE_DIR}/include
)

target_link_libraries(cpp_worker PRIVATE
    cppzmq
    nlohmann_json::nlohmann_json
)

# Platforma gore SDK lib klasoru secimi (bkz. ARCHITECTURE.md #7 Platform Matrisi).
# NOT: bu yollar bizim REPO ICI klasor adlarimiz (cpp-worker/lib/<platform>/) -
# SDK indirme paketindeki klasor adlari farkli (windows/, linux/, macos/ -
# bkz. docs/SDK_SETUP.md "Kaynak -> Hedef" tablosu, kopyalarken isim degisiyor).
if(WIN32)
    set(OBSBOT_LIB_DIR ${CMAKE_SOURCE_DIR}/lib/win64-release)
elseif(APPLE)
    if(CMAKE_SYSTEM_PROCESSOR MATCHES "arm64")
        set(OBSBOT_LIB_DIR ${CMAKE_SOURCE_DIR}/lib/macos-arm64-release)
    else()
        set(OBSBOT_LIB_DIR ${CMAKE_SOURCE_DIR}/lib/macos-x86_64-release)
    endif()
elseif(CMAKE_SYSTEM_PROCESSOR MATCHES "aarch64|arm64")
    set(OBSBOT_LIB_DIR ${CMAKE_SOURCE_DIR}/lib/linux-arm64-release)
else()
    set(OBSBOT_LIB_DIR ${CMAKE_SOURCE_DIR}/lib/linux-x86_64-release)
endif()

target_link_directories(cpp_worker PRIVATE ${OBSBOT_LIB_DIR})
target_link_libraries(cpp_worker PRIVATE libdev)

# Windows'ta build sonrasi libdev.dll ve w32-pthreads.dll'i exe yanina kopyala
# (DLL'ler lib/ klasorunde degil, exe ile ayni klasorde aranir - bkz. SDK_SETUP.md #4)
if(WIN32)
    add_custom_command(TARGET cpp_worker POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            ${OBSBOT_LIB_DIR}/libdev.dll
            $<TARGET_FILE_DIR:cpp_worker>
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            ${OBSBOT_LIB_DIR}/w32-pthreads.dll
            $<TARGET_FILE_DIR:cpp_worker>
    )
endif()
