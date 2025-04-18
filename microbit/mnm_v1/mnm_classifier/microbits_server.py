import serial

microbit_port = "/dev/tty.usbmodem1102"  # Mac에서 Microbit 포트 설정
ser = serial.Serial(microbit_port, 115200, timeout=1)

while True:
    user_input = input("Enter command (left/right/stop/exit): ").strip().lower()

    if user_input in ["left", "right", "center"]:
        ser.write((user_input + "\n").encode())  # 명령 전송
        print(f"Sent: {user_input}")

        # Microbit의 응답 수신
        response = ser.readline().decode(errors="ignore").strip()
        if response:
            print(f"Microbit: {response}")

    elif user_input == "exit":
        print("Exiting...")
        break

ser.close()  # 포트 닫기

# 화면에 빨간색이나 노란색, 주황색이 있으면 왼쪽으로 옮겨주고, 파란색이나 초록색이 있으면 오른쪽으로 옮겨줘. 만약 아무것도 없거나 갈색이면 작동을 멈춰줘. 계속 반복해줘.
