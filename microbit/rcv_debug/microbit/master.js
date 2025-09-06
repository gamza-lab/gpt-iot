// 마스터 마이크로비트 - 6방향 RC카 제어 (숫자 명령, 중복 필터링)

// 라디오 설정
radio.setGroup(1);
serial.redirectToUSB();

// 상태 변수
let lastCommandTime = 0;
let lastSentCommand = -1;  // 마지막으로 전송한 명령 (-1: 초기값)

// 시작 표시
basic.showIcon(IconNames.Heart);

// 시리얼 명령 받기 (숫자로)
serial.onDataReceived(serial.delimiters(Delimiters.NewLine), function () {
    let commandStr = serial.readUntil(serial.delimiters(Delimiters.NewLine)).trim();
    
    // 빈 명령 무시
    if (commandStr === "") {
        return;
    }
    
    // 문자열을 숫자로 변환
    let commandNumber = parseInt(commandStr);
    if (!isNaN(commandNumber) && commandNumber >= 0 && commandNumber <= 6) {
        
        // 이전 명령과 같으면 전송하지 않음 (중복 필터링)
        if (commandNumber !== lastSentCommand) {
            // 숫자로 슬레이브에 전송
            radio.sendNumber(commandNumber);
            
            // 마지막 전송 명령 업데이트
            lastSentCommand = commandNumber;
            
            // 상태 업데이트
            lastCommandTime = input.runningTime();
            
            // LED로 명령 표시
            showCommandByNumber(commandNumber);
        }
    }
});

// 숫자에 따른 LED 표시 함수
function showCommandByNumber(num) {
    if (num === 1) {        // forward
        basic.showArrow(ArrowNames.North);
    } else if (num === 2) { // left-forward
        basic.showArrow(ArrowNames.NorthWest);
    } else if (num === 3) { // right-forward
        basic.showArrow(ArrowNames.NorthEast);
    } else if (num === 4) { // backward
        basic.showArrow(ArrowNames.South);
    } else if (num === 5) { // left-backward
        basic.showArrow(ArrowNames.SouthWest);
    } else if (num === 6) { // right-backward
        basic.showArrow(ArrowNames.SouthEast);
    } else if (num === 0) { // stop
        basic.showIcon(IconNames.Square);
    }
}

// 상태 관리
basic.forever(function () {
    let currentTime = input.runningTime();
    
    // 마지막 명령 후 3초가 지나면 대기 상태로 전환
    if (currentTime - lastCommandTime > 3000) {
        basic.showIcon(IconNames.Heart);
        lastSentCommand = -1;  // 대기 상태에서는 명령 초기화
    }
    
    basic.pause(500);
});
