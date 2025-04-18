# 시리얼 설정 (USB 전용)
serial.redirect_to_usb()
# 초기 위치
motor.servo(motor.Servos.S1, 90)
# 명령 수신

def on_data_received():
    command = serial.read_string().trim()
    serial.write_line("Received: " + command)
    # 💡 Python에서 보이게
    moveAction(command)
serial.on_data_received(serial.delimiters(Delimiters.NEW_LINE), on_data_received)

def moveAction(direction: str):
    if direction == "left":
        motor.servo(motor.Servos.S1, 0)
        basic.pause(700)
        motor.servo(motor.Servos.S1, 90)
    elif direction == "right":
        motor.servo(motor.Servos.S1, 180)
        basic.pause(700)
        motor.servo(motor.Servos.S1, 90)
    elif direction == "center":
        motor.servo(motor.Servos.S1, 90)
    else:
        serial.write_line("Unknown command: " + direction)

def on_data_received2():
    command2 = serial.read_string().trim()
    serial.write_line("Received: " + command2)
    # Python에게 응답 보내기
    moveAction(command2)
serial.on_data_received(serial.delimiters(Delimiters.NEW_LINE), on_data_received2)
