import cv2

class DroidCamWebReader:
    def __init__(self, url="http://192.168.0.100:4747/video"):
        """
        DroidCam 웹 스트림 리더
        Args:
            url (str): DroidCam 영상 스트림 URL (예: http://192.168.x.x:4747/video)
        """
        self.url = url
        self.cap = None

    def connect(self):
        """
        DroidCam 웹스트림에 연결
        """
        self.cap = cv2.VideoCapture(self.url)
        if not self.cap.isOpened():
            raise RuntimeError(f"❌ 웹캠 URL '{self.url}'에 연결할 수 없습니다.")
        print(f"✅ DroidCam 스트림 연결 성공: {self.url}")

    def read(self):
        """
        프레임 한 장 읽기
        Returns:
            frame (ndarray): OpenCV 이미지 (실패 시 None)
        """
        if self.cap is None:
            raise RuntimeError("연결되지 않았습니다. connect()를 먼저 호출하세요.")

        ret, frame = self.cap.read()
        if not ret:
            print("⚠️ 프레임 수신 실패")
            return None
        return frame

    def release(self):
        """
        연결 해제
        """
        if self.cap:
            self.cap.release()
            print("🔌 연결 해제됨")

# 테스트
if __name__ == "__main__":

    reader = DroidCamWebReader("http://192.168.35.209:4747/video")  # DroidCam IP 주소로 변경
    try:
        reader.connect()
        while True:
            frame = reader.read()
            if frame is not None:
                cv2.imshow("DroidCam Web Feed", frame)
            if cv2.waitKey(1) == ord('q'):
                break
    finally:
        reader.release()
        cv2.destroyAllWindows()
