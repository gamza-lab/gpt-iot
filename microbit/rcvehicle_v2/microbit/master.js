// 라디오 그룹 설정
radio.setGroup(7);
radio.setTransmitPower(7); // 최대 출력
serial.redirectToUSB();
basic.pause(100);

// 상태 변수
let lastCommand = "";
let connectionStatus = "ready";

// 명령 전송 함수
function sendCommand(command: string) {
    if (command === lastCommand) return;

    radio.sendString(command);
    lastCommand = command;

    // LED 시각화
    switch (command) {
        case "forward": basic.showArrow(ArrowNames.North); break;
        case "backward": basic.showArrow(ArrowNames.South); break;
        case "left-forward": basic.showArrow(ArrowNames.NorthWest); break;
        case "right-forward": basic.showArrow(ArrowNames.NorthEast); break;
        case "left-backward": basic.showArrow(ArrowNames.SouthWest); break;
        case "right-backward": basic.showArrow(ArrowNames.SouthEast); break;
        case "stop": basic.showIcon(IconNames.Square); break;
        default: basic.showIcon(IconNames.Heart); break;
    }

    basic.pause(50); // 명령 전송 안정성 확보
}

// 시리얼 명령 처리
serial.onDataReceived(serial.delimiters(Delimiters.NewLine), function () {
    const raw = serial.readUntil(serial.delimiters(Delimiters.NewLine));
    const cmd = raw.trim().toLowerCase();

    basic.pause(50);

    if (
        cmd === "forward" || cmd === "backward" ||
        cmd === "left" || cmd === "right" ||
        cmd === "stop" ||
        cmd === "left-forward" || cmd === "right-forward" ||
        cmd === "left-backward" || cmd === "right-backward"
    ) {
        sendCommand(cmd);
    }
});

// 슬레이브 상태 수신
radio.onReceivedString(function (msg: string) {
    if (msg.indexOf("STATUS:") == 0) {
        connectionStatus = msg.substr(7);
    }
});

// 하트비트 (대기 중 시각 피드백)
basic.forever(function () {
    if (lastCommand === "") {
        basic.showIcon(IconNames.Heart);
        basic.pause(500);
        basic.clearScreen();
        basic.pause(500);
    }
});
