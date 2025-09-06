# image_analyzer.py

import base64
import json
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
import cv2

SYSTEM_PROMPT_TEMPLATE = """
이미지를 분석하여 M&M의 색상을 파악하고, 사용자 명령에 따라 적절한 액션을 결정하세요.

가능한 색상: red, green, yellow, blue, orange, brown, unknown
가능한 액션: move_left, move_right, stop

사용자 명령: "{user_command}"

JSON 형식으로 응답하세요:
{{"color": "감지된색상", "action": "수행할액션", "reason": "이유한문장"}}
"""

class ImageAnalyzer:
    # 시스템 프롬프트 템플릿
    
    
    def __init__(self, model="gpt-4o"):
        load_dotenv()
        self.llm = ChatOpenAI(
            model=model, 
            temperature=0,
            model_kwargs={"response_format": {"type": "json_object"}}
        )
    
    def analyze_frame(self, frame, user_command: str):
        """캡처된 프레임을 AI로 분석"""
        # 이미지를 base64로 변환
        _, buffer = cv2.imencode('.jpg', frame)
        image_b64 = base64.b64encode(buffer).decode('utf-8')
        
        messages = [
            HumanMessage(
                content=[
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"},
                    },
                    {
                        "type": "text",
                        "text": self.SYSTEM_PROMPT_TEMPLATE.format(user_command=user_command),
                    },
                ]
            )
        ]
        
        print("생각중...")
        response = self.llm.invoke(messages)
        result = json.loads(response.content.strip())
        return result
