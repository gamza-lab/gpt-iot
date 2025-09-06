# RC카 마이크로비트 제어 - 교육용 간단 버전

import serial
import time
import os
from dotenv import load_dotenv

class Microbit:
    def __init__(self):
        self.ser = None
        self.port = None
        # config.env에서 시리얼 포트 설정 로드
        load_dotenv('config.env')
        self.config_port = os.getenv("MICROBIT_PORT", None)

    def connect(self):
        """마이크로비트에 연결"""
        # config.env에서 지정된 포트 사용
        if not self.config_port:
            print("❌ config.env에서 MICROBIT_PORT를 설정해주세요")
            return False
        
        print(f"🔌 지정된 포트 사용: {self.config_port}")
        microbit_port = self.config_port
        
        try:
            # 시리얼 연결
            self.ser = serial.Serial(
                port=microbit_port,
                baudrate=115200,
                timeout=1
            )
            time.sleep(2)  # 연결 안정화
            self.port = microbit_port
            print(f"✅ 마이크로비트 연결 성공: {microbit_port}")
            return True
        except Exception as e:
            print(f"❌ 연결 실패: {e}")
            return False

    def __enter__(self):
        """컨텍스트 매니저 진입"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """컨텍스트 매니저 종료 - 자원 해제"""
        self.disconnect()
    
    def disconnect(self):
        """연결 해제"""
        if self.ser and self.ser.is_open:
            self.ser.close()
            print("🔌 연결 해제됨")

    def send_command(self, command):
        """명령 전송"""
        if not (self.ser and self.ser.is_open):
            print("❌ 연결되지 않음")
            return False
        
        try:
            # 명령 전송
            cmd = f"{command}\n"
            self.ser.write(cmd.encode())
            self.ser.flush()
            print(f"📤 명령 전송: {command}")
            return True
        except Exception as e:
            print(f"❌ 전송 실패: {e}")
            return False