import serial
import time
import json
from openai import OpenAI
from dotenv import load_dotenv
import os

# 환경 변수 로드
load_dotenv()

# OpenAI API 설정
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
openai_client = OpenAI(api_key=OPENAI_API_KEY)

# 마이크로비트와 연결된 포트와 보레이트 설정
port = 'COM5'  # 마이크로비트가 연결된 포트 (실제 포트 번호로 변경)
baudrate = 115200  # 마이크로비트와 동일한 보레이트


def gpt_response(user_query):
    SYSTEM_PROMPT = """
    당신은 청기(blue flag)와 백기(white flag) 두 깃발과 관련된 복잡한 한국어 명령을 해석하도록 설계된 시스템입니다. 각 깃발의 상태는 up, mid, 또는 down일 수 있습니다.

    깃발의 상태
    up: 깃발이 올라가 있는 상태.
    mid: 깃발이 중립 상태 (올라가지도, 내려가지도 않음).
    down: 깃발이 내려가 있는 상태.
    명령 해석 규칙
    "올려" 또는 비슷한 표현 → 깃발 상태를 up으로 설정.
    "내려" 또는 비슷한 표현 → 깃발 상태를 down으로 설정.
    "가만히 있어" 또는 비슷한 표현 → 깃발 상태를 mid로 설정.
    "올리지 말고", "내리지 말고" 또는 부정 표현 → 깃발 상태를 변경하지 않음.
    상반된 명령이 함께 포함된 경우 → 마지막 명령에 따라 상태를 결정.
    출력 형식
    각 명령에 따라 다음 JSON 객체를 출력하세요:

    {
        "청기": "<청기 상태>",
        "백기": "<백기 상태>"
    }
    깃발 상태는 항상 "up", "mid", 또는 "down" 중 하나여야 합니다.

    추가적인 설명, 해석, 논리는 포함하지 않고 오직 JSON 객체만 출력하세요.
    """

    response = openai_client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_query}
        ],
        temperature=0.0
    )
    return response.choices[0].message.content


# 시리얼 포트 열기
with serial.Serial(port, baudrate, timeout=1) as microbit:
    time.sleep(2)  # 연결 안정화 대기

    while True:
        # 사용자로부터 메시지 입력 받기
        message = input("Enter a message to send to Micro:bit (type 'exit' to quit): ")

        if message.lower() == 'exit':
            print("Exiting...")
            break

        # gpt_response 결과를 얻음
        json_result = gpt_response(message)
        print(json_result)
        # JSON 결과를 마이크로비트로 전송
        microbit.write((json_result + '\n').encode('utf-8'))

        # 마이크로비트에서 수신된 데이터 확인
        if microbit.in_waiting > 0:
            received = microbit.readline().decode('utf-8').strip()
            print(f"Received from Micro:bit: {received}")
