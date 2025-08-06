/**
 * 마이크로비트 RC카 슬레이브 컨트롤러
 * 
 * 라디오 통신을 통해 마스터로부터 명령을 받아 DC모터와 서보모터 제어
 */
/**
 * DFRobot 모터 모듈 사용
 * 
 * https://github.com/DFRobot/pxt-motor
 */
/**
 * 상태 변수
 */
// 연결 상태 확인
function checkConnection () {
    now = input.runningTime()
    // 마지막 하트비트로부터 3초 이상 경과하면 연결 끊김으로 판단
    if (now - lastHeartbeat > 3000) {
        if (connectionStatus != "disconnected") {
            // 연결 끊김 처리
            connectionStatus = "disconnected"
            // 모터 정지
            motorStop()
            setDirection(SERVO_CENTER)
            // LED에 X 표시
            basic.showIcon(IconNames.No)
        }
    } else {
        if (connectionStatus != "connected") {
            // 재연결 처리
            connectionStatus = "connected"
            sendStatus()
        }
    }
}
// 마스터에 상태 전송
function sendStatus () {
    radio.sendString("STATUS:" + connectionStatus)
}
// DC 모터 속도 제어
// @param {number} speed 모터 속도 (-100 ~ 100, 음수는 역방향)
function setMotorSpeed (speed: number) {
    // DFRobot 모터 모듈 사용
    // M1 포트에 연결된 DC 모터 제어
    if (speed > 0) {
        // 정방향
        motor.MotorRun(motor.Motors.M1, motor.Dir.CW, speed)
    } else if (speed < 0) {
        // 역방향
        motor.MotorRun(motor.Motors.M1, motor.Dir.CCW, Math.abs(speed))
    } else {
        // 정지
        motor.motorStop(motor.Motors.M1)
    }
}
// 초기화 함수
function init () {
    // 라디오 설정
    radio.setGroup(RADIO_GROUP)
    // 최대 전송 출력
    radio.setTransmitPower(7)
    // 모터 중지 (초기화)
    motorStop()
    // 서보모터 중앙 위치
    setDirection(SERVO_CENTER)
    // LED에 하트 표시 (준비 완료)
    basic.showIcon(IconNames.Heart)
    // 연결 상태 초기화
    lastHeartbeat = input.runningTime()
    connectionStatus = "connected"
    // 상태 전송
    sendStatus()
}
// LED에 명령 시각화
// @param {string} command 명령 문자열
function showCommandOnLED (command: string) {
    switch (command) {
        case COMMANDS.FORWARD:
            basic.showArrow(ArrowNames.North);
            break;
        case COMMANDS.BACKWARD:
            basic.showArrow(ArrowNames.South);
            break;
        case COMMANDS.LEFT:
            basic.showArrow(ArrowNames.West);
            break;
        case COMMANDS.RIGHT:
            basic.showArrow(ArrowNames.East);
            break;
        case COMMANDS.LEFT_FORWARD:
            basic.showArrow(ArrowNames.NorthWest);
            break;
        case COMMANDS.RIGHT_FORWARD:
            basic.showArrow(ArrowNames.NorthEast);
            break;
        case COMMANDS.LEFT_BACKWARD:
            basic.showArrow(ArrowNames.SouthWest);
            break;
        case COMMANDS.RIGHT_BACKWARD:
            basic.showArrow(ArrowNames.SouthEast);
            break;
        case COMMANDS.STOP:
            basic.showIcon(IconNames.Square);
            break;
    }
}
// 라디오 수신 이벤트 핸들러
radio.onReceivedString(function (receivedString) {
    // 하트비트 갱신
    lastHeartbeat = input.runningTime()
    // 명령 처리
    processCommand(receivedString)
})
// 명령 처리
// @param {string} command 명령 문자열
function processCommand (command: string) {
    // 명령 업데이트
    lastCommand = command
    // 명령에 따른 LED 표시
    showCommandOnLED(command)
    switch (command) {
        case COMMANDS.FORWARD:
            // 전진
            setDirection(SERVO_CENTER);
            setMotorSpeed(MOTOR_SPEED);
            break;

        case COMMANDS.BACKWARD:
            // 후진
            setDirection(SERVO_CENTER);
            setMotorSpeed(-MOTOR_SPEED);
            break;


        case COMMANDS.LEFT_FORWARD:
            // 좌회전하며 전진
            setDirection(SERVO_LEFT);
            setMotorSpeed(MOTOR_SPEED);
            break;

        case COMMANDS.RIGHT_FORWARD:
            // 우회전하며 전진
            setDirection(SERVO_RIGHT);
            setMotorSpeed(MOTOR_SPEED);
            break;

        case COMMANDS.LEFT_BACKWARD:
            // 좌회전하며 후진
            setDirection(SERVO_LEFT);
            setMotorSpeed(-MOTOR_SPEED);
            break;

        case COMMANDS.RIGHT_BACKWARD:
            // 우회전하며 후진
            setDirection(SERVO_RIGHT);
            setMotorSpeed(-MOTOR_SPEED);
            break;

        case COMMANDS.STOP:
        default:
            // 정지
            setDirection(SERVO_CENTER);
            motorStop();
            break;
    }
// 상태 업데이트
    sendStatus()
}
// 모터 정지
function motorStop () {
    motor.motorStopAll()
}
// 서보모터로 방향 제어
// @param {number} angle 서보모터 각도 (0-180)
function setDirection (angle: number) {
    // DFRobot 모터 모듈의 서보 제어 기능 사용
    // S1 포트에 연결된 서보모터 제어
    motor.servo(motor.Servos.S8, angle)
}
let lastCommand = ""
let lastHeartbeat = 0
let now = 0
let connectionStatus = ""
let RADIO_GROUP = 0
let SERVO_CENTER = 0
// 라디오 그룹 설정
RADIO_GROUP = 7
// 모터 설정
// 모터 속도 (0-100)
let MOTOR_SPEED = 75
// 서보 각도 설정
// 중앙 위치
SERVO_CENTER = 90
// 왼쪽 위치
let SERVO_LEFT = 115
// 오른쪽 위치
let SERVO_RIGHT = 65
const COMMANDS = {
    FORWARD: "forward",
    BACKWARD: "backward",
    LEFT: "left",
    RIGHT: "right",
    STOP: "stop",
    LEFT_FORWARD: "left-forward",
    RIGHT_FORWARD: "right-forward",
    LEFT_BACKWARD: "left-backward",
    RIGHT_BACKWARD: "right-backward"
};
connectionStatus = "connected"
// 초기화
init()
// 메인 루프
basic.forever(function () {
    // 매 100ms마다 연결 상태 확인
    checkConnection()
    basic.pause(100)
})
