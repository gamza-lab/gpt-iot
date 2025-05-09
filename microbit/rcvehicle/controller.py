# controller.py

import serial
import time
import logging
from pynput import keyboard

# 로깅 설정
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class MicrobitController:
    def __init__(self, serial_port="/dev/tty.usbmodem1202"):
        self.serial_port = serial_port
        self.ser = None
        self.current_key = None
        self.keyboard_listener = None
        self.is_running = True

    def start(self):
        try:
            self.ser = serial.Serial(
                port=self.serial_port,
                baudrate=115200,
                timeout=1
            )
            time.sleep(2)
            logger.info("시리얼 포트 연결 성공")
            return True
        except Exception as e:
            logger.error(f"시리얼 포트 연결 실패: {e}")
            return False
            
    def stop(self):
        self.is_running = False
        if self.ser and self.ser.is_open:
            self.ser.write(b"stop\n")
            logger.info("정지 명령 전송 및 시리얼 포트 종료")
            self.ser.close()
        if self.keyboard_listener:
            self.keyboard_listener.stop()
            
    def send_command(self, command):
        if not self.ser or not self.ser.is_open:
            return
            
        try:
            cmd_str = f"{command}\n"
            self.ser.write(cmd_str.encode())
            logger.debug(f"명령 전송: {command}")
            time.sleep(0.1)
        except Exception as e:
            logger.error(f"명령 전송 실패: {e}")

    def on_press(self, key):
        if not self.is_running:
            return False

        try:
            key_char = key.char
        except AttributeError:
            return

        key_mapping = {
            'w': 'forward',
            's': 'backward',
            'a': 'left',
            'd': 'right',
            'q': 'left-backward',
            'e': 'right-backward'
        }

        if key_char in key_mapping:
            if self.current_key != key_char:
                if self.current_key is not None:
                    logger.info(f"키 {self.current_key}에서 손을 떼었습니다")
                    self.send_command('stop')
                self.current_key = key_char
                logger.info(f"키 {key_char}를 눌렀습니다")
                self.send_command(key_mapping[key_char])

    def on_release(self, key):
        if not self.is_running:
            return False

        try:
            key_char = key.char
        except AttributeError:
            return

        if key_char == 'x':
            logger.info("프로그램 종료 요청")
            self.is_running = False
            return False

        if key_char == self.current_key:
            logger.info(f"키 {key_char}에서 손을 떼었습니다")
            self.send_command('stop')
            self.current_key = None

if __name__ == "__main__":
    controller = MicrobitController()
    if not controller.start():
        exit(1)
    
    logger.info("컨트롤러 시작 (종료하려면 'x' 키를 누르세요)")
    
    try:
        # 키보드 리스너 시작
        with keyboard.Listener(
            on_press=controller.on_press,
            on_release=controller.on_release
        ) as listener:
            controller.keyboard_listener = listener
            listener.join()
    except KeyboardInterrupt:
        logger.info("프로그램 강제 종료")
    finally:
        controller.stop()
        logger.info("프로그램 종료") 