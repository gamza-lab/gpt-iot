int redPin = 9;   // Red LED 핀
int greenPin = 10; // Green LED 핀
int bluePin = 11;  // Blue LED 핀

void setup() {
  Serial.begin(9600); // 시리얼 통신 초기화
  pinMode(redPin, OUTPUT);
  pinMode(greenPin, OUTPUT);
  pinMode(bluePin, OUTPUT);
}

void loop() {
  if (Serial.available() > 0) {
    String rgbData = Serial.readStringUntil('\n'); // '\n' 기준으로 데이터 읽기
    int commaIndex1 = rgbData.indexOf(','); // 첫 번째 쉼표 위치
    int commaIndex2 = rgbData.lastIndexOf(','); // 두 번째 쉼표 위치

    if (commaIndex1 > 0 && commaIndex2 > commaIndex1) {
      // RGB 값 분리
      int red = rgbData.substring(0, commaIndex1).toInt();
      int green = rgbData.substring(commaIndex1 + 1, commaIndex2).toInt();
      int blue = rgbData.substring(commaIndex2 + 1).toInt();
    
    } else {
      Serial.println("Invalid data received.");
    }
  }
}
