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

# ESP32-CAM의 /stream 및 /motor URL
stream_url = "http://172.30.1.22/stream"
motor_url = "http://172.30.1.22/motor"

# 글로벌 변수
latest_frame = None


async def fetch_frame(session):
    """비동기식으로 /stream 엔드포인트에서 프레임 가져오기."""
    global latest_frame
    byte_data = b""
    try:
        async with session.get(stream_url) as response:
            async for chunk in response.content.iter_chunked(1024):
                byte_data += chunk
                # JPEG 프레임의 끝을 찾음
                a = byte_data.find(b"\xff\xd8")  # JPEG 시작
                b = byte_data.find(b"\xff\xd9")  # JPEG 끝
                if a != -1 and b != -1:
                    jpg = byte_data[a : b + 2]
                    byte_data = byte_data[b + 2 :]
                    frame = cv2.imdecode(
                        np.frombuffer(jpg, dtype=np.uint8), cv2.IMREAD_COLOR
                    )
                    if frame is not None:
                        # 화면에 현재 프레임 표시
                        cv2.imshow("ESP32-CAM Stream", frame)
                        if cv2.waitKey(1) & 0xFF == ord("q"):
                            break

                        # 최신 프레임 저장
                        latest_frame = frame
    except aiohttp.ClientError as e:
        print(f"Error fetching frame: {e}")
    await asyncio.sleep(0.1)  # 재시도 간격


def encode_frame_to_base64(frame):
    """OpenCV 프레임을 Base64 형식으로 인코딩."""
    _, buffer = cv2.imencode(".jpg", frame)
    return base64.b64encode(buffer).decode("utf-8")


def send_frame_to_openai_sync(base64_image):
    """OpenAI API를 사용하여 이미지 분석 (동기 호출)."""
    SYSTEM_PROMPT = """
    You are a computer vision assistant capable of analyzing images and providing detailed responses. Your task is to process images and identify objects within them. Respond only in JSON format.
    """
    USER_PROMPT = """
    Analyze the attached image and determine if there is an apple present.
    If an apple is present, determine whether it is located on the left or right side of the image.
    Respond with "apple_detected": true, "position": "left" or "right".
    If no apple is present, respond with "apple_detected": false.
    """
    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": USER_PROMPT},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}"
                            },
                        },
                    ],
                },
            ],
            temperature=0.0,
        )
        result = json.loads(response.choices[0].message.content)
        apple_detected = result.get("apple_detected", False)
        position = result.get("position", None)
        return apple_detected, position
    except Exception as e:
        print(f"Error communicating with OpenAI API: {e}")
        return False, None


async def analyze_frame(executor):
    """글로벌 변수에서 프레임을 가져와 OpenAI로 분석."""
    global latest_frame
    while True:
        if latest_frame is not None:
            frame = latest_frame
            base64_image = encode_frame_to_base64(frame)
            loop = asyncio.get_event_loop()
            apple_detected, position = await loop.run_in_executor(
                executor, send_frame_to_openai_sync, base64_image
            )

            if apple_detected:
                print(f"Apple detected on the {position}.")
                await send_motor_command(position)
                cv2.putText(
                    frame,
                    f"Apple: {position}",
                    (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1,
                    (0, 255, 0),
                    2,
                )
            else:
                print("No apple detected.")
                cv2.putText(
                    frame,
                    "No Apple",
                    (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1,
                    (0, 0, 255),
                    2,
                )

            # 분석된 프레임 결과를 화면에 표시
            cv2.imshow("Analysis Result", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

        await asyncio.sleep(1)  # 분석 주기


async def send_motor_command(direction):
    """모터 제어 명령을 전송."""
    try:
        async with aiohttp.ClientSession() as session:
            params = {"direction": direction}
            async with session.get(motor_url, params=params) as response:
                if response.status == 200:
                    print(f"Motor moved {direction}.")
                else:
                    print(f"Failed to move motor: {await response.text()}")
    except Exception as e:
        print(f"Error sending motor command: {e}")


async def main():
    """프레임을 가져와 분석."""
    executor = ThreadPoolExecutor()  # OpenAI API 동기 호출을 처리할 실행기

    async with aiohttp.ClientSession() as session:
        # 비동기 반복을 사용해 작업 실행
        tasks = [
            asyncio.create_task(fetch_frame(session)),
            asyncio.create_task(analyze_frame(executor)),
        ]
        await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())
