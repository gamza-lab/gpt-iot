# GUI 처리 모듈
# OpenCV를 사용한 프레임 표시 및 이벤트 처리

import cv2
import queue

class GUI:
    def __init__(self, window_name="RC Car Vision", queue_size=5):
        self.window_name = window_name
        self.frame_queue = queue.Queue(maxsize=queue_size)
        self.is_running = False
    
    def create_window(self):
        """GUI 창 생성"""
        cv2.namedWindow(self.window_name, cv2.WINDOW_AUTOSIZE)
        self.is_running = True
    
    def draw_overlay(self, frame, action, arrow_direction=None):
        """프레임에 간단한 정보 표시"""
        if frame is None:
            return None
        
        try:
            overlay_frame = frame.copy()
            height, width = overlay_frame.shape[:2]
            
            # 반투명 배경
            cv2.rectangle(overlay_frame, (10, 10), (width-10, 60), (0, 0, 0), -1)
            cv2.rectangle(overlay_frame, (10, 10), (width-10, 60), (0, 255, 0), 2)
            
            # 액션 표시
            action_text = f"Action: {action.upper()}"
            cv2.putText(overlay_frame, action_text, (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            
            # 화살표 방향 표시 (있는 경우)
            if arrow_direction:
                arrow_text = f"Arrow: {arrow_direction.upper()}"
                cv2.putText(overlay_frame, arrow_text, (20, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            
            return overlay_frame
        except:
            return frame
    
    def add_frame(self, frame):
        """프레임을 큐에 추가"""
        try:
            self.frame_queue.put_nowait(frame)
        except queue.Full:
            # 큐가 가득 찬 경우 가장 오래된 프레임 제거 후 추가
            try:
                self.frame_queue.get_nowait()
                self.frame_queue.put_nowait(frame)
            except queue.Empty:
                pass
    
    def process_events(self):
        """GUI 이벤트 처리"""
        try:
            # 큐에서 프레임 가져오기
            try:
                frame = self.frame_queue.get_nowait()
                cv2.imshow(self.window_name, frame)
            except queue.Empty:
                pass

            # 키 입력 처리
            key = cv2.waitKey(1) & 0xFF
            if key == 27:  # ESC 키
                return False

            return True
        except Exception as e:
            print(f"⚠️ GUI 처리 에러: {e}")
            return False
    
    def destroy(self):
        """GUI 창 해제"""
        self.is_running = False
        cv2.destroyAllWindows()
