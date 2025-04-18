// 슬레이브 마이크로비트 코드
basic.showIcon(IconNames.Happy)
radio.setGroup(7)

// 서보모터 중앙값 설정 (90도)
const SERVO_CENTER = 90
const SERVO_LEFT = 80    // 왼쪽 최대 (중앙에서 -10도)
const SERVO_RIGHT = 100  // 오른쪽 최대 (중앙에서 +10도)

// DC모터 속도 설정 (0-100%)
const MOTOR_STOP = 0
const MOTOR_FORWARD = 75  // 75% 속도
const MOTOR_BACKWARD = 75 // 75% 속도

// 초기화: 모터 정지 및 서보 중앙
motor.servo(motor.Servos.S8, SERVO_CENTER)  // 서보모터 중앙
motor.MotorRun(motor.Motors.M1, motor.Dir.CW, 0)  // DC모터 정지

// 마지막 명령 수신 시간
let lastCommandTime = 0

// 라디오로 명령 수신
radio.onReceivedString(function(receivedString: string) {
    let command = receivedString.toLowerCase()
    showDirection(command)
    controlVehicle(command)
    lastCommandTime = input.runningTime()
})

// 방향에 따른 LED 패턴 표시
function showDirection(direction: string) {
    switch (direction) {
        case "forward":
            basic.showArrow(ArrowNames.North)
            break
        case "backward":
            basic.showArrow(ArrowNames.South)
            break
        case "left":
            basic.showArrow(ArrowNames.West)
            break
        case "right":
            basic.showArrow(ArrowNames.East)
            break
        case "stop":
            basic.showIcon(IconNames.Diamond)
            break
        default:
            basic.showIcon(IconNames.No)
    }
}

// DC모터 제어 함수
function controlDCMotor(speed: number) {
    if (speed > 0) {
        // 전진
        motor.MotorRun(motor.Motors.M1, motor.Dir.CW, speed)
    } else if (speed < 0) {
        // 후진
        motor.MotorRun(motor.Motors.M1, motor.Dir.CCW, Math.abs(speed))
    } else {
        // 정지
        motor.MotorRun(motor.Motors.M1, motor.Dir.CW, 0)
    }
}

// RC카 제어 (DC모터 + 서보모터)
function controlVehicle(direction: string) {
    switch (direction) {
        case "forward":
            motor.servo(motor.Servos.S8, SERVO_CENTER)  // 바퀴 정렬
            controlDCMotor(MOTOR_FORWARD)  // 전진
            break
        case "backward":
            motor.servo(motor.Servos.S8, SERVO_CENTER)  // 바퀴 정렬
            controlDCMotor(-MOTOR_BACKWARD)  // 후진
            break
        case "left":
            motor.servo(motor.Servos.S8, SERVO_LEFT)  // 왼쪽으로 조향
            controlDCMotor(MOTOR_FORWARD)  // 전진하며 회전
            break
        case "right":
            motor.servo(motor.Servos.S8, SERVO_RIGHT)  // 오른쪽으로 조향
            controlDCMotor(MOTOR_FORWARD)  // 전진하며 회전
            break
        case "stop":
            motor.servo(motor.Servos.S8, SERVO_CENTER)  // 바퀴 정렬
            controlDCMotor(MOTOR_STOP)  // 정지
            break
    }
}

// 디버깅을 위한 하트비트 표시
basic.forever(function() {
    // 마지막 명령 이후 1초가 지났으면 하트비트 표시
    if (input.runningTime() - lastCommandTime > 1000) {
        basic.showIcon(IconNames.Heart)
        basic.pause(100)
        basic.clearScreen()
        basic.pause(900)
    }
}) 