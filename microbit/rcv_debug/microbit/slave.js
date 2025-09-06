// 슬레이브 마이크로비트 - 6방향 RC카 제어 (숫자 명령, 배열 기반)

// 라디오 설정
radio.setGroup(1);
radio.setTransmitPower(7);

// 서보 각도 상수
const SERVO_CENTER = 90;
const SERVO_LEFT = 115;
const SERVO_RIGHT = 65;

// 모터 속도 상수
const MOTOR_SPEED = 55;       // 기본 속도
const MOTOR_SPEED_CURVE = 70; // 커브 속도

// 명령별 [모터속도, 서보각도] 배열 (인덱스 0~6)
const MOTOR_COMMANDS = [
    [0, SERVO_CENTER],                // 0: stop
    [MOTOR_SPEED, SERVO_CENTER],      // 1: forward  
    [MOTOR_SPEED_CURVE, SERVO_LEFT],  // 2: left-forward
    [MOTOR_SPEED_CURVE, SERVO_RIGHT], // 3: right-forward
    [-MOTOR_SPEED, SERVO_CENTER],     // 4: backward
    [-MOTOR_SPEED_CURVE, SERVO_LEFT], // 5: left-backward
    [-MOTOR_SPEED_CURVE, SERVO_RIGHT] // 6: right-backward
];

// 시작 표시
basic.showIcon(IconNames.Heart);

// 숫자 명령 수신
radio.onReceivedNumber(function (commandNumber) {
    // 유효한 명령인지 확인 (0~6)
    if (commandNumber >= 0 && commandNumber <= 6) {
        // 배열에서 모터속도와 서보각도 가져오기
        let motorSpeed = MOTOR_COMMANDS[commandNumber][0];
        let servoAngle = MOTOR_COMMANDS[commandNumber][1];
        
        // 모터 제어
        setMotorSpeed(motorSpeed);
        motor.servo(motor.Servos.S8, servoAngle);
        
        // LED 표시 (간단한 조건문)
        if (commandNumber === 0) {
            basic.showIcon(IconNames.Square);
        } else if (commandNumber === 1) {
            basic.showArrow(ArrowNames.North);
        } else if (commandNumber === 2) {
            basic.showArrow(ArrowNames.NorthWest);
        } else if (commandNumber === 3) {
            basic.showArrow(ArrowNames.NorthEast);
        } else if (commandNumber === 4) {
            basic.showArrow(ArrowNames.South);
        } else if (commandNumber === 5) {
            basic.showArrow(ArrowNames.SouthWest);
        } else if (commandNumber === 6) {
            basic.showArrow(ArrowNames.SouthEast);
        }
    }
});

// 모터 속도 제어 함수
function setMotorSpeed(speed) {
    if (speed > 0) {
        motor.MotorRun(motor.Motors.M1, motor.Dir.CW, speed);
    } else if (speed < 0) {
        motor.MotorRun(motor.Motors.M1, motor.Dir.CCW, Math.abs(speed));
    } else {
        motor.motorStopAll();
    }
}

// 초기화
motor.motorStopAll();
motor.servo(motor.Servos.S8, SERVO_CENTER);

// A 버튼 누르면 전진
input.onButtonPressed(Button.A, function () {
    setMotorSpeed(MOTOR_SPEED);
    motor.servo(motor.Servos.S8, SERVO_CENTER);
    basic.showArrow(ArrowNames.North);
});

// B 버튼 누르면 정지
input.onButtonPressed(Button.B, function () {
    motor.motorStopAll();
    motor.servo(motor.Servos.S8, SERVO_CENTER);
    basic.showIcon(IconNames.Square);
});
