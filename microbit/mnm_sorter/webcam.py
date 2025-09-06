# webcam.py

import cv2
import threading
import time

class WebCam:
    def __init__(self):
        self.camera = None
        self.current_frame = None
        self.camera_running = False
        self.initialize()
        self.start_preview()
    
    def initialize(self):
        print("📸 카메라 초기화 중...")
        self.camera = cv2.VideoCapture(0)
        
        if not self.camera.isOpened():
            print("❌ 카메라 연결 실패")
            return False
        
        print("✅ 카메라 준비 완료")
        return True
    
    def _camera_thread(self):
        while self.camera_running:
            ret, frame = self.camera.read()
            if not ret:
                continue
                
            self.current_frame = frame.copy()
            cv2.putText(frame, "Camera Running", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            cv2.imshow("M&M Camera", frame)
            
            if cv2.waitKey(1) & 0xFF == 27:  # ESC
                self.camera_running = False
                break
                
        cv2.destroyAllWindows()
    
    def start_preview(self):
        self.camera_running = True
        print("📹 카메라 화면 시작")
        
        thread = threading.Thread(target=self._camera_thread, daemon=True)
        thread.start()
        time.sleep(0.5)
    
    def capture_frame(self):
        if self.current_frame is None:
            return None
        print("📸 현재 화면 캡처!")
        return self.current_frame.copy()
    
    def stop(self):
        print("📷 카메라 자원 해제 중...")
        self.camera_running = False
        time.sleep(0.3)
        if self.camera:
            self.camera.release()
        cv2.destroyAllWindows()
