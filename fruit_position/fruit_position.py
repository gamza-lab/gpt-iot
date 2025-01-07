from openai import OpenAI
from dotenv import load_dotenv
import base64
import serial
import time
import os
import json

load_dotenv()

# OpenAI API 설정
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
openai_client = OpenAI(api_key=OPENAI_API_KEY)


def encode_image(image_path):
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode("utf-8")


SYSTEM_PROMPT = """
Analyze the provided image to identify the animals and determine their positions (left or right) by the **user_query**. Output the results in JSON format as specified below.

**user_query:** {user_query}


**Output Format:**
{{
"position": "left" or "right"
}}
"""


def gpt_response(user_query, image):
    response = openai_client.chat.completions.create(
        model="gpt-4o",
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": user_query},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{image}"},
                    },
                ],
            },
            {
                "role": "system",
                "content": SYSTEM_PROMPT.format(user_query=user_query),
            },
        ],
        temperature=0.0,
    )
    return response.choices[0].message.content


# 아두이노 연결 설정
arduino_port = "/dev/cu.usbmodem21101"  # 아두이노가 연결된 포트
baud_rate = 9600  # 아두이노와 동일한 보드레이트

# 시리얼 포트 초기화
arduino = serial.Serial(arduino_port, baud_rate, timeout=1)
time.sleep(2)  # 아두이노 초기화 대기

try:
    base64_image = encode_image("example.png")
    while True:
        # 사용자 입력을 아두이노로 전송
        message = input("Send to Arduino: ").strip()
        if not message:
            continue  # 빈 메시지는 건너뜀
        else:
            response = gpt_response(message, base64_image)
            json_response = str(json.loads(response))
            json_response = json.dumps(json.loads(response))
            print(response)
            print(json_response)

            arduino.write((json_response + "\n").encode())  # 메시지 전송, 줄바꿈 추가


except KeyboardInterrupt:
    print("프로그램 종료.")
finally:
    arduino.close()  # 시리얼 포트 닫기
