"""
간단한 2단계 이미지 분석 시스템
1. 화살표 방향 감지
2. 액션 결정
3. 목적지 도달 확인
"""

import cv2
import json
import time
from typing import Dict, Any, Optional
import google.generativeai as genai
from dotenv import load_dotenv
import os
import numpy as np

load_dotenv()

# 상수 정의
DEFAULT_STAGE1_MODEL = "gemini-2.5-pro"
DEFAULT_STAGE2_MODEL = "gemini-2.0-flash"
DESTINATION_CHECK_MODEL = "gemini-2.5-flash-lite"

# 이미지 전처리 설정
IMAGE_WIDTH = 640
IMAGE_HEIGHT = 480
JPEG_QUALITY = 85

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
        """이미지 분석기 초기화"""
        self._setup_models()
        self._load_prompts()
    
    def _setup_models(self):
        """모델 초기화"""
        genai.configure(api_key=os.getenv('GOOGLE_API_KEY'))
        
        self.arrow_model = genai.GenerativeModel(DEFAULT_STAGE1_MODEL)
        self.action_model = genai.GenerativeModel(DEFAULT_STAGE2_MODEL)
        self.destination_model = genai.GenerativeModel(DESTINATION_CHECK_MODEL)
    
    def _load_prompts(self):
        """프롬프트 로드"""
        self.arrow_prompt = self._load_prompt_from_file("arrow")
        self.action_prompt = self._load_prompt_from_file("two_stage_action")
        self.destination_prompt = self._load_prompt_from_file("destination")
        
    def _load_prompt_from_file(self, prompt_type: str) -> str:
        """프롬프트 파일 로드"""
        try:
            file_path = f"llm/{prompt_type}_prompt.txt"
            with open(file_path, 'r', encoding='utf-8') as file:
                return file.read().strip()
        except FileNotFoundError:
            raise FileNotFoundError(f"Prompt file not found: {file_path}")
    
    def _prepare_image(self, frame, for_destination_check: bool = False) -> Optional[bytes]:
        """이미지를 Gemini API용으로 준비"""
        try:
            # 목적지 도달 판단용일 때만 전처리 적용
            if for_destination_check:
                processed_frame = self._preprocess_frame_for_api(frame)
            else:
                # 2단계 추론용은 원본 이미지 사용 (정확도 향상)
                processed_frame = frame
            
            # JPEG 인코딩
            encode_params = [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY]
            success, buffer = cv2.imencode(".jpg", processed_frame, encode_params)
            
            if not success:
                return None
                
            return buffer.tobytes()
        except Exception as e:
            return None
    
    def _preprocess_frame_for_api(self, frame: np.ndarray) -> np.ndarray:
        """API 호출을 위한 프레임 전처리"""
        try:
            # 크기 조정
            resized = cv2.resize(frame, (IMAGE_WIDTH, IMAGE_HEIGHT))
            
            # 노이즈 제거
            denoised = cv2.medianBlur(resized, 3)
            
            # 대비 향상
            lab = cv2.cvtColor(denoised, cv2.COLOR_BGR2LAB)
            l, a, b = cv2.split(lab)
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            l = clahe.apply(l)
            enhanced = cv2.merge([l, a, b])
            enhanced = cv2.cvtColor(enhanced, cv2.COLOR_LAB2BGR)
            
            return enhanced
        except Exception as e:
            return frame
    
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
            # 1단계: 화살표 방향 감지
            arrow_direction, arrow_reason = self._detect_arrow_direction(frame)
            
            # 2단계: 액션 결정
            action, action_reason = self._decide_action(frame, user_instruction, arrow_direction)
            
            return {
                "arrow_direction": arrow_direction,
                "action": action,
                "confidence": "high",
                "arrow_reason": arrow_reason,
                "action_reason": action_reason,
                "reason": f"화살표: {arrow_reason} | 액션: {action_reason}"
            }
        except Exception as e:
            return {
                "arrow_direction": "unclear",
                "action": "stop",
                "confidence": "low",
                "reason": f"분석 실패: {e}"
            }
    
    def _detect_arrow_direction(self, frame) -> tuple[str, str]:
        """화살표 방향 감지 (방향, 이유)"""
        try:
            image_data = self._prepare_image(frame)
            if not image_data:
                return "unclear", "이미지 준비 실패"
            
            response = self.arrow_model.generate_content([
                self.arrow_prompt,
                {"mime_type": "image/jpeg", "data": image_data}
            ])
            
            if not response.text:
                return "unclear", "응답 없음"
            
            result = json.loads(self._clean_json_response(response.text))
            return (
                result.get("arrow_direction", "unclear"),
                result.get("reason", "화살표 감지 완료")
            )
        except Exception as e:
            return "unclear", f"감지 실패: {e}"
    
    def _decide_action(self, frame, user_instruction: str, arrow_direction: str) -> tuple[str, str]:
        """액션 결정 (액션, 이유)"""
        try:
            image_data = self._prepare_image(frame)
            if not image_data:
                return "stop", "이미지 준비 실패"
            
            prompt = self.action_prompt.format(
                user_instruction=user_instruction,
                arrow_direction=arrow_direction
            )
            
            response = self.action_model.generate_content([
                prompt,
                {"mime_type": "image/jpeg", "data": image_data}
            ])
            
            if not response.text:
                return "stop", "응답 없음"
            
            result = json.loads(self._clean_json_response(response.text))
            return (
                result.get("action", "stop"),
                result.get("reason", "액션 결정 완료")
            )
        except Exception as e:
            return "stop", f"결정 실패: {e}"
    
    def check_destination_reached(self, previous_frame: Optional[np.ndarray], current_frame: np.ndarray, user_instruction: str) -> Dict[str, Any]:
        """목적지 도달 여부 확인"""
        try:
            image_data = self._prepare_image(current_frame, for_destination_check=True)
            if not image_data:
                return {
                    "destination_reached": False,
                    "confidence": "low",
                    "reason": "이미지 준비 실패"
                }
            
            prompt = self.destination_prompt.format(user_instruction=user_instruction)
            
            response = self.destination_model.generate_content([
                prompt,
                {"mime_type": "image/jpeg", "data": image_data}
            ])
            
            if not response.text:
                return {
                    "destination_reached": False,
                    "confidence": "low",
                    "reason": "응답 없음"
                }
            
            result = json.loads(self._clean_json_response(response.text))
            return result
                
        except Exception as e:
            return {
                "destination_reached": False,
                "confidence": "low",
                "reason": f"분석 실패: {e}"
            }
    
    def get_model_info(self) -> Dict[str, Any]:
        """분석기 정보 반환"""
        return {
            "arrow_model": DEFAULT_STAGE1_MODEL,
            "action_model": DEFAULT_STAGE2_MODEL,
            "destination_model": DESTINATION_CHECK_MODEL,
            "analysis_type": "simple_two_stage_plus_destination"
        }