#include <WiFi.h>
#include <ESPAsyncWebServer.h>
#include <ESP32Servo.h> // ESP32 전용 Servo 라이브러리
#include "wifi_credentials.h"

// 서보 모터 설정
Servo motor;
const int motorPin = 14; // 서보 모터 연결 핀 번호

// HTTP 서버 초기화
AsyncWebServer server(80);

// 모터 제어 핸들러
void handleMotorRequest(AsyncWebServerRequest *request) {
    if (request->hasParam("action")) {
        String action = request->getParam("action")->value();
        if (action == "rotate") {
            motor.write(90); // 서보 모터를 90도로 회전
            delay(1000);
            motor.write(0);  // 서보 모터를 초기 위치로 복귀
            request->send(200, "text/plain", "Motor rotated");
        } else {
            request->send(400, "text/plain", "Invalid action");
        }
    } else {
        request->send(400, "text/plain", "Missing action parameter");
    }
}

void setup() {
    Serial.begin(115200);

    // Wi-Fi 연결
    WiFi.begin(ssid, password);
    while (WiFi.status() != WL_CONNECTED) {
        delay(1000);
        Serial.println("Connecting to WiFi...");
    }
    Serial.println("WiFi connected");
    Serial.println(WiFi.localIP());

    // 서보 모터 초기화
    motor.attach(motorPin);
    motor.write(0); // 초기 위치 설정

    // HTTP 서버 설정
    server.on("/motor", HTTP_GET, handleMotorRequest);
    server.begin();
    Serial.println("Server started");
}

void loop() {
    // 비동기 서버 작동 중
}
