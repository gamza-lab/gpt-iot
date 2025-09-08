import cv2
import threading
import os
from dotenv import load_dotenv

class Webcam:
    def __init__(self):
        load_dotenv('config.env')
        ip = os.getenv("WEBCAM_IP", "192.168.75.19")
        port = os.getenv("WEBCAM_PORT", "4747")
        self.url = f"http://{ip}:{port}/video"
        self.cap = None
        self.latest_frame = None
        self.is_running = False
        self.thread = None
        self.lock = threading.Lock()

    def __enter__(self):
        try:
            print(f"🔌 웹캠 연결: {self.url}")
            self.cap = cv2.VideoCapture(self.url)
            if self.cap.isOpened():
                print("✅ 웹캠 연결 성공")
                self.is_running = True
                self.thread = threading.Thread(target=self._reader, daemon=True)
                self.thread.start()
            else:
                print("❌ 웹캠 연결 실패")
        except Exception as e:
            print(f"❌ 웹캠 에러: {e}")
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.is_running = False
        if self.thread:
            self.thread.join()
        if self.cap:
            self.cap.release()
            print("🔌 웹캠 해제됨")

    def _reader(self):
        while self.is_running:
            if self.cap and self.cap.isOpened():
                ret, frame = self.cap.read()
                if ret and frame is not None:
                    with self.lock:
                        self.latest_frame = frame

    def get_frame(self):
        with self.lock:
            return self.latest_frame.copy() if self.latest_frame is not None else None