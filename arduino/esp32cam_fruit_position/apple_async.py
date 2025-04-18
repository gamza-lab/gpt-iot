import cv2
import numpy as np
import aiohttp
import asyncio
import base64
from openai import OpenAI
from dotenv import load_dotenv
import os
import json
from concurrent.futures import ThreadPoolExecutor

# 환경 변수에서 OpenAI API 키 로드
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
openai_client = OpenAI(api_key=OPENAI_API_KEY)

# ESP32-CAM의 /stream URL
stream_url = "http://172.30.1.44/stream"

# 전역 변수
latest_frame = None
apple_detected_text = "Analyzing..."

async def fetch_frame(session):
    """비동기식으로 /stream 엔드포인트에서 한 프레임 가져오기."""
    byte_data = b""
    try:
        async with session.get(stream_url) as response:
            async for chunk in response.content.iter_chunked(1024):
                byte_data += chunk
                # JPEG 프레임의 끝을 찾음
                a = byte_data.find(b'\xff\xd8')  # JPEG 시작
                b = byte_data.find(b'\xff\xd9')  # JPEG 끝
                if a != -1 and b != -1:
                    jpg = byte_data[a:b + 2]
                    byte_data = byte_data[b + 2:]
                    frame = cv2.imdecode(np.frombuffer(jpg, dtype=np.uint8), cv2.IMREAD_COLOR)
                    return frame
    except aiohttp.ClientError as e:
        print(f"Error fetching frame: {e}")
    return None

def encode_frame_to_base64(frame):
    """OpenCV 프레임을 Base64 형식으로 인코딩."""
    _, buffer = cv2.imencode('.jpg', frame)
    return base64.b64encode(buffer).decode("utf-8")

def send_frame_to_openai_sync(base64_image):
    """OpenAI API를 사용하여 이미지 분석 (동기 호출)."""
    SYSTEM_PROMPT = '''
    You are a computer vision assistant capable of analyzing images and providing detailed responses. Your task is to process images and identify objects within them. Respond only in JSON format.
    '''
    USER_PROMPT = '''
    Analyze the attached image and determine if there is an apple present.
    If an apple is present, respond with "apple_detected": true.
    If no apple is present, respond with "apple_detected": false.
    '''
    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o-mini",
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": [
                    {"type": "text", "text": USER_PROMPT},
                    {"type": "image_url", "image_url": {
                        "url": f"data:image/jpeg;base64,{base64_image}"
                    }}
                ]}
            ],
            temperature=0.0,
        )
        result = json.loads(response.choices[0].message.content)
        apple_detected = result.get("apple_detected", False)
        return apple_detected
    except Exception as e:
        print(f"Error communicating with OpenAI API: {e}")
        return False

async def send_frame_to_openai(base64_image, executor):
    """OpenAI API 호출을 비동기적으로 실행."""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(executor, send_frame_to_openai_sync, base64_image)

async def analyze_frame(executor):
    """주기적으로 프레임을 분석하여 사과 탐지."""
    global latest_frame, apple_detected_text
    while True:
        if latest_frame is not None:
            base64_image = encode_frame_to_base64(latest_frame)
            apple_detected = await send_frame_to_openai(base64_image, executor)
            if apple_detected:
                apple_detected_text = "Apple detected!"
            else:
                apple_detected_text = "No apple detected."
            print(apple_detected_text)
        await asyncio.sleep(1)  # 1초마다 분석

async def main():
    """프레임을 주기적으로 가져와 화면에 표시."""
    global latest_frame
    executor = ThreadPoolExecutor()  # OpenAI API 동기 호출을 처리할 실행기
    async with aiohttp.ClientSession() as session:
        # 비동기로 프레임 분석 작업 시작
        asyncio.create_task(analyze_frame(executor))

        while True:
            frame = await fetch_frame(session)
            if frame is not None:
                latest_frame = frame
                # 프레임에 탐지 결과 텍스트 추가
                cv2.putText(frame, apple_detected_text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                # 화면에 표시
                cv2.imshow("ESP32-CAM Stream", frame)

            # 'q' 키로 종료
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    cv2.destroyAllWindows()

if __name__ == "__main__":
    asyncio.run(main())
