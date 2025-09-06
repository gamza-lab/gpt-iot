# steer.py
# RC카 실시간 조종 (숫자 명령)

import serial
import time
import logging
import threading
from microbit.microbit import Microbit
import sys
import os

# 윈도우/리눅스 호환성을 위한 키보드 입력 처리
if os.name == 'nt':  # Windows
    import msvcrt
    class KeyboardController:
        def __init__(self):
            pass
            
        def __enter__(self):
            return self
            
        def __exit__(self, type, value, traceback):
            pass
        
        def getch(self):
            """키 입력을 즉시 받는 함수 (Windows)"""
            if msvcrt.kbhit():
                return msvcrt.getch().decode('utf-8')
            return None
else:  # Linux/Mac
    import termios
    import tty
    import select
    
    class KeyboardController:
        def __init__(self):
            self.old_settings = None
            
        def __enter__(self):
            self.old_settings = termios.tcgetattr(sys.stdin)
            tty.setcbreak(sys.stdin.fileno())
            return self
            
        def __exit__(self, type, value, traceback):
            if self.old_settings:
                termios.tcsetattr(sys.stdin, termios.TCSADRAIN, self.old_settings)
        
        def getch(self):
            """키 입력을 즉시 받는 함수 (Linux/Mac)"""
            if select.select([sys.stdin], [], [], 0) == ([sys.stdin], [], []):
                return sys.stdin.read(1)
            return None

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

def print_help():
    print("\n=== RC카 조종 ===")
    print("W : 전진 (1)")
    print("Q : 좌전진 (2)") 
    print("E : 우전진 (3)")
    print("S : 후진 (4)")
    print("A : 좌후진 (5)")
    print("D : 우후진 (6)")
    print("X : 정지 (0)")
    print("ESC : 종료")
    print("================\n")

def main():
    controller = Microbit()
    
    print("🚗 RC카 컨트롤러 시작")
    
    # 자동 연결
    if not controller.connect():
        print("❌ 연결 실패")
        return
    
    print("✅ 연결 성공")
    print_help()
    
    try:
        with KeyboardController() as kb:
            print("🎮 조종 시작! (ESC로 종료)")
            
            while True:
                key = kb.getch()
                if key:
                    key = key.lower()
                    
                    if key == '\x1b':  # ESC
                        break
                    elif key == 'w':       # 전진
                        controller.send_command("1")
                    elif key == 'q':       # 좌전진
                        controller.send_command("2")
                    elif key == 'e':       # 우전진
                        controller.send_command("3")
                    elif key == 's':       # 후진
                        controller.send_command("4")
                    elif key == 'a':       # 좌후진
                        controller.send_command("5")
                    elif key == 'd':       # 우후진
                        controller.send_command("6")
                    elif key == 'x':       # 정지
                        controller.send_command("0")
                    elif key == 'h':       # 도움말
                        print_help()
                        
                time.sleep(0.01)  # CPU 절약
                
    except KeyboardInterrupt:
        print("\n프로그램 종료")
    finally:
        controller.send_command("0")  # 정지
        controller.disconnect()

if __name__ == "__main__":
    main()
