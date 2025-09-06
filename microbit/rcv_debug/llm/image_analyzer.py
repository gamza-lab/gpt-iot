import cv2
import google.generativeai as genai
import os
from dotenv import load_dotenv
from typing import Optional

load_dotenv()


class LLMImageAnalyzer:
    def __init__(self, prompt_type: str = "action", model_name: str = "gemini-2.5-pro"):
        """
        LLM 이미지 분석기 초기화
        
        Args:
            prompt_type: 사용할 프롬프트 타입 ("action" 또는 "arrow")
            model_name: 사용할 Gemini 모델명 (기본값: "gemini-2.5-pro")
        """
        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError("GOOGLE_API_KEY environment variable is required")

        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(model_name)
        self.model_name = model_name

        # 프롬프트 타입 저장
        self.prompt_type = prompt_type
        
        # 프롬프트 파일 로드
        self.system_prompt = self._load_prompt_from_file(prompt_type)

        # 방향 추적을 위한 상태 저장
        self.last_action: Optional[str] = None
        self.movement_history: list[str] = []
        self.estimated_orientation: str = "unclear"

    def _load_prompt_from_file(self, prompt_type: str = "action") -> str:
        """프롬프트 파일에서 시스템 프롬프트 로드"""
        try:
            if prompt_type == "arrow":
                prompt_filename = "arrow_prompt.txt"
            elif prompt_type == "action":
                prompt_filename = "action_prompt.txt"
            else:
                raise ValueError(f"지원하지 않는 프롬프트 타입: {prompt_type}")
            
            prompt_path = os.path.join(os.path.dirname(__file__), prompt_filename)
            with open(prompt_path, "r", encoding="utf-8") as f:
                return f.read().strip()
        except Exception as e:
            raise ValueError(f"프롬프트 파일 로드 실패: {e}")

    def _prepare_image(self, frame) -> Optional[bytes]:
        """이미지를 Gemini API 형식으로 준비"""
        encode_params = [cv2.IMWRITE_JPEG_QUALITY, 95]
        success, buffer = cv2.imencode(".jpg", frame, encode_params)
        
        if not success:
            return None
            
        return buffer.tobytes()

    async def analyze(self, frame, user_instruction: str = None) -> str:
        """이미지 분석 (프롬프트 타입에 따라 화살표 분석 또는 행동 결정)"""
        image_data = self._prepare_image(frame)
        if not image_data:
            if self.prompt_type == "arrow":
                return '{"arrow_found": false, "arrow_direction": "unclear", "confidence": "low", "observation": "Image preparation failed"}'
            else:
                return '{"action": "stop", "reasoning": "Image preparation failed", "arrow_direction": "unclear", "target_relative_direction": "unclear", "confidence": "low"}'

        # 프롬프트 타입에 따른 프롬프트 구성
        if self.prompt_type == "arrow":
            # 화살표 분석용 프롬프트 (user_instruction 불필요)
            final_prompt = self.system_prompt
        else:
            # 액션 결정용 프롬프트 (user_instruction 필요)
            if user_instruction is None:
                raise ValueError("action 프롬프트 타입에는 user_instruction이 필요합니다")
            
            system_prompt = self.system_prompt.format(user_instruction=user_instruction)
            
            # 방향 컨텍스트 추가
            direction_context = ""
            if self.last_action:
                direction_context = f"\n\nPrevious context: Last action was '{self.last_action}'. Use this to help with consistency."

            # 최종 프롬프트 구성
            final_prompt = (
                system_prompt
                + direction_context
                + "\n\nREMEMBER: The red arrow IS the RC car! Arrow tip = car front. If arrow points UP and target is UP, move forward. If arrow points UP and target is DOWN, move backward. Think step-by-step about where the car faces vs where the target is. Return ONLY the JSON object."
            )

        # Gemini API 호출
        content_parts = [
            final_prompt,
            {"mime_type": "image/jpeg", "data": image_data},
        ]

        response = await self.model.generate_content_async(
            content_parts,
            generation_config=genai.GenerationConfig(
                temperature=0.1,
                max_output_tokens=2000,
            ),
        )
        # 응답 처리
        if not response.text:
            if self.prompt_type == "arrow":
                return '{"arrow_found": false, "arrow_direction": "unclear", "confidence": "low", "observation": "Empty response"}'
            else:
                return '{"action": "stop", "reasoning": "Empty response", "arrow_direction": "unclear", "target_relative_direction": "unclear", "confidence": "low"}'
        
        return response.text.strip()

    async def analyze_arrow(self, frame) -> str:
        """화살표만 분석 (편의 메서드)"""
        if self.prompt_type != "arrow":
            raise ValueError("화살표 분석은 arrow 프롬프트 타입에서만 사용 가능합니다")
        return await self.analyze(frame)

    async def analyze_action(self, frame, user_instruction: str) -> str:
        """액션 결정 분석 (편의 메서드)"""
        if self.prompt_type != "action":
            raise ValueError("액션 분석은 action 프롬프트 타입에서만 사용 가능합니다")
        return await self.analyze(frame, user_instruction)

    def get_prompt_info(self) -> dict:
        """현재 프롬프트 정보 반환"""
        return {
            'prompt_type': self.prompt_type,
            'model_name': self.model_name,
            'prompt_length': len(self.system_prompt),
            'prompt_content': self.system_prompt
        }

    def update_movement_history(self, action: str) -> None:
        """이동 히스토리 업데이트"""
        self.last_action = action
        self.movement_history.append(action)

        # 최근 5개 동작만 유지
        if len(self.movement_history) > 5:
            self.movement_history.pop(0)

        # 간단한 방향 추정
        if "forward" in action:
            self.estimated_orientation = "moving_forward"
        elif "backward" in action:
            self.estimated_orientation = "moving_backward"
        elif action == "stop":
            self.estimated_orientation = "stopped"

