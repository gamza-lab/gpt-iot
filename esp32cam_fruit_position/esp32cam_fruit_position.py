#include "esp_camera.h"
#include <WiFi.h>
#include <ESPAsyncWebServer.h>
#include <Servo.h> // 서보 모터를 사용하는 경우

// Wi-Fi 설정
const char* ssid = "Your_SSID";
const char* password = "Your_PASSWORD";

// 스트리밍 서버 초기화
AsyncWebServer server(80);

// 서보 모터 핀 설정 (DC 모터의 경우 다른 방식으로 제어)
Servo motor;
const int motorPin = 14; // 서보 모터 핀 번호 (GPIO14)

// 스트리밍 핸들러
static esp_err_t stream_handler(httpd_req_t *req) {
    camera_fb_t *fb = NULL;
    esp_err_t res = ESP_OK;
    size_t _jpg_buf_len;
    uint8_t *_jpg_buf;

    res = httpd_resp_set_type(req, "multipart/x-mixed-replace; boundary=frame");
    if (res != ESP_OK) {
        return res;
    }

    while (true) {
        fb = esp_camera_fb_get();
        if (!fb) {
            Serial.println("Camera capture failed");
            return ESP_FAIL;
        }
        if (fb->format != PIXFORMAT_JPEG) {
            bool jpeg_converted = frame2jpg(fb, 80, &_jpg_buf, &_jpg_buf_len);
            esp_camera_fb_return(fb);
            if (!jpeg_converted) {
                Serial.println("JPEG compression failed");
                return ESP_FAIL;
            }
        } else {
            _jpg_buf_len = fb->len;
            _jpg_buf = fb->buf;
        }

        char part_buf[64];
        size_t hlen = snprintf(part_buf, 64, "--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %zu\r\n\r\n", _jpg_buf_len);
        res = httpd_resp_send_chunk(req, part_buf, hlen);
        if (res == ESP_OK) {
            res = httpd_resp_send_chunk(req, (const char *)_jpg_buf, _jpg_buf_len);
        }
        if (res == ESP_OK) {
            res = httpd_resp_send_chunk(req, "\r\n", 2);
        }
        esp_camera_fb_return(fb);
        if (res != ESP_OK) {
            break;
        }
    }
    return res;
}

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
    Serial.println("Connected to WiFi");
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
    config.jpeg_quality = 10;
    config.fb_count = 2;

    if (esp_camera_init(&config) != ESP_OK) {
        Serial.println("Camera init failed");
        return;
    }

    // 모터 초기화
    motor.attach(motorPin);
    motor.write(0);

    // HTTP 서버 설정
    server.on("/stream", HTTP_GET, [](AsyncWebServerRequest *request) {
        request->send(200, "text/plain", "Stream started");
    });

    server.on("/motor", HTTP_GET, handleMotorRequest);

    // 서버 시작
    server.begin();
}

void loop() {
    // 루프는 필요 없음. 비동기 처리로 작동
}
