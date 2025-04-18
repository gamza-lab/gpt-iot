import serial
import time

class MicrobitTester:
    def __init__(self, port="/dev/tty.usbmodem1202", baudrate=115200):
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

def print_help():
    """사용 가능한 명령어 출력"""
    print("\n사용 가능한 명령어:")
    print("  w: 전진")
    print("  s: 후진")
    print("  a: 좌회전")
    print("  d: 우회전")
    print("  q: 정지")
    print("  h: 도움말")
    print("  x: 종료")

def main():
    # 마이크로비트 테스터 생성
    tester = MicrobitTester()
    
    # 연결 시도
    if not tester.connect():
        return
        
    print_help()
    
    try:
        while True:
            # 사용자 입력 받기
            command = input("\n명령어 입력 (h: 도움말): ").lower()
            
            # 명령 처리
            if command == 'x':
                break
            elif command == 'h':
                print_help()
            elif command in ['w', 's', 'a', 'd', 'q']:
                # 명령 매핑
                command_map = {
                    'w': 'forward',
                    's': 'backward',
                    'a': 'left',
                    'd': 'right',
                    'q': 'stop'
                }
                tester.send_command(command_map[command])
            else:
                print("잘못된 명령어입니다. 'h'를 입력하여 도움말을 확인하세요.")
                
    except KeyboardInterrupt:
        print("\n프로그램을 종료합니다.")
    finally:
        tester.close()

if __name__ == "__main__":
    main() 