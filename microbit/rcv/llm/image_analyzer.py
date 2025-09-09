"""
간단한 2단계 이미지 분석 시스템
1. 화살표 방향 감지
2. 액션 결정
3. 목적지 도달 확인
"""

import cv2
import json
import time
import google.generativeai as genai
from dotenv import load_dotenv
import os
import numpy as np

load_dotenv()



# JSON 응답 정리 패턴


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
        
        self.arrow_model = genai.GenerativeModel("gemini-2.5-pro")
        self.action_model = genai.GenerativeModel("gemini-2.0-flash")
        self.destination_model = genai.GenerativeModel("gemini-2.5-flash-lite")
    
        """프롬프트 로드"""
        self.arrow_prompt = self._load_prompt_from_file("arrow")
        self.action_prompt = self._load_prompt_from_file("two_stage_action")
        self.destination_prompt = self._load_prompt_from_file("destination")
        
        """공통 실행 러너 구성"""
        self.arrow_runner = LLMTaskRunner(self.arrow_model, self.arrow_prompt)
        self.action_runner = LLMTaskRunner(self.action_model, self.action_prompt)
        self.destination_runner = LLMTaskRunner(self.destination_model, self.destination_prompt)
        
    def _load_prompt_from_file(self, prompt_type):
        """프롬프트 파일 로드"""
        try:
            file_path = f"llm/{prompt_type}_prompt.txt"
            with open(file_path, 'r', encoding='utf-8') as file:
                return file.read().strip()
        except FileNotFoundError:
            raise FileNotFoundError(f"Prompt file not found: {file_path}")
    
    
    
    def analyze_two_stage(self, frame, user_instruction):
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
    
    def check_destination_reached(self, previous_frame, current_frame, user_instruction):
        """목적지 도달 여부 확인 (필수 로직만)"""
        result = self.destination_runner.run(current_frame, {"user_instruction": user_instruction})
        if not result:
            return {"destination_reached": False, "confidence": "low", "reason": "이미지 준비 실패"}
        return result
    


class LLMTaskRunner:
    """프롬프트 포맷 → 이미지 인코딩 → LLM 호출 → JSON 파싱까지 담당"""
    def __init__(self, model, prompt_template):
        self.model = model
        self.prompt_template = prompt_template

    def run(self, frame, prompt_kwargs=None):
        # 이미지 준비
        if frame is None:
            return None
        encode_params = [cv2.IMWRITE_JPEG_QUALITY, 85]
        success, buffer = cv2.imencode(".jpg", frame, encode_params)
        if not success:
            return None
        image_data = buffer.tobytes()
        
        # 프롬프트 준비
        prompt_kwargs = prompt_kwargs or {}
        if prompt_kwargs:
            try:
                prompt_text = self.prompt_template.format(**prompt_kwargs)
            except Exception:
                return None
        else:
            prompt_text = self.prompt_template

        # LLM 호출
        response = self.model.generate_content([
            prompt_text,
            {"mime_type": "image/jpeg", "data": image_data}
        ])
        if not getattr(response, "text", None):
            return None
            
        # JSON 파싱
        try:
            cleaned_text = response.text.strip()
            # 마크다운 코드 블록 제거
            for pattern in ["```json", "```", "```json\n", "\n```"]:
                cleaned_text = cleaned_text.replace(pattern, "")
            # 중괄호 정리
            cleaned_text = cleaned_text.replace("{{", "{").replace("}}", "}")
            # JSON 추출
            start_idx = cleaned_text.find('{')
            end_idx = cleaned_text.rfind('}')
            if start_idx != -1 and end_idx != -1:
                json_text = cleaned_text[start_idx:end_idx + 1].strip()
            else:
                json_text = cleaned_text.strip()
            return json.loads(json_text)
        except Exception:
            return None