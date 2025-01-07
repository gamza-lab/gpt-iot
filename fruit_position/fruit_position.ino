#include <Arduino_JSON.h>
#include <Servo.h>

// Define the servo pin
const int servoPin = 13;

Servo myServo;

// Variable to store incoming JSON data
String inputData = "";

void setup() {
  Serial.begin(9600); // 시리얼 통신 초기화

  myServo.attach(servoPin);
  
  // Initialize servo to 90 degrees (neutral position)
  myServo.write(90);
  
  Serial.println("Servo Control Ready. Awaiting JSON positions...");
}

void loop() {
  if (Serial.available() > 0) {
    String input = Serial.readStringUntil('\n'); // 개행 문자까지 읽기
    Serial.print("Received JSON: ");
    Serial.println(input);
    

    // JSON 파싱
    JSONVar jsonData = JSON.parse(input);
    
    // Check for parsing errors
    if (JSON.typeof(jsonData) == "undefined") {
      Serial.println("Parsing failed! Please check the JSON format.");
      return;
    }
    
    if (jsonData.hasOwnProperty("position")) {
      String position = (const char*)jsonData["position"];
      
      // Define positions and corresponding angles
      if (position == "left") {
        myServo.write(0); // Move servo to 0 degrees (left)
        Serial.println("Servo moved to left (0 degrees).");
      }
      else if (position == "center") {
        myServo.write(90); // Move servo to 90 degrees (center)
        Serial.println("Servo moved to center (90 degrees).");
      }
      else if (position == "right") {
        myServo.write(180); // Move servo to 180 degrees (right)
        Serial.println("Servo moved to right (180 degrees).");
      }
      else {
        Serial.println("Unknown position! Use 'left', 'center', or 'right'.");
      }
    }
  }
}
