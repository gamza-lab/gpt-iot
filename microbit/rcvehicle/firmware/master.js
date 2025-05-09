// 마스터 마이크로비트 코드
basic.showIcon(IconNames.Happy)
radio.setGroup(7)  // slave와 동일한 그룹으로 설정

// 명령 코드 정의 (main.py와 동일하게)
const COMMANDS = {
    'forward': 1,
    'backward': 2,
    'left': 3,
    'right': 4,
    'left-backward': 5,
    'right-backward': 6,
    'stop': 0
}

// 현재 명령 저장
let currentCommand = 0

// 명령 전송 함수
function sendCommand(command) {
    if (command !== currentCommand) {
        radio.sendNumber(command)
        currentCommand = command
        
        // 방향 표시
        if (command === COMMANDS.forward) {
            basic.showArrow(ArrowNames.North)
        } else if (command === COMMANDS.backward) {
            basic.showArrow(ArrowNames.South)
        } else if (command === COMMANDS.left) {
            basic.showArrow(ArrowNames.West)
        } else if (command === COMMANDS.right) {
            basic.showArrow(ArrowNames.East)
        } else if (command === COMMANDS['left-backward']) {
            basic.showArrow(ArrowNames.SouthWest)
        } else if (command === COMMANDS['right-backward']) {
            basic.showArrow(ArrowNames.SouthEast)
        } else if (command === COMMANDS.stop) {
            basic.showIcon(IconNames.Diamond)
        }
    }
}

// 시리얼 통신으로 명령 수신
serial.onDataReceived(serial.delimiters(Delimiters.NewLine), function () {
    let command = serial.readUntil(serial.delimiters(Delimiters.NewLine))
    // 명령 검증
    if (command === 'forward' || 
        command === 'backward' || 
        command === 'left' || 
        command === 'right' || 
        command === 'left-backward' || 
        command === 'right-backward' || 
        command === 'stop') {
        sendCommand(COMMANDS[command])
    }
})

// 입력이 없을 때 정지
basic.forever(function () {
    if (!serial.readUntil(serial.delimiters(Delimiters.NewLine))) {
        sendCommand(COMMANDS.stop)
    }
})

// 디버깅을 위한 하트비트 표시
basic.forever(function() {
    basic.showIcon(IconNames.Heart)
    basic.pause(100)
    basic.clearScreen()
    basic.pause(900)
}) 