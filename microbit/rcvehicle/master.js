// 명령 전송 및 응답 확인
function sendCommand(command) {
    let retryCount = 0;
    const maxRetries = 3;
    const timeout = 1000; // 1초 타임아웃

    function attemptSend() {
        if (retryCount >= maxRetries) {
            basic.showIcon(IconNames.No);
            return;
        }

        // 명령 전송
        radio.sendString(command);
        retryCount++;

        // 응답 대기
        const startTime = input.runningTime();
        while (input.runningTime() - startTime < timeout) {
            if (receivedAck) {
                receivedAck = false;
                basic.showIcon(IconNames.Yes);
                return;
            }
            basic.pause(100);
        }

        // 타임아웃 발생 시 재시도
        basic.showIcon(IconNames.SmallDiamond);
        basic.pause(500);
        attemptSend();
    }

    attemptSend();
}

// 명령 처리
function processCommand(command: string) {
    if (command == "forward") {
        sendCommand("forward");
        pins.digitalWritePin(DigitalPin.P12, 1);
        pins.digitalWritePin(DigitalPin.P13, 0);
    } else if (command == "backward") {
        sendCommand("backward");
        pins.digitalWritePin(DigitalPin.P12, 0);
        pins.digitalWritePin(DigitalPin.P13, 1);
    } else if (command == "left") {
        sendCommand("left");
        pins.servoWritePin(AnalogPin.P8, 45);
    } else if (command == "right") {
        sendCommand("right");
        pins.servoWritePin(AnalogPin.P8, 135);
    } else if (command == "stop") {
        sendCommand("stop");
        pins.digitalWritePin(DigitalPin.P12, 0);
        pins.digitalWritePin(DigitalPin.P13, 0);
        pins.servoWritePin(AnalogPin.P8, 90);
    }
} 