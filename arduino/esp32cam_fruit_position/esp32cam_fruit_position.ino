#include "esp_camera.h"
#include <WiFi.h>
#include "wifi_credentials.h" // Wi-Fi SSID와 비밀번호가 저장된 헤더 파일
#include <ESPAsyncWebServer.h>
#include <ESP32Servo.h> // ESP32Servo 라이브러리

// 카메라 핀 설정
#define CAMERA_MODEL_AI_THINKER
#include "camera_pins.h"

// AsyncWebServer 초기화
AsyncWebServer server(80);

// 서보 모터 핀 설정
const int servoPin = 14; // 서보 모터 핀
Servo servo;            // 서보 모터 객체 생성

// 모터 상태 플래그
volatile bool isMotorMoving = false;

// 스트리밍 핸들러
void handleStreamRequest(AsyncWebServerRequest *request) {
    request->sendChunked("multipart/x-mixed-replace; boundary=frame", [](uint8_t *buffer, size_t maxLen, size_t index) -> size_t {
        static camera_fb_t *fb = nullptr;
        static size_t fb_offset = 0;
        static char part_buf[64];

        if (index == 0) {
            fb = esp_camera_fb_get();
            fb_offset = 0;
            if (!fb) {
                Serial.println("Camera capture failed");
                return 0;
            }
            size_t hlen = snprintf(part_buf, sizeof(part_buf), "--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %zu\r\n\r\n", fb->len);
            memcpy(buffer, part_buf, hlen);
            return hlen;
        }

        if (fb) {
            size_t chunkSize = maxLen < (fb->len - fb_offset) ? maxLen : (fb->len - fb_offset);
            memcpy(buffer, fb->buf + fb_offset, chunkSize);
            fb_offset += chunkSize;

            if (fb_offset >= fb->len) {
                esp_camera_fb_return(fb);
                fb = nullptr;
            }

            return chunkSize;
        }

        return 0;
    });
}

// 모터 제어 핸들러
void handleMotorRequest(AsyncWebServerRequest *request) {
    if (isMotorMoving) {
        request->send(503, "text/plain", "Motor is currently moving. Please try again later.");
        return;
    }

    if (request->hasParam("direction")) {
        String direction = request->getParam("direction")->value();
        if (direction == "left") {
            isMotorMoving = true;
            servo.write(0); // 서보 모터를 왼쪽으로 이동
            isMotorMoving = false;
            request->send(200, "text/plain", "Motor moved left");
        } else if (direction == "right") {
            isMotorMoving = true;
            servo.write(180); // 서보 모터를 오른쪽으로 이동
            isMotorMoving = false;
            request->send(200, "text/plain", "Motor moved right");
        } else {
            request->send(400, "text/plain", "Invalid direction");
        }
    } else {
        request->send(400, "text/plain", "Missing direction parameter");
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
    Serial.print("WiFi connected. IP address: ");
    Serial.println(WiFi.localIP());

    // 카메라 초기화
    camera_config_t config;
    config.ledc_channel = LEDC_CHANNEL_0;
    config.ledc_timer = LEDC_TIMER_0;
    config.pin_d0 = Y2_GPIO_NUM;
    config.pin_d1 = Y3_GPIO_NUM;
    config.pin_d2 = Y4_GPIO_NUM;
    config.pin_d3 = Y5_GPIO_NUM;
    config.pin_d4 = Y6_GPIO_NUM;
    config.pin_d5 = Y7_GPIO_NUM;
    config.pin_d6 = Y8_GPIO_NUM;
    config.pin_d7 = Y9_GPIO_NUM;
    config.pin_xclk = XCLK_GPIO_NUM;
    config.pin_pclk = PCLK_GPIO_NUM;
    config.pin_vsync = VSYNC_GPIO_NUM;
    config.pin_href = HREF_GPIO_NUM;
    config.pin_sccb_sda = SIOD_GPIO_NUM;
    config.pin_sccb_scl = SIOC_GPIO_NUM;
    config.pin_pwdn = PWDN_GPIO_NUM;
    config.pin_reset = RESET_GPIO_NUM;
    config.xclk_freq_hz = 20000000;
    config.pixel_format = PIXFORMAT_JPEG;
    config.frame_size = FRAMESIZE_SVGA;
    config.jpeg_quality = 10; // 더 나은 품질
    config.fb_count = 2;      // 프레임 버퍼 수 증가

    if (esp_camera_init(&config) != ESP_OK) {
        Serial.println("Camera init failed");
        return;
    }

    // 서보 모터 초기화
    servo.attach(servoPin);
    //servo.write(90); // 초기 위치를 중립으로 설정

    // HTTP 핸들러 등록
    server.on("/stream", HTTP_GET, handleStreamRequest);
    server.on("/motor", HTTP_GET, handleMotorRequest);

    // 서버 시작
    server.begin();
    Serial.println("Server started");
}

void loop() {
    // 메인 루프는 필요하지 않음
}
