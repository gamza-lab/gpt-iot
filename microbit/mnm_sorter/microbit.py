import serial
import time

class MicroBit:
    def __init__(self, port="COM4", baud_rate=115200):
        self.port = port
        self.baud_rate = baud_rate
    
    def send_command(self, direction: str):
        try:
            with serial.Serial(self.port, self.baud_rate, timeout=1) as ser:
                ser.write((direction + "\n").encode())
                time.sleep(0.5)
        except serial.SerialException:
            print(f"❌ micro:bit 연결 실패 (포트: {self.port})")
