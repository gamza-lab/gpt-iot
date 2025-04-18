import cv2
import base64
import time
import threading
from openai import OpenAI
from dotenv import load_dotenv
import os
import json

# 환경 변수에서 API 키 로드
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
openai_client = OpenAI(api_key=OPENAI_API_KEY)

# ESP32-CAM 스트림 URL
# ESP32 시리얼 모니터로 주소 확인하기
stream_url = "http://192.168.45.206:81/stream"

# OpenCV VideoCapture로 스트림 읽기
cap = cv2.VideoCapture(stream_url)
if not cap.isOpened():
    print("Cannot open the stream. Check the URL and ESP32-CAM settings.")
    exit()

# 프레임 저장 및 분석 관련 변수
last_frame = None
is_processing = False
apple_detected_text = "Analyzing..."

def encode_frame_to_base64(frame):
    """OpenCV 프레임을 Base64 형식으로 인코딩."""
    _, buffer = cv2.imencode('.jpg', frame)
    return base64.b64encode(buffer).decode("utf-8")

def send_frame_to_openai(base64_image):
    """OpenAI API를 사용하여 이미지 분석."""
    SYSTEM_PROMPT = '''
    You are a computer vision assistant capable of analyzing images and providing detailed responses. Your task is to process images and identify objects within them. Respond only in JSON format.
    '''
    
    USER_PROMPT = '''
    Analyze the attached image and determine if there is an apple present. 
    If an apple is present, respond with 'apple_detected': true. 
    If not, respond with 'apple_detected': false. 
    Do not include any other information or fields.
    '''

    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT },
                {"role": "user", "content": [
                    {"type": "text", "text": USER_PROMPT },
                    {"type": "image_url", "image_url": {
                        "url": f"data:image/jpeg;base64,{base64_image}"
                    }}
                ]}
            ],
            temperature=0.0,
        )
        # JSON 응답 파싱
        result = json.loads(response.choices[0].message.content)
        apple_detected = result.get("apple_detected", False)
        return apple_detected
    except Exception as e:
        print(f"Error communicating with OpenAI API: {e}")
        return False, 0.0

def analyze_frame():
    """1초마다 OpenAI API로 프레임 분석."""
    global last_frame, is_processing, apple_detected_text
    while True:
        if last_frame is not None and not is_processing:
            is_processing = True
            base64_image = encode_frame_to_base64(last_frame)
            apple_detected = send_frame_to_openai(base64_image)
            if apple_detected:
                apple_detected_text = f"Apple detected!"
                print(apple_detected_text)
            else:
                apple_detected_text = f"No apple detected."
                print(apple_detected_text)
            is_processing = False
        time.sleep(1)  # 1초마다 분석

# 비동기식 분석 스레드 시작
analyzer_thread = threading.Thread(target=analyze_frame, daemon=True)
analyzer_thread.start()

# 프레임 읽기 및 스트리밍 루프
while True:
    ret, frame = cap.read()  # 프레임 읽기
    if not ret:
        print("Failed to grab frame. Retrying...")
        continue

    # 최신 프레임 저장
    last_frame = frame.copy()

    # 분석 결과를 화면에 표시
    cv2.putText(frame, apple_detected_text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

    # 화면에 프레임 표시
    cv2.imshow("ESP32-CAM Stream", frame)

    # 'q'를 누르면 루프 종료
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

# 리소스 해제
cap.release()
cv2.destroyAllWindows()
