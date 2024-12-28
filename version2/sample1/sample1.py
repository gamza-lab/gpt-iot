import serial
import time

# 아두이노 연결 설정
arduino_port = 'COM3'  # 아두이노가 연결된 포트
baud_rate = 9600       # 아두이노와 동일한 보드레이트

# 시리얼 포트 초기화
arduino = serial.Serial(arduino_port, baud_rate, timeout=1)
time.sleep(2)  # 아두이노 초기화 대기

try:
    while True:
        # 사용자 입력을 아두이노로 전송
        message = input("Send to Arduino: ").strip()
        if not message:
            continue  # 빈 메시지는 건너뜀
        arduino.write((message + '\n').encode())  # 메시지 전송, 줄바꿈 추가

        # 아두이노 응답 읽기
        response = arduino.readline().decode().strip()
        if response:  # 응답이 있다면 출력
            print(f"Arduino Response: {response}")
except KeyboardInterrupt:
    print("프로그램 종료.")
finally:
    arduino.close()  # 시리얼 포트 닫기
