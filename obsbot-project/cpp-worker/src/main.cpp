// cpp-worker giris noktasi.
// Sorumluluk: OBSBOT libdev SDK'yi baslatir, ZeroMQ REP soketi acar (bkz. API_CONTRACT.md #6),
// gelen JSON komutlarini SDK fonksiyonlarina yonlendirir.
// Bu dosya "aptal donanim" prensibine gore yazilmistir: hicbir is mantigi/karar icermez,
// sadece python-core'dan gelen komutlari SDK'ya iletir (bkz. ARCHITECTURE.md #4).
//
// Cihaz bulunamazsa asla cokmez; her kontrol komutuna {"status":"error","detail":"no_device"}
// doner (bkz. ARCHITECTURE.md #4.1.1). "ping" komutu cihazdan bagimsizdir - sadece bu surecin
// (ve ZMQ dongusunun) ayakta oldugunu dogrular.

#include <atomic>
#include <chrono>
#include <csignal>
#include <cstdlib>
#include <iostream>
#include <mutex>
#include <string>
#include <thread>

#include <nlohmann/json.hpp>
#include <zmq.hpp>

#include "dev/devs.hpp"

using json = nlohmann::json;

namespace {

std::atomic<bool> g_running{true};

std::mutex g_dev_mutex;
std::shared_ptr<Device> g_active_dev; // g_dev_mutex ile korunur

void handleSignal(int /*signum*/) { g_running = false; }

// Devices::get().setDevChangedCallback ile kayit edilir; SDK'nin kendi ic
// thread'inden cagrilabilir, bu yuzden g_dev_mutex zorunlu.
void onDevChanged(std::string dev_sn, bool connected, void * /*param*/) {
	std::lock_guard<std::mutex> lock(g_dev_mutex);
	if (connected) {
		if (!g_active_dev) {
			g_active_dev = Devices::get().getDevBySn(dev_sn);
			std::cout << "[cpp-worker] cihaz bagli: " << dev_sn << std::endl;
		}
	} else if (g_active_dev && g_active_dev->devSn() == dev_sn) {
		std::cout << "[cpp-worker] cihaz koptu: " << dev_sn << std::endl;
		g_active_dev.reset();
	}
}

std::shared_ptr<Device> activeDevice() {
	std::lock_guard<std::mutex> lock(g_dev_mutex);
	return g_active_dev;
}

// CPP_PORT ortam degiskeninden dinleme portunu okur (bkz. ARCHITECTURE.md #3.3).
// .env bu surec tarafindan ayristirilmaz - sadece isletim sistemi ortam degiskeni.
int listenPort() {
	const char *env_port = std::getenv("CPP_PORT");
	if (env_port == nullptr) {
		return 5555;
	}
	try {
		int port = std::stoi(env_port);
		return (port > 0 && port < 65536) ? port : 5555;
	} catch (...) {
		return 5555;
	}
}

json okResponse() { return json{{"status", "ok"}}; }

json errorResponse(const std::string &detail) {
	return json{{"status", "error"}, {"detail", detail}};
}

json noDeviceResponse() { return errorResponse("no_device"); }

// {"cmd":"zoom","value":2.0} -> API_CONTRACT.md #6
json handleZoom(const json &req, const std::shared_ptr<Device> &dev) {
	if (!dev) {
		return noDeviceResponse();
	}
	if (!req.contains("value") || !req["value"].is_number()) {
		return errorResponse("missing_or_invalid_value");
	}
	const float value = req["value"].get<float>();
	const int32_t ret = dev->cameraSetZoomAbsoluteR(value);
	return ret == RM_RET_OK ? okResponse() : errorResponse("zoom_failed");
}

// {"cmd":"gimbal","yaw":0,"pitch":-20,"roll":0} -> API_CONTRACT.md #6
// NOT: API_CONTRACT/ZMQ mesaji (yaw, pitch, roll) sirasinda, ancak SDK fonksiyonu
// aiSetGimbalMotorAngleR(pitch, yaw, roll) sirasinda parametre aliyor - dikkat.
json handleGimbal(const json &req, const std::shared_ptr<Device> &dev) {
	if (!dev) {
		return noDeviceResponse();
	}
	const float yaw = req.value("yaw", 0.0f);
	const float pitch = req.value("pitch", 0.0f);
	const float roll = req.value("roll", 0.0f);
	const int32_t ret = dev->aiSetGimbalMotorAngleR(pitch, yaw, roll);
	return ret == RM_RET_OK ? okResponse() : errorResponse("gimbal_failed");
}

// {"cmd":"ai_track","mode":"human","enabled":true} -> API_CONTRACT.md #6
// Best-effort: cameraSetAiModeU Tiny3/Tiny3Lite icin resmi olarak dogrulanmamis
// en olasi aday (bkz. SDK_FUNCTIONS.md "ai_track"). Basarisiz olursa (RM_RET_ERR)
// sistem cokmez, sadece hata doner - python-core bunu ustte 503'e cevirebilir.
json handleAiTrack(const json &req, const std::shared_ptr<Device> &dev) {
	if (!dev) {
		return noDeviceResponse();
	}
	const std::string mode = req.value("mode", "none");
	const bool enabled = req.value("enabled", false);

	Device::AiWorkModeType ai_mode = Device::AiWorkModeNone;
	if (enabled) {
		if (mode == "human") {
			ai_mode = Device::AiWorkModeHuman;
		} else if (mode != "none") {
			return errorResponse("unsupported_ai_track_mode");
		}
	}

	const int32_t ret = dev->cameraSetAiModeU(ai_mode);
	return ret == RM_RET_OK ? okResponse() : errorResponse("ai_track_failed");
}

// {"cmd":"device_info"} -> API_CONTRACT.md #6
json handleDeviceInfo(const std::shared_ptr<Device> &dev) {
	if (!dev) {
		return noDeviceResponse();
	}
	json resp = okResponse();
	resp["model"] = "Tiny 3 Lite";
	resp["fw"] = dev->devVersion();
	return resp;
}

json dispatch(const json &req) {
	if (!req.contains("cmd") || !req["cmd"].is_string()) {
		return errorResponse("missing_cmd");
	}
	const std::string cmd = req["cmd"].get<std::string>();

	// ping cihazdan bagimsizdir - sadece worker/ZMQ dongusunun canliligini
	// dogrular (bkz. API_CONTRACT.md #6 "Saglik kontrolu").
	if (cmd == "ping") {
		return okResponse();
	}

	const auto dev = activeDevice();
	if (cmd == "zoom") {
		return handleZoom(req, dev);
	}
	if (cmd == "gimbal") {
		return handleGimbal(req, dev);
	}
	if (cmd == "ai_track") {
		return handleAiTrack(req, dev);
	}
	if (cmd == "device_info") {
		return handleDeviceInfo(dev);
	}
	return errorResponse("unknown_cmd:" + cmd);
}

// Baslangicta zaten bagli olan cihazlari yakalar (setDevChangedCallback sadece
// kayittan SONRAKI plug/unplug olaylarini garanti eder). bkz. OBSBOT_Sample/main.cpp
// referansindaki 3 saniyelik kesif bekleme paterni.
void discoverInitialDevice() {
	std::this_thread::sleep_for(std::chrono::milliseconds(2000));
	std::lock_guard<std::mutex> lock(g_dev_mutex);
	if (g_active_dev) {
		return; // callback zaten yakaladi
	}
	auto dev_list = Devices::get().getDevList();
	if (dev_list.empty()) {
		std::cout << "[cpp-worker] cihaz bulunamadi - no_device modunda "
			     "calisilacak (bkz. ARCHITECTURE.md #4.1.1)"
			  << std::endl;
		return;
	}
	g_active_dev = dev_list.front();
	std::cout << "[cpp-worker] cihaz bulundu: " << g_active_dev->devSn()
		  << std::endl;
}

} // namespace

int main() {
	std::signal(SIGINT, handleSignal);
	std::signal(SIGTERM, handleSignal);

	Devices::get().setDevChangedCallback(onDevChanged, nullptr);
	discoverInitialDevice();

	const int port = listenPort();

	zmq::context_t context(1);
	zmq::socket_t socket(context, zmq::socket_type::rep);
	// Sonsuza kadar bloklamamak icin timeout - g_running (Ctrl+C/SIGTERM)
	// periyodik olarak kontrol edilebilsin diye (bkz. asagidaki ana dongu).
	socket.set(zmq::sockopt::rcvtimeo, 500);
	socket.set(zmq::sockopt::linger, 0);
	socket.bind("tcp://*:" + std::to_string(port));

	std::cout << "[cpp-worker] hazir, tcp://*:" << port << " dinleniyor"
		  << std::endl;

	while (g_running) {
		zmq::message_t request;
		const auto result = socket.recv(request, zmq::recv_flags::none);
		if (!result) {
			continue; // timeout - g_running'i tekrar kontrol etmek icin donguye devam
		}

		json response;
		try {
			const std::string payload(
				static_cast<const char *>(request.data()), request.size());
			const json req_json = json::parse(payload);
			response = dispatch(req_json);
		} catch (const json::parse_error &) {
			response = errorResponse("invalid_json");
		} catch (const std::exception &ex) {
			// "Aptal donanim" prensibi: hicbir sebeple cokmemeli (bkz. CLAUDE.md).
			response = errorResponse(std::string("internal_error:") + ex.what());
		}

		const std::string reply = response.dump();
		socket.send(zmq::buffer(reply), zmq::send_flags::none);
	}

	std::cout << "[cpp-worker] kapatiliyor" << std::endl;
	Devices::get().close();
	return 0;
}
