import requests
import cv2
import numpy as np
import threading
import time

# ESP32-CAM의 /stream URL
stream_url = "http://192.168.45.206/stream"

# 전역 변수
latest_frame = None
running = True  # 프로그램 실행 상태

def fetch_frames():
    """ESP32-CAM에서 프레임을 지속적으로 가져오는 함수."""
    global latest_frame, running
    try:
        response = requests.get(stream_url, stream=True, timeout=5)
        if response.status_code == 200:
            byte_data = b""
            for chunk in response.iter_content(chunk_size=1024):
                if not running:
                    break
                byte_data += chunk
                # JPEG 프레임의 끝을 찾음
                a = byte_data.find(b'\xff\xd8')  # JPEG 시작
                b = byte_data.find(b'\xff\xd9')  # JPEG 끝
                if a != -1 and b != -1:
                    jpg = byte_data[a:b + 2]
                    byte_data = byte_data[b + 2:]
                    frame = cv2.imdecode(np.frombuffer(jpg, dtype=np.uint8), cv2.IMREAD_COLOR)
                    if frame is not None:
                        latest_frame = frame
    except requests.RequestException as e:
        print(f"Error fetching frames: {e}")
    finally:
        running = False  # 스트림 작업 종료

def display_frames():
    """최신 프레임을 화면에 표시."""
    global latest_frame, running
    while running:
        if latest_frame is not None:
            cv2.imshow("ESP32-CAM Stream", latest_frame)
        # 'q' 키로 종료
        if cv2.waitKey(1) & 0xFF == ord('q'):
            running = False
            break
        time.sleep(0.1)  # 화면 표시 간격

    cv2.destroyAllWindows()

# 스레드 실행
fetch_thread = threading.Thread(target=fetch_frames, daemon=True)
fetch_thread.start()

# 메인 스레드에서 화면 표시
display_frames()

# 스레드 종료 대기
fetch_thread.join()
