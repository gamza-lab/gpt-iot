void setup() {
  Serial.begin(9600); // 시리얼 통신 초기화
}

void loop() {
  // 시리얼 데이터가 수신되었는지 확인
  if (Serial.available() > 0) {
    String data = Serial.readStringUntil('\n'); // '\n' 단위로 데이터 읽기
    Serial.print("Received: "); 
    Serial.println(data); // 받은 데이터를 즉시 반환
  }
}
