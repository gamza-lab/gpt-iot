#include <Arduino_JSON.h>

int redPin = 11;   // Red LED 핀
int greenPin = 12; // Green LED 핀
int bluePin = 13;  // Blue LED 핀

void setup() {
  Serial.begin(9600); // 시리얼 통신 초기화
  pinMode(redPin, OUTPUT);
  pinMode(greenPin, OUTPUT);
  pinMode(bluePin, OUTPUT);
}

void loop() {
  if (Serial.available() > 0) {
    String input = Serial.readStringUntil('\n'); // 개행 문자까지 읽기
    Serial.print("Received JSON: ");
    Serial.println(input);
    

    // JSON 파싱
    JSONVar doc;
    doc = JSON.parse(input);

    // 파싱 에러 확인
    if (JSON.typeof(doc) == "undefined") {
      Serial.println("Parsing input failed!");
      return;
    }

    int red = doc["r"];
    int green = doc["g"];
    int blue = doc["b"];

    analogWrite(11, red);
    analogWrite(13, blue);
    analogWrite(12, green);
  }
}
