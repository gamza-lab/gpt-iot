import serial
import time

class MicrobitController:
    def __init__(self, port="/dev/tty.usbmodem14102", baudrate=115200):
        self.port = port
        self.baudrate = baudrate
        self.ser = None
        
    def connect(self):
        """마이크로비트와 시리얼 연결"""
        try:
            self.ser = serial.Serial(self.port, self.baudrate, timeout=1)
            time.sleep(2)  # 시리얼 포트 초기화 대기
            print("마이크로비트 연결 성공")
            return True
        except Exception as e:
            print(f"마이크로비트 연결 실패: {e}")
            return False
            
    def send_command(self, command):
        """마이크로비트로 명령 전송"""
        if self.ser and self.ser.is_open:
            try:
                self.ser.write(f"{command}\n".encode())
                print(f"명령 전송: {command}")
                return True
            except Exception as e:
                print(f"명령 전송 실패: {e}")
                return False
        return False
        
    def close(self):
        """시리얼 연결 종료"""
        if self.ser and self.ser.is_open:
            self.ser.close()
            print("마이크로비트 연결 종료")

# 전역 인스턴스 생성
microbit = MicrobitController()

def send_to_microbit(command):
    """마이크로비트로 명령을 전송하는 함수"""
    return microbit.send_command(command)

# 화면에 빨간색이나 노란색, 주황색이 있으면 왼쪽으로 옮겨주고, 파란색이나 초록색이 있으면 오른쪽으로 옮겨줘. 만약 아무것도 없거나 갈색이면 작동을 멈춰줘. 계속 반복해줘.
