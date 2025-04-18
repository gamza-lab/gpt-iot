# main.py

import cv2
import numpy as np
import serial
import time
from threading import Thread
import queue

class RCCarController:
    def __init__(self):
        # DroidCam 설정
        self.camera_url = "http://192.168.0.100:4747/video"  # DroidCam URL로 변경 필요
        self.cap = None
        
        # 시리얼 통신 설정
        self.serial_port = "/dev/tty.usbmodem14102"  # 마이크로비트 시리얼 포트로 변경 필요
        self.ser = None
        
        # 명령 큐
        self.command_queue = queue.Queue()
        
    def connect_camera(self):
        """DroidCam 연결"""
        self.cap = cv2.VideoCapture(self.camera_url)
        if not self.cap.isOpened():
            raise Exception("카메라 연결 실패")
        print("카메라 연결 성공")
        
    def connect_serial(self):
        """마이크로비트 시리얼 연결"""
        self.ser = serial.Serial(self.serial_port, 115200, timeout=1)
        time.sleep(2)  # 시리얼 포트 초기화 대기
        print("시리얼 연결 성공")
        
    def process_camera(self):
        """카메라 영상 처리 및 명령 생성"""
        while True:
            ret, frame = self.cap.read()
            if not ret:
                continue
                
            # 여기에 영상 처리 및 명령 생성 로직 추가
            # 예: 차선 인식, 장애물 회피 등
            
            # 테스트용: 화살표 키 입력으로 RC카 제어
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            elif key == ord('w'):  # 전진
                self.command_queue.put("forward")
            elif key == ord('s'):  # 후진
                self.command_queue.put("backward")
            elif key == ord('a'):  # 좌회전
                self.command_queue.put("left")
            elif key == ord('d'):  # 우회전
                self.command_queue.put("right")
                
            cv2.imshow('RC Car Camera', frame)
            
    def send_commands(self):
        """명령을 마이크로비트로 전송"""
        while True:
            try:
                command = self.command_queue.get(timeout=1)
                if self.ser and self.ser.is_open:
                    self.ser.write(f"{command}\n".encode())
                    print(f"명령 전송: {command}")
            except queue.Empty:
                continue
            except Exception as e:
                print(f"명령 전송 오류: {e}")
                
    def run(self):
        """메인 실행 루프"""
        try:
            self.connect_camera()
            self.connect_serial()
            
            # 카메라 처리 스레드 시작
            camera_thread = Thread(target=self.process_camera)
            camera_thread.daemon = True
            camera_thread.start()
            
            # 명령 전송 스레드 시작
            command_thread = Thread(target=self.send_commands)
            command_thread.daemon = True
            command_thread.start()
            
            # 메인 스레드에서 키 입력 대기
            while True:
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
                    
        except Exception as e:
            print(f"오류 발생: {e}")
        finally:
            if self.cap:
                self.cap.release()
            if self.ser:
                self.ser.close()
            cv2.destroyAllWindows()

if __name__ == "__main__":
    controller = RCCarController()
    controller.run()
