import base64
from langchain_openai import ChatOpenAI  # 최신 OpenAI 지원
from langchain.schema import HumanMessage, SystemMessage
from dotenv import load_dotenv
import os

load_dotenv()
SYSTEM_PROMPT = """
너는 이미지 분석을 통해 RC카의 행동을 결정하는 인공지능이야.

사용자의 명령은 다음과 같아:

\"{user_instruction}\"

이 명령을 바탕으로 이미지를 해석해 아래 형식의 JSON으로 응답해야 해:

{{
  "action": "forward" | "backward" | "stop" | "left-forward" | "right-forward" | "left-backward" | "right-backward",
  "reason": "왜 그렇게 행동해야 하는지 간단한 이유"
}}

**반드시 다음 규칙을 따라야 해:**

1. 화면 전체가 어둡거나 흐려져 사물을 식별할 수 없는 경우에는 장애물로 간주하고 "backward"를 반환해.
2. 사용자의 지시에 포함된 객체(예: 노트북, 사과 등)가 보이면, 그에 따라 적절한 행동을 선택해.
3. 정면에 벽이나 장애물이 보이면 "left-forward" 또는 "right-forward"를 사용해 비껴가. 무작위로 선택해도 좋아.
4. 사용자가 지시한 조건이 없거나, 특별한 행동이 필요 없다면 "forward"를 사용해.
5. 상황이 애매하거나 해석이 어려우면 "stop"을 선택해.
6. 같은 이미지를 입력받았을 때 항상 동일한 JSON을 반환하도록 해.

**절대로 JSON 외의 어떤 텍스트도 출력하지 마.**
"""




class LLMImageAnalyzer:
    def __init__(self, model="gpt-4o"):
        
        self.llm = ChatOpenAI(
            model=model,
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            max_completion_tokens=512
        )
        self.base_prompt_template = SYSTEM_PROMPT


    def encode_image(self, frame) -> str:
        import cv2
        resized = cv2.resize(frame, (256, 256))  # 정사각형 해상도로 축소
        _, buffer = cv2.imencode('.jpg', resized, [int(cv2.IMWRITE_JPEG_QUALITY), 60])
        return base64.b64encode(buffer).decode('utf-8')


    async def analyze(self, frame, prompt: str) -> str:
        """
        프레임과 프롬프트를 GPT에 비동기로 전달하여 분석 결과 반환
        """
        b64 = self.encode_image(frame)
        system_prompt = SYSTEM_PROMPT.format(user_instruction=prompt)
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=[
                {"type": "text", "text": "이미지를 분석해줘"},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}
            ])
        ]
        response = await self.llm.ainvoke(messages)
        return response.content
