// 마스터 마이크로비트 코드
basic.showIcon(IconNames.Happy)
radio.setGroup(7)

// 시리얼 통신 설정
serial.setBaudRate(115200)
serial.setRxBufferSize(32)
serial.setTxBufferSize(32)

// 시리얼 통신으로 명령 수신 및 라디오로 전달
basic.forever(function() {
    let command = serial.readLine()
    if (command) {
        command = command.toLowerCase()
        radio.sendString(command)
        showDirection(command)
    }
})

// 방향에 따른 LED 패턴 표시
function showDirection(direction) {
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