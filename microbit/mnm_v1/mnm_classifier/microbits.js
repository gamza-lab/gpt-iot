// 시리얼 설정 (USB 전용)
serial.redirectToUSB()

// 초기 위치
motor.servo(motor.Servos.S1, 90)

// 명령 수신
serial.onDataReceived(serial.delimiters(Delimiters.NewLine), function () {
    let command = serial.readString().trim()
    serial.writeLine("Received: " + command) // 💡 Python에서 보이게

    moveAction(command)
})

function moveAction(direction: string) {
    if (direction == "left") {
        motor.servo(motor.Servos.S1, 0)
        basic.pause(700)
        motor.servo(motor.Servos.S1, 90)
    } else if (direction == "right") {
        motor.servo(motor.Servos.S1, 180)
        basic.pause(700)
        motor.servo(motor.Servos.S1, 90)
    } else if (direction == "center") {
        motor.servo(motor.Servos.S1, 90)
    } else {
        serial.writeLine("Unknown command: " + direction)
    }
}
