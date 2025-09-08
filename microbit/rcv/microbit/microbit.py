import serial
import os
from dotenv import load_dotenv

class Microbit:
    def __init__(self):
        load_dotenv('config.env')
        self.port = os.getenv("MICROBIT_PORT")
        self.ser = None

    def __enter__(self):
        if not self.port:
            print("❌ MICROBIT_PORT 설정 필요")
            return self
        try:
            self.ser = serial.Serial(self.port, 115200, timeout=1)
            print(f"✅ 연결: {self.port}")
        except Exception as e:
            print(f"❌ 연결 실패: {e}")
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.ser and self.ser.is_open:
            self.ser.close()

    def send_command(self, command):
        if self.ser and self.ser.is_open:
            self.ser.write(f"{command}\n".encode())
            self.ser.flush()
            print(f"📤 {command}")
            return True
        return False