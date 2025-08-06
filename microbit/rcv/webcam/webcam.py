import cv2
import threading
import time
import platform
import os

class Webcam:
    def __init__(self, url="http://192.168.35.159:4747/video"):
        self.url = url
        self.cap = None
        self.latest_frame = None
        self.is_running = False
        self.thread = None
        self.lock = threading.Lock()
        self.reconnect_attempts = 0
        self.max_reconnect_attempts = 5
        self.connection_stable = False
        
        # macOS 특별 설정
        if platform.system() == "Darwin":
            self._setup_macos_camera()

    def _setup_macos_camera(self):
        """macOS에서 카메라 연결 안정성 개선"""
        try:
            # AVFoundation 관련 환경 변수 설정
            os.environ['OPENCV_AVFOUNDATION_SKIP_AUTH'] = '1'
            os.environ['OPENCV_AVFOUNDATION_USE_NATIVE_CAPTURE'] = '1'
            
            # 카메라 백엔드 우선순위 설정
            os.environ['OPENCV_VIDEOIO_PRIORITY_AVFOUNDATION'] = '100'
            os.environ['OPENCV_VIDEOIO_PRIORITY_MSMF'] = '0'
            
            print("✅ macOS 카메라 설정 완료")
        except Exception as e:
            print(f"⚠️ macOS 카메라 설정 중 에러: {e}")

    def connect(self):
        """웹캠 연결 - 안정성 개선"""
        max_attempts = 3
        for attempt in range(max_attempts):
            try:
                print(f"🔌 웹캠 연결 시도 {attempt + 1}/{max_attempts}: {self.url}")
                
                # OpenCV VideoCapture 생성 시 추가 파라미터
                self.cap = cv2.VideoCapture(self.url)
                
                # macOS에서 추가 설정
                if platform.system() == "Darwin":
                    # 버퍼 크기 설정 (지연 감소)
                    self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                    # 프레임 속도 설정
                    self.cap.set(cv2.CAP_PROP_FPS, 15)
                
                # 연결 확인 (여러 번 시도)
                connection_test_attempts = 3
                for test_attempt in range(connection_test_attempts):
                    if self.cap.isOpened():
                        # 테스트 프레임 읽기
                        ret, test_frame = self.cap.read()
                        if ret and test_frame is not None and test_frame.size > 0:
                            print(f"✅ 웹캠 스트림 연결 성공: {self.url}")
                            self.connection_stable = True
                            
                            # 프레임 읽기 스레드 시작
                            self.is_running = True
                            self.thread = threading.Thread(target=self._reader, daemon=True)
                            self.thread.start()
                            
                            return True
                        else:
                            print(f"⚠️ 테스트 프레임 읽기 실패 (시도 {test_attempt + 1}/{connection_test_attempts})")
                            time.sleep(0.5)
                    else:
                        print(f"⚠️ 웹캠 열기 실패 (시도 {test_attempt + 1}/{connection_test_attempts})")
                        time.sleep(0.5)
                
                # 연결 실패 시 정리
                if self.cap:
                    self.cap.release()
                    self.cap = None
                
            except cv2.error as cv_error:
                print(f"❌ OpenCV 에러 (시도 {attempt + 1}): {cv_error}")
            except Exception as e:
                print(f"❌ 웹캠 연결 에러 (시도 {attempt + 1}): {e}")
            
            # 재시도 전 대기
            if attempt < max_attempts - 1:
                print(f"⏳ {2} 초 후 재시도...")
                time.sleep(2)
        
        # 모든 시도 실패
        raise RuntimeError(f"❌ 웹캠 URL '{self.url}'에 {max_attempts}번 연결 시도 실패")

    def _reader(self):
        """내부 스레드에서 계속 프레임을 읽어 최신 프레임만 저장 - 안정성 개선"""
        consecutive_failures = 0
        max_consecutive_failures = 10
        
        while self.is_running:
            try:
                if self.cap and self.cap.isOpened():
                    ret, frame = self.cap.read()
                    if ret and frame is not None and frame.size > 0:
                        with self.lock:
                            self.latest_frame = frame
                        consecutive_failures = 0  # 성공 시 실패 카운터 리셋
                        self.connection_stable = True
                    else:
                        consecutive_failures += 1
                        if consecutive_failures > max_consecutive_failures:
                            print(f"❌ 연속 {max_consecutive_failures}번 프레임 수신 실패, 재연결 시도")
                            self.connection_stable = False
                            if self._attempt_reconnect():
                                consecutive_failures = 0
                            else:
                                print("❌ 재연결 실패, 스레드 종료")
                                break
                        else:
                            print(f"⚠️ 프레임 수신 실패 ({consecutive_failures}/{max_consecutive_failures})")
                            time.sleep(0.1)
                else:
                    print("❌ 카메라가 열려있지 않음, 재연결 시도")
                    if not self._attempt_reconnect():
                        break
                        
            except cv2.error as cv_error:
                print(f"⚠️ OpenCV 프레임 읽기 에러: {cv_error}")
                consecutive_failures += 1
                time.sleep(0.1)
            except Exception as e:
                print(f"⚠️ 프레임 읽기 예외: {e}")
                consecutive_failures += 1
                time.sleep(0.1)
                
            # CPU 사용률 제한
            time.sleep(0.016)  # 약 60fps 제한

    def _attempt_reconnect(self):
        """재연결 시도"""
        if self.reconnect_attempts >= self.max_reconnect_attempts:
            print(f"❌ 최대 재연결 시도 횟수 ({self.max_reconnect_attempts}) 도달")
            return False
            
        self.reconnect_attempts += 1
        print(f"🔄 재연결 시도 {self.reconnect_attempts}/{self.max_reconnect_attempts}")
        
        try:
            # 기존 연결 정리
            if self.cap:
                self.cap.release()
                self.cap = None
            
            time.sleep(1)  # 잠시 대기
            
            # 새로운 연결 시도
            self.cap = cv2.VideoCapture(self.url)
            if self.cap.isOpened():
                ret, test_frame = self.cap.read()
                if ret and test_frame is not None:
                    print(f"✅ 재연결 성공 (시도 {self.reconnect_attempts})")
                    self.connection_stable = True
                    return True
            
            print(f"❌ 재연결 실패 (시도 {self.reconnect_attempts})")
            return False
            
        except Exception as e:
            print(f"❌ 재연결 중 에러: {e}")
            return False

    def get_frame(self):
        """최신 프레임 반환 - 안전성 개선"""
        try:
            with self.lock:
                if self.latest_frame is not None and self.latest_frame.size > 0:
                    return self.latest_frame.copy()  # 안전한 복사본 반환
                else:
                    return None
        except Exception as e:
            print(f"⚠️ 프레임 복사 중 에러: {e}")
            return None

    def is_connected(self):
        """연결 상태 확인"""
        return self.connection_stable and self.cap is not None and self.cap.isOpened()

    def get_connection_info(self):
        """연결 정보 반환"""
        info = {
            "url": self.url,
            "connected": self.is_connected(),
            "stable": self.connection_stable,
            "reconnect_attempts": self.reconnect_attempts,
            "thread_running": self.is_running
        }
        return info

    def release(self):
        """연결 해제 및 스레드 종료 - 안전한 정리"""
        print("🔌 웹캠 연결 해제 시작...")
        
        # 스레드 종료 신호
        self.is_running = False
        self.connection_stable = False
        
        # 스레드 종료 대기 (타임아웃 포함)
        if self.thread is not None and self.thread.is_alive():
            print("⏳ 스레드 종료 대기 중...")
            self.thread.join(timeout=3.0)  # 3초 타임아웃
            if self.thread.is_alive():
                print("⚠️ 스레드 종료 타임아웃")
        
        # 카메라 자원 해제
        try:
            if self.cap:
                self.cap.release()
                self.cap = None
                print("📷 카메라 자원 해제 완료")
        except Exception as e:
            print(f"⚠️ 카메라 해제 중 에러: {e}")
        
        # 프레임 정리
        with self.lock:
            self.latest_frame = None
        
        print("✅ 웹캠 연결 해제 완료")

# 테스트 코드
if __name__ == "__main__":
    webcam = Webcam("http://192.168.35.159:4747/video")
    try:
        webcam.connect()
        while True:
            frame = webcam.get_frame()
            if frame is not None:
                cv2.imshow("Webcam Feed", frame)
            
            if cv2.waitKey(1) == ord('q'):
                break
            time.sleep(0.03) # 메인 루프는 30fps 정도로 표시
    finally:
        webcam.release()
        cv2.destroyAllWindows()
