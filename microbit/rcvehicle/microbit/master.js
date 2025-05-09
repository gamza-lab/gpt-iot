/**
 * 마이크로비트 RC카 마스터 컨트롤러
 * 
 * 시리얼 통신을 통해 명령을 받고, 라디오 통신을 통해 슬레이브(RC카)에 전달
 */

// 라디오 그룹 설정
const RADIO_GROUP = 7;

// 명령 상수
const COMMANDS = {
    FORWARD: "forward",
    BACKWARD: "backward",
    LEFT: "left",
    RIGHT: "right",
    STOP: "stop",
    LEFT_FORWARD: "left-forward",
    RIGHT_FORWARD: "right-forward",
    LEFT_BACKWARD: "left-backward",
    RIGHT_BACKWARD: "right-backward",
    STATUS: "status",
    TEST: "test"
};

// 상태 변수
let lastCommand = "";
let connectionStatus = "ready";

/**
 * 초기화 함수
 */
function init() {
    // 라디오 설정
    radio.setGroup(RADIO_GROUP);
    radio.setTransmitPower(7); // 최대 전송 출력
    
    // LED 매트릭스에 화살표 표시
    basic.showArrow(ArrowNames.North);
    
    // 상태 초기화
    connectionStatus = "ready";
    lastCommand = "";
    
    // 디버깅 메시지
    serial.writeLine("Master initialized");
}

/**
 * 명령을 슬레이브에 전송
 * @param {string} command 명령 문자열
 */
function sendCommand(command) {
    // 이전 명령과 같으면 무시
    if (command === lastCommand) {
        return;
    }
    
    // 명령 전송
    radio.sendString(command);
    lastCommand = command;
    
    // 명령에 따른 LED 표시
    showCommandOnLED(command);
    
    // 디버깅 메시지
    serial.writeLine("Sent: " + command);
}

/**
 * LED에 명령 시각화
 * @param {string} command 명령 문자열
 */
function showCommandOnLED(command) {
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
        default:
            // 하트비트 표시 (연결 상태)
            basic.showIcon(IconNames.Heart);
            break;
    }
}

/**
 * 시리얼로 받은 명령 처리
 * @param {string} commandStr 명령 문자열
 */
function processCommand(commandStr) {
    // 공백 제거
    const command = commandStr.trim().toLowerCase();
    
    // 명령 처리
    switch (command) {
        case COMMANDS.FORWARD:
        case COMMANDS.BACKWARD:
        case COMMANDS.LEFT:
        case COMMANDS.RIGHT:
        case COMMANDS.STOP:
        case COMMANDS.LEFT_FORWARD:
        case COMMANDS.RIGHT_FORWARD:
        case COMMANDS.LEFT_BACKWARD:
        case COMMANDS.RIGHT_BACKWARD:
            // RC카 제어 명령
            sendCommand(command);
            break;
            
        case COMMANDS.STATUS:
            // 상태 반환
            serial.writeLine(`{"command":"${lastCommand}","status":"${connectionStatus}"}`);
            break;
            
        case COMMANDS.TEST:
            // 연결 테스트
            serial.writeLine("Connection OK");
            break;
            
        default:
            // 알 수 없는 명령
            serial.writeLine("Unknown command: " + command);
            break;
    }
}

/**
 * 라디오에서 수신한 메시지 처리
 * @param {string} receivedString 수신한 문자열
 */
function handleRadioMessage(receivedString) {
    // 슬레이브로부터 상태 업데이트 수신
    if (receivedString.startsWith("STATUS:")) {
        connectionStatus = receivedString.substr(7);
        serial.writeLine("Slave status: " + connectionStatus);
    }
}

// 초기화
init();

// 시리얼 이벤트 핸들러
serial.onDataReceived(serial.delimiters(Delimiters.NewLine), function () {
    const command = serial.readUntil(serial.delimiters(Delimiters.NewLine));
    processCommand(command);
});

// 라디오 수신 이벤트 핸들러
radio.onReceivedString(function (receivedString) {
    handleRadioMessage(receivedString);
});

// 메인 루프
basic.forever(function () {
    // 주기적인 하트비트 전송 (연결 확인)
    if (lastCommand === "") {
        basic.showIcon(IconNames.Heart);
        basic.pause(500);
        basic.clearScreen();
        basic.pause(500);
    }
}); 