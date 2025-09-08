"""
간단한 2단계 이미지 분석 시스템
1. 화살표 방향 감지
2. 액션 결정
3. 목적지 도달 확인
"""

import cv2
import json
import time
from typing import Dict, Any, Optional, Callable
import google.generativeai as genai
from dotenv import load_dotenv
import os
import numpy as np

load_dotenv()

# 상수 정의
DEFAULT_STAGE1_MODEL = "gemini-2.5-pro"
DEFAULT_STAGE2_MODEL = "gemini-2.0-flash"
DESTINATION_CHECK_MODEL = "gemini-2.5-flash-lite"


# JSON 응답 정리 패턴
JSON_CLEANUP_PATTERNS = [
    ("```json", ""),
    ("```", ""),
    ("```json\n", ""),
    ("\n```", "")
]

class ImageAnalyzer:
    """
    간단한 2단계 이미지 분석 시스템:
    1. 화살표 방향 감지
    2. 액션 결정
    3. 목적지 도달 확인
    """
    
    def __init__(self):
        """모델 초기화"""
        genai.configure(api_key=os.getenv('GOOGLE_API_KEY'))
        
        self.arrow_model = genai.GenerativeModel(DEFAULT_STAGE1_MODEL)
        self.action_model = genai.GenerativeModel(DEFAULT_STAGE2_MODEL)
        self.destination_model = genai.GenerativeModel(DESTINATION_CHECK_MODEL)
    
        """프롬프트 로드"""
        self.arrow_prompt = self._load_prompt_from_file("arrow")
        self.action_prompt = self._load_prompt_from_file("two_stage_action")
        self.destination_prompt = self._load_prompt_from_file("destination")
        
        """공통 실행 러너 구성"""
        self.arrow_runner = LLMTaskRunner(
            model=self.arrow_model,
            prompt_template=self.arrow_prompt,
            image_preparer=self._prepare_image,
            response_parser=self._clean_json_response,
        )
        self.action_runner = LLMTaskRunner(
            model=self.action_model,
            prompt_template=self.action_prompt,
            image_preparer=self._prepare_image,
            response_parser=self._clean_json_response,
        )
        self.destination_runner = LLMTaskRunner(
            model=self.destination_model,
            prompt_template=self.destination_prompt,
            image_preparer=self._prepare_image,
            response_parser=self._clean_json_response,
        )
        
    def _load_prompt_from_file(self, prompt_type: str) -> str:
        """프롬프트 파일 로드"""
        try:
            file_path = f"llm/{prompt_type}_prompt.txt"
            with open(file_path, 'r', encoding='utf-8') as file:
                return file.read().strip()
        except FileNotFoundError:
            raise FileNotFoundError(f"Prompt file not found: {file_path}")
    
    def _prepare_image(self, frame) -> Optional[bytes]:
        """이미지를 Gemini API용으로 준비 (원본 보존)

        - 크기/색 보정 등 전처리 없이 원본 프레임을 그대로 JPEG 인코딩
        """
        if frame is None:
            return None
        encode_params = [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY]
        success, buffer = cv2.imencode(".jpg", frame, encode_params)
        if not success:
            return None
        return buffer.tobytes()
    
    def _clean_json_response(self, response_text: str) -> str:
        """LLM 응답에서 JSON 추출 및 정리"""
        cleaned_text = response_text.strip()
        
        # Remove markdown code blocks
        for old_pattern, new_pattern in JSON_CLEANUP_PATTERNS:
            cleaned_text = cleaned_text.replace(old_pattern, new_pattern)
        
        # Handle double curly braces
        cleaned_text = cleaned_text.replace("{{", "{").replace("}}", "}")
        
        # Find JSON-like content
        start_idx = cleaned_text.find('{')
        end_idx = cleaned_text.rfind('}')
        
        if start_idx != -1 and end_idx != -1:
            return cleaned_text[start_idx:end_idx + 1].strip()
        
        return cleaned_text.strip()
    
    def analyze_two_stage(self, frame, user_instruction: str) -> Dict[str, Any]:
        """2단계 이미지 분석"""
        try:
            arrow_result = self.arrow_runner.run(frame)
            if not arrow_result:
                return {"arrow_direction": "unclear", "action": "stop", "confidence": "low", "reason": "화살표 감지 실패"}
            arrow_direction = arrow_result.get("arrow_direction", "unclear")
            arrow_reason = arrow_result.get("reason", "화살표 감지 완료")

            action_result = self.action_runner.run(frame, {"user_instruction": user_instruction, "arrow_direction": arrow_direction})
            if not action_result:
                return {"arrow_direction": arrow_direction, "action": "stop", "confidence": "low", "reason": "액션 결정 실패", "arrow_reason": arrow_reason}
            action = action_result.get("action", "stop")
            action_reason = action_result.get("reason", "액션 결정 완료")

            return {
                "arrow_direction": arrow_direction,
                "action": action,
                "confidence": "high",
                "arrow_reason": arrow_reason,
                "action_reason": action_reason,
                "reason": f"화살표: {arrow_reason} | 액션: {action_reason}"
            }
        except Exception as e:
            return {"arrow_direction": "unclear", "action": "stop", "confidence": "low", "reason": f"분석 실패: {e}"}
    
    def check_destination_reached(self, previous_frame: Optional[np.ndarray], current_frame: np.ndarray, user_instruction: str) -> Dict[str, Any]:
        """목적지 도달 여부 확인 (필수 로직만)"""
        result = self.destination_runner.run(current_frame, {"user_instruction": user_instruction})
        if not result:
            return {"destination_reached": False, "confidence": "low", "reason": "이미지 준비 실패"}
        return result
    


class LLMTaskRunner:
    """프롬프트 포맷 → 이미지 인코딩 → LLM 호출 → JSON 파싱까지 담당"""
    def __init__(self, model: Any, prompt_template: str, image_preparer: Callable[[np.ndarray], Optional[bytes]], response_parser: Callable[[str], str]):
        self.model = model
        self.prompt_template = prompt_template
        self.image_preparer = image_preparer
        self.response_parser = response_parser

    def run(self, frame: np.ndarray, prompt_kwargs: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        image_data = self.image_preparer(frame)
        if not image_data:
            return None
        prompt_kwargs = prompt_kwargs or {}
        # kwargs가 실제로 있을 때만 포맷 적용 (JSON 중괄호 오탐 방지)
        if prompt_kwargs:
            try:
                prompt_text = self.prompt_template.format(**prompt_kwargs)
            except Exception:
                return None
        else:
            prompt_text = self.prompt_template

        response = self.model.generate_content([
            prompt_text,
            {"mime_type": "image/jpeg", "data": image_data}
        ])
        if not getattr(response, "text", None):
            return None
        try:
            return json.loads(self.response_parser(response.text))
        except Exception:
            return None