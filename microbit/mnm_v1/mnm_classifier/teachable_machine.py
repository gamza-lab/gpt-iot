import cv2
import numpy as np
import tensorflow.lite as tflite
from multiprocessing import Process, Queue, set_start_method
import time

# 🔹 MacOS에서 `spawn` 방식 강제 적용
set_start_method("spawn", force=True)


class TeachableMachineProcess:
    def __init__(
        self,
        teachable_queue,
        response_queue,
        ready_queue,
        model_path="model/model.tflite",
        label_path="model/labels.txt",
    ):
        """Teachable Machine 프로세스 초기화"""
        self.teachable_queue = teachable_queue
        self.response_queue = response_queue
        self.ready_queue = ready_queue  # 🔹 준비 완료 신호를 보내는 Queue
        self.model_path = model_path
        self.label_path = label_path
        self.process = Process(
            target=self.run, daemon=True
        )  # 🔹 daemon=True로 설정하여 자동 종료

    def start(self):
        """서브프로세스를 시작"""
        print("🟡 Teachable Machine 프로세스 시작")
        self.process.start()

    def stop(self):
        """서브프로세스를 종료"""
        print("🛑 Teachable Machine 프로세스 종료 요청")
        self.teachable_queue.put("STOP")
        self.process.join()
        print("✅ Teachable Machine 프로세스 종료 완료")

    def run(self):
        """Teachable Machine 모델을 실행하는 프로세스"""
        print("🟡 Teachable Machine 모델 로드 중...")
        interpreter = tflite.Interpreter(model_path=self.model_path)
        interpreter.allocate_tensors()  # 모델 할당 완료
        print("✅ Teachable Machine 준비 완료!")

        input_details = interpreter.get_input_details()
        output_details = interpreter.get_output_details()

        # 레이블 로드
        class_names = {}
        with open(self.label_path, "r") as f:
            for line in f.readlines():
                index, name = line.strip().split(" ")
                class_names[int(index)] = name

        # 웹캠 연결
        camera = cv2.VideoCapture(0)

        if not camera.isOpened():
            print("❌ 카메라를 열 수 없습니다. MacOS의 경우 카메라 접근 권한을 확인하세요.")
            return

        # 🔹 준비 완료 신호 보내기
        self.ready_queue.put("READY")

        print("📷 웹캠 준비 완료, 예측 대기 중...")
        while True:
            try:
                if not self.teachable_queue.empty():
                    command = self.teachable_queue.get()

                    if command == "STOP":
                        break  # 프로세스 종료

                    elif command == "predict":
                        print("🔍 Teachable Machine 예측 중...")

                        ret, frame = camera.read()
                        if not ret:
                            print("❌ 카메라에서 프레임을 가져올 수 없습니다.")
                            continue

                        # 🔹 캡처한 화면을 OpenCV 창에 표시
                        cv2.imshow("Teachable Machine - Webcam", frame)

                        # 🔹 모델 입력 크기로 변환
                        img = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                        img = cv2.resize(img, (224, 224))
                        img = img.astype("float32") / 255.0
                        img = np.expand_dims(img, axis=0)

                        # 🔹 모델 실행
                        interpreter.set_tensor(input_details[0]["index"], img)
                        interpreter.invoke()
                        predictions = interpreter.get_tensor(
                            output_details[0]["index"]
                        )[0]

                        predicted_class = np.argmax(predictions)
                        confidence = predictions[predicted_class]

                        result = {
                            "label": class_names.get(predicted_class, "Unknown"),
                            "confidence": confidence,
                        }
                        print(f"🟢 예측 결과: {result}")  # 디버깅용 출력

                        # 🔹 결과를 response_queue에 넣어 command.py가 받을 수 있도록 함
                        self.response_queue.put(result)

                        # 🔹 OpenCV 창이 바로 닫히지 않도록 유지
                        if cv2.waitKey(1) & 0xFF == ord("q"):
                            break

                time.sleep(0.1)  # CPU 부하 방지

            except Exception as e:
                print(f"❌ 예측 중 오류 발생: {e}")

        camera.release()
        cv2.destroyAllWindows()
