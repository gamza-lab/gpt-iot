from openai import OpenAI
from dotenv import load_dotenv
import os

SYSTEM_PROMPT = """
다음의 자연어 명령을 Python 코드로 변환하여 **JSON 형태**로만 출력하세요.

필수 조건:
- JSON 외의 어떤 추가적인 설명도 하지 말고, 반드시 JSON 형태만 반환해야 합니다.
- 코드가 포함된 JSON만 반환하며, 다른 텍스트를 절대로 추가하지 마세요.
- 코드는 반드시 user_code()라는 함수로 정의하세요.

사용 가능한 함수:
- get_color(): 현재 물체 색상을 반환 (예: "yellow", "green")
- printp(value): value를 출력함
- move(direction): direction은 "left" 또는 "right"이며 분류기를 이동함
- stop(): 현재 진행을 즉시 중단함

응답 JSON 형식:
{
    "code": "def user_code():\\n    # Python 코드"
}

예시 입력:
"현재 초록색이면 오른쪽으로 옮겨줘."

예시 출력:
{
    "code": "def user_code():\\n    if get_color() == 'green':\\n        move('right')"
}

위의 형식을 정확히 따르세요. 다른 설명을 절대로 포함하지 마세요.
"""


class LLM:
    def __init__(self):
        load_dotenv()
        OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
        self.openai_client = OpenAI(api_key=OPENAI_API_KEY)

    def gpt_response(self, USER_PROMPT):
        response = self.openai_client.chat.completions.create(
            model="gpt-4o-mini",
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": USER_PROMPT},
            ],
            temperature=0,
        )
        return response.choices[0].message.content
