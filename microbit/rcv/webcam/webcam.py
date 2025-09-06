# 웹캠 처리 - 멀티스레딩 버전

import cv2
import threading
import time
import os
from dotenv import load_dotenv

class Webcam:
    def __init__(self, url=None):
        # config.env 파일에서 설정 로드
        if url is None:
            load_dotenv('config.env')
            
            # IP와 포트를 config.env에서 가져오기
            ip = os.getenv("WEBCAM_IP", "192.168.75.19")
            port = os.getenv("WEBCAM_PORT", "4747")
            url = f"http://{ip}:{port}/video"
        
        self.url = url
        self.cap = None
        self.latest_frame = None
        self.is_running = False
        self.thread = None
        self.lock = threading.Lock()

    def connect(self):
        """웹캠 연결"""
        try:
            print(f"🔌 웹캠 연결 시도: {self.url}")
            self.cap = cv2.VideoCapture(self.url)
            
            if self.cap.isOpened():
                print("✅ 웹캠 연결 성공")
                # 백그라운드에서 프레임 읽기 시작
                self.is_running = True
                self.thread = threading.Thread(target=self._reader, daemon=True)
                self.thread.start()
                return True
            else:
                print("❌ 웹캠 연결 실패")
                return False
        except Exception as e:
            print(f"❌ 웹캠 연결 에러: {e}")
            return False

    def _reader(self):
        """백그라운드에서 프레임 읽기"""
        while self.is_running:
            if self.cap and self.cap.isOpened():
                ret, frame = self.cap.read()
                if ret and frame is not None:
                    with self.lock:
                        self.latest_frame = frame
                else:
                    time.sleep(0.1)
            else:
                time.sleep(0.1)

    def get_frame(self):
        """최신 프레임 가져오기"""
        with self.lock:
            return self.latest_frame.copy() if self.latest_frame is not None else None

    def __enter__(self):
        """컨텍스트 매니저 진입"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """컨텍스트 매니저 종료 - 자원 해제"""
        self.release()
    
    def release(self):
        """웹캠 해제"""
        self.is_running = False
        if self.thread:
            self.thread.join()
        if self.cap:
            self.cap.release()
            print("🔌 웹캠 해제됨")