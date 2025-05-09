#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
카메라 관리자 - 웹캠 또는 외부 카메라에서 이미지를 캡처하는 모듈
"""

import cv2
import time
import numpy as np

class CameraManager:
    def __init__(self, camera_id=0, droid_cam_url=None):
        """
        카메라 관리자 초기화
        
        Args:
            camera_id (int): 로컬 카메라 ID (기본값: 0)
            droid_cam_url (str, optional): DroidCam URL (설정 시 우선 사용)
        """
        self.camera_id = camera_id
        self.droid_cam_url = droid_cam_url
        self.cap = None
        self.last_frame = None
        self.connected = False
        
    def connect(self):
        """카메라 연결"""
        try:
            # DroidCam URL이 있으면 우선 사용
            if self.droid_cam_url:
                print(f"DroidCam에 연결 시도: {self.droid_cam_url}")
                self.cap = cv2.VideoCapture(self.droid_cam_url)
            else:
                print(f"로컬 카메라에 연결 시도 (ID: {self.camera_id})")
                self.cap = cv2.VideoCapture(self.camera_id)
                
            # 연결 확인
            if not self.cap.isOpened():
                print("카메라 연결 실패")
                return False
                
            # 테스트 프레임 캡처
            ret, frame = self.cap.read()
            if not ret:
                print("테스트 프레임 캡처 실패")
                self.cap.release()
                self.cap = None
                return False
                
            # 연결 성공
            print("카메라 연결 성공")
            self.connected = True
            self.last_frame = frame
            return True
            
        except Exception as e:
            print(f"카메라 연결 중 오류 발생: {e}")
            if self.cap:
                self.cap.release()
                self.cap = None
            return False
    
    def capture_image(self):
        """
        이미지 캡처
        
        Returns:
            numpy.ndarray: 캡처된 이미지 (BGR 형식)
            None: 캡처 실패 시
        """
        if not self.connected and not self.connect():
            # 연결 실패 시 더미 이미지 반환
            return np.zeros((480, 640, 3), dtype=np.uint8)
            
        try:
            ret, frame = self.cap.read()
            if ret:
                self.last_frame = frame
                return frame
            else:
                print("프레임 캡처 실패")
                # 마지막 프레임이 있으면 반환
                if self.last_frame is not None:
                    return self.last_frame.copy()
                # 없으면 더미 이미지 반환
                return np.zeros((480, 640, 3), dtype=np.uint8)
                
        except Exception as e:
            print(f"이미지 캡처 중 오류 발생: {e}")
            # 연결 재시도
            self.connected = False
            # 더미 이미지 반환
            return np.zeros((480, 640, 3), dtype=np.uint8)
    
    def release(self):
        """카메라 리소스 해제"""
        if self.cap:
            self.cap.release()
            self.cap = None
        self.connected = False
        print("카메라 리소스 해제")

    def display_image(self, frame, window_name="Camera Feed"):
        """
        이미지 표시 (디버깅용)
        
        Args:
            frame (numpy.ndarray): 표시할 이미지
            window_name (str): 창 이름
        """
        cv2.imshow(window_name, frame)
        cv2.waitKey(1)  # 1ms 대기

# 테스트 코드
if __name__ == "__main__":
    # DroidCam URL 예시 (실제 환경에 맞게 수정 필요)
    droid_cam_url = "http://192.168.35.209:4747/video"
    
    # 로컬 카메라 사용 예시
    camera = CameraManager(camera_id=0)
    # DroidCam 사용 예시
    # camera = CameraManager(droid_cam_url=droid_cam_url)
    
    try:
        if camera.connect():
            print("카메라 테스트 시작")
            
            # 10초간 프레임 캡처 및 표시
            start_time = time.time()
            while time.time() - start_time < 10:
                frame = camera.capture_image()
                if frame is not None:
                    camera.display_image(frame)
                    
            print("카메라 테스트 완료")
            
    finally:
        camera.release()
        cv2.destroyAllWindows() 