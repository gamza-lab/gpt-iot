import serial
import time
import os
import json

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# OpenAI API 설정
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
openai_client = OpenAI(api_key=OPENAI_API_KEY)

SYSTEM_PROMPT = """Analyze the following user query and select an appropriate color that matches the description. Output the RGB values of the selected color in JSON format with the keys "r", "g", and "b". Ensure that each of the "r", "g", and "b" values is an integer.

User Query: {user_query}

Output:
{{
  "r": <Red value>,
  "g": <Green value>,
  "b": <Blue value>
}}
"""


def gpt_response(user_query):
    response = openai_client.chat.completions.create(
        model="gpt-4o-mini",
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": SYSTEM_PROMPT.format(user_query=user_query),
            },
        ],
        temperature=0,
    )
    return response.choices[0].message.content


# 아두이노 연결 설정
arduino_port = "/dev/cu.usbmodem21101"  # 아두이노가 연결된 포트
baud_rate = 9600  # 아두이노와 동일한 보드레이트

# 시리얼 포트 초기화
arduino = serial.Serial(arduino_port, baud_rate, timeout=1)
time.sleep(2)  # 아두이노 초기화 대기

try:
    while True:
        # 사용자 입력을 아두이노로 전송
        message = input("Send to Arduino: ").strip()
        if not message:
            continue  # 빈 메시지는 건너뜀
        else:
            response = gpt_response(message)
            json_response = str(json.loads(response))
            json_response = json.dumps(json.loads(response))
            print(response)
            print(json_response)

            arduino.write((json_response + "\n").encode())  # 메시지 전송, 줄바꿈 추가


except KeyboardInterrupt:
    print("프로그램 종료.")
finally:
    arduino.close()  # 시리얼 포트 닫기
