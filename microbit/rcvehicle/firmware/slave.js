// 슬레이브 마이크로비트 코드
basic.showIcon(IconNames.Happy)
radio.setGroup(42)  // slave와 동일한 그룹으로 설정

// 명령 코드 정의 (숫자로 처리하여 속도 향상)
const CMD_FORWARD = 1
const CMD_BACKWARD = 2
const CMD_LEFT = 3
const CMD_RIGHT = 4
const CMD_STOP = 5
const CMD_LEFT_BACKWARD = 6
const CMD_RIGHT_BACKWARD = 7

// 서보모터 각도 설정 (90도 기준)
const SERVO_CENTER = 90
const SERVO_LEFT = 110    // 왼쪽 최대 (중앙에서 +45도)
const SERVO_RIGHT = 70    // 오른쪽 최대 (중앙에서 -45도)

// DC모터 속도 설정 (0-100%)
const MOTOR_STOP = 0
const MOTOR_FORWARD = 100  // 100% 속도
const MOTOR_BACKWARD = 100 // 100% 속도

// 초기화: 모터 정지 및 서보 중앙
motor.servo(motor.Servos.S8, SERVO_CENTER)  // 서보모터 중앙
motor.MotorRun(motor.Motors.M1, motor.Dir.CW, 0)  // DC모터 정지

// 마지막 명령 수신 시간
let lastCommandTime = 0
let lastCommand = 0

// 명령 처리 및 응답 전송
function processCommand(cmd) {
    // 같은 명령이면 무시
    if (cmd == lastCommand) {
        return
    }
    
    lastCommand = cmd
    lastCommandTime = input.runningTime()
    
    if (cmd == CMD_FORWARD) {
        motor.MotorRun(motor.Motors.M1, motor.Dir.CW, MOTOR_FORWARD)
        motor.servo(motor.Servos.S8, SERVO_CENTER)
    } else if (cmd == CMD_BACKWARD) {
        motor.MotorRun(motor.Motors.M1, motor.Dir.CCW, MOTOR_BACKWARD)
        motor.servo(motor.Servos.S8, SERVO_CENTER)
    } else if (cmd == CMD_LEFT) {
        motor.MotorRun(motor.Motors.M1, motor.Dir.CW, MOTOR_FORWARD)
        motor.servo(motor.Servos.S8, SERVO_LEFT)
    } else if (cmd == CMD_RIGHT) {
        motor.MotorRun(motor.Motors.M1, motor.Dir.CW, MOTOR_FORWARD)
        motor.servo(motor.Servos.S8, SERVO_RIGHT)
    } else if (cmd == CMD_LEFT_BACKWARD) {
        motor.MotorRun(motor.Motors.M1, motor.Dir.CCW, MOTOR_BACKWARD)
        motor.servo(motor.Servos.S8, SERVO_LEFT)
    } else if (cmd == CMD_RIGHT_BACKWARD) {
        motor.MotorRun(motor.Motors.M1, motor.Dir.CCW, MOTOR_BACKWARD)
        motor.servo(motor.Servos.S8, SERVO_RIGHT)
    } else if (cmd == CMD_STOP) {
        motor.MotorRun(motor.Motors.M1, motor.Dir.CW, MOTOR_STOP)
        motor.servo(motor.Servos.S8, SERVO_CENTER)
    }
}

// 라디오 수신 핸들러
radio.onReceivedNumber(function (receivedNumber) {
    // 명령 처리 (1-7 사이의 숫자만 처리)
    if (receivedNumber >= 1 && receivedNumber <= 7) {
        // 명령 처리
        processCommand(receivedNumber)
        
        // 응답 전송 (명령 코드 + 10)
        radio.sendNumber(receivedNumber + 10)
    }
})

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