"""
Two-Stage Image Analysis for RC Car Control
Stage 1: Arrow Direction Detection (gemini-2.5-pro)
Stage 2: Action Decision based on Arrow Direction (gemini-2.0-flash)
+ Separate Destination Check (gemini-2.5-pro)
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

class TwoStageAnalyzer:
    """
    2단계 추론 시스템 + 별도 목적지 도달 판단:
    1. Arrow 프롬프트로 화살표 방향 추론 (gemini-2.5-pro)
    2. 추론된 화살표 방향을 바탕으로 액션 결정 (gemini-2.0-flash)
    + 별도: 목적지 도달 여부 판단 (gemini-2.5-pro, 2000 토큰)
    """
    
    def __init__(self, stage1_model: str = "gemini-2.5-pro", stage2_model: str = "gemini-2.0-flash"):
        """
        Initialize the two-stage analyzer + destination checker
        
        Args:
            stage1_model: Gemini model for stage 1 (arrow detection)
            stage2_model: Gemini model for stage 2 (action decision)
        """
        genai.configure(api_key=os.getenv('GOOGLE_API_KEY'))
        self.stage1_model_name = stage1_model
        self.stage2_model_name = stage2_model
        self.destination_check_model_name = "gemini-2.5-flash-lite"  # 목적지 도달 판단은 2.5-flash-lite 사용
        
        self.stage1_model = genai.GenerativeModel(stage1_model)  # Arrow detection
        self.stage2_model = genai.GenerativeModel(stage2_model)  # Action decision
        self.destination_check_model = genai.GenerativeModel("gemini-2.5-flash-lite")  # Destination check
        
        # Load prompts
        self.arrow_prompt = self._load_prompt_from_file("arrow")
        self.action_prompt = self._load_prompt_from_file("two_stage_action")
        
    def _load_prompt_from_file(self, prompt_type: str) -> str:
        """Load prompt from text file"""
        try:
            file_path = f"llm/{prompt_type}_prompt.txt"
            with open(file_path, 'r', encoding='utf-8') as file:
                return file.read().strip()
        except FileNotFoundError:
            raise FileNotFoundError(f"Prompt file not found: {file_path}")
    
    def _prepare_image(self, frame, for_destination_check: bool = False) -> Optional[bytes]:
        """Prepare image for Gemini API"""
        try:
            # 목적지 도달 판단용일 때만 전처리 적용
            if for_destination_check:
                processed_frame = self._preprocess_frame_for_api(frame)
            else:
                # 2단계 추론용은 원본 이미지 사용 (정확도 향상)
                processed_frame = frame
            
            # JPEG 인코딩
            encode_params = [cv2.IMWRITE_JPEG_QUALITY, 90]
            success, buffer = cv2.imencode(".jpg", processed_frame, encode_params)
            
            if not success:
                return None
                
            return buffer.tobytes()
        except Exception as e:
            print(f"⚠️ 이미지 준비 실패: {e}")
            return None
    
    def _preprocess_frame_for_api(self, frame: np.ndarray) -> np.ndarray:
        """
        Gemini API 호출을 위한 프레임 전처리
        
        Args:
            frame: 원본 프레임
            
        Returns:
            np.ndarray: 전처리된 프레임
        """
        try:
            if frame is None or frame.size == 0:
                return frame
                
            # 1. 프레임 크기 확인 및 조정
            height, width = frame.shape[:2]
            
            # 너무 큰 이미지는 리사이즈 (Gemini API 제한 고려)
            max_dimension = 1024
            if max(height, width) > max_dimension:
                if width > height:
                    new_width = max_dimension
                    new_height = int(height * (max_dimension / width))
                else:
                    new_height = max_dimension
                    new_width = int(width * (max_dimension / height))
                
                frame = cv2.resize(frame, (new_width, new_height), interpolation=cv2.INTER_AREA)
            
            # 2. 너무 작은 이미지는 업스케일
            height, width = frame.shape[:2]
            min_dimension = 224
            if min(height, width) < min_dimension:
                scale_factor = min_dimension / min(height, width)
                new_width = int(width * scale_factor)
                new_height = int(height * scale_factor)
                
                frame = cv2.resize(frame, (new_width, new_height), interpolation=cv2.INTER_CUBIC)
            
            # 3. 이미지 채널 확인
            if len(frame.shape) != 3 or frame.shape[2] != 3:
                if len(frame.shape) == 2:
                    frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
                elif frame.shape[2] == 4:
                    frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
            
            return frame
            
        except Exception as e:
            print(f"⚠️ 프레임 전처리 실패: {e}")
            return frame
    
    def stage1_arrow_detection(self, frame) -> tuple[str, Dict[str, Any]]:
        """
        Stage 1: Detect arrow direction using arrow prompt (gemini-2.5-pro)
        
        Returns:
            Tuple of (arrow_direction, full_analysis_result)
        """
        try:
            image_data = self._prepare_image(frame)
            if not image_data:
                return "unclear", {"error": "Image preparation failed"}
            
            # Call Gemini API for arrow detection
            response = self.stage1_model.generate_content(
                [
                    self.arrow_prompt,
                    {"mime_type": "image/jpeg", "data": image_data}
                ],
                generation_config=genai.GenerationConfig(
                    temperature=0.1,
                    max_output_tokens=1000,
                )
            )
            
            if not response.text:
                return "unclear", {"error": "Empty response"}
            
            # Parse JSON response
            clean_result = self._clean_json_response(response.text)
            analysis_data = json.loads(clean_result)
            
            arrow_direction = analysis_data.get("arrow_direction", "unclear")
            
            return arrow_direction, analysis_data
            
        except Exception as e:
            print(f"❌ Stage 1 오류: {e}")
            return "unclear", {"error": str(e)}
    
    def stage2_action_decision(self, frame, user_instruction: str, arrow_direction: str, arrow_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """
        Stage 2: Decide action based on detected arrow direction (gemini-2.0-flash)
        
        Args:
            frame: Image frame
            user_instruction: User's mission instruction
            arrow_direction: Arrow direction from stage 1
            arrow_analysis: Full analysis from stage 1
            
        Returns:
            Action analysis result
        """
        try:
            image_data = self._prepare_image(frame)
            if not image_data:
                return {
                    "error": "Image preparation failed",
                    "action": "stop",
                    "confidence": "low"
                }
            
            # Create enhanced prompt with stage 1 results
            enhanced_prompt = self.action_prompt.format(
                user_instruction=user_instruction,
                arrow_direction=arrow_direction
            )
            
            # Call Gemini API for action decision
            response = self.stage2_model.generate_content(
                [
                    enhanced_prompt,
                    {"mime_type": "image/jpeg", "data": image_data}
                ],
                generation_config=genai.GenerationConfig(
                    temperature=0.1,
                    max_output_tokens=1000,
                )
            )
            
            if not response.text:
                return {
                    "error": "Empty response",
                    "action": "stop",
                    "confidence": "low"
                }
            
            # Parse JSON response
            clean_result = self._clean_json_response(response.text)
            analysis_data = json.loads(clean_result)
            
            # Add stage information
            analysis_data["stage1_arrow_direction"] = arrow_direction
            analysis_data["stage1_analysis"] = arrow_analysis
            
            return analysis_data
            
        except Exception as e:
            print(f"❌ Stage 2 오류: {e}")
            return {
                "error": str(e),
                "action": "stop",
                "confidence": "low",
                "stage1_arrow_direction": arrow_direction,
                "stage1_analysis": arrow_analysis
            }
    
    def _destination_check(self, previous_frame: Optional[np.ndarray], current_frame: np.ndarray, user_instruction: str) -> Dict[str, Any]:
        """
        별도 기능: Check if destination is reached (gemini-2.5-pro, 2000 토큰)
        
        Args:
            previous_frame: Previous frame (can be None)
            current_frame: Current frame
            user_instruction: User's mission instruction
            
        Returns:
            Destination check analysis result
        """
        try:
            # 현재 프레임 준비 (목적지 판단용이므로 전처리 적용)
            current_image_data = self._prepare_image(current_frame, for_destination_check=True)
            if not current_image_data:
                return {
                    "destination_reached": False,
                    "confidence": "low",
                    "reason": "Current frame preparation failed"
                }
            
            # 프롬프트 구성
            if previous_frame is not None:
                previous_image_data = self._prepare_image(previous_frame, for_destination_check=True)
                if previous_image_data:
                    prompt = f"""목적지 도달 여부를 판단해주세요.

사용자 목표: "{user_instruction}"

이전 프레임과 현재 프레임을 비교하여 다음을 분석하세요:
1. RC카(빨간 화살표)의 위치 변화
2. 목표물과의 거리 변화  
3. 목표 달성 여부

**도달 조건 (다음 중 하나라도 만족하면 도달):**
- RC카가 목표물에 매우 가까워졌을 때 (RC카 크기의 2-3배 거리 내)
- 목표물이 RC카 바로 옆이나 근처에 있을 때
- RC카와 목표물이 거의 같은 위치에 있을 때
- 목표물이 RC카에 의해 가려지거나 겹쳐 보일 때
- RC카가 목표물 위를 지나가거나 접촉한 것처럼 보일 때

**도달하지 않은 경우:**
- 목표물이 RC카로부터 상당한 거리에 있을 때 (RC카 크기의 4배 이상 떨어져 있음)
- RC카와 목표물 사이에 명확한 공간이 보일 때

JSON 형식으로만 응답하세요:
{{
    "destination_reached": true/false,
    "confidence": "high/medium/low",
    "reason": "도달 여부에 대한 설명",
    "distance_change": "closer/farther/same",
    "car_position_analysis": "RC카 위치 변화 분석",
    "target_analysis": "목표물과의 관계 분석"
}}"""
                    
                    content_parts = [
                        prompt,
                        {"mime_type": "image/jpeg", "data": previous_image_data},
                        {"mime_type": "image/jpeg", "data": current_image_data},
                    ]
                else:
                    # 이전 프레임 준비 실패시 현재 프레임만 사용
                    content_parts = [
                        f"""현재 프레임에서 목적지 도달 여부를 판단해주세요.

사용자 목표: "{user_instruction}"

**도달 조건 (다음 중 하나라도 만족하면 도달):**
- RC카가 목표물에 충분히 가까워졌을 때
- 목표물이 RC카 근처에 위치했을 때
- 더 이상 목표물로 이동할 필요가 없어 보일 때

**도달하지 않은 경우:**
- 목표물이 여전히 멀리 있을 때
- RC카와 목표물 사이의 거리가 클 때

JSON 형식으로만 응답하세요:
{{
    "destination_reached": true/false,
    "confidence": "high/medium/low",
    "reason": "도달 여부에 대한 설명",
    "car_position_analysis": "RC카 현재 위치 분석",
    "target_analysis": "목표물과의 관계 분석"
}}""",
                        {"mime_type": "image/jpeg", "data": current_image_data},
                    ]
            else:
                # 첫 번째 프레임인 경우
                content_parts = [
                    f"""현재 프레임에서 목적지 도달 여부를 판단해주세요.

사용자 목표: "{user_instruction}"

**도달 조건 (다음 중 하나라도 만족하면 도달):**
- RC카가 목표물에 충분히 가까워졌을 때
- 목표물이 RC카 근처에 위치했을 때
- 더 이상 목표물로 이동할 필요가 없어 보일 때

**도달하지 않은 경우:**
- 목표물이 여전히 멀리 있을 때
- RC카와 목표물 사이의 거리가 클 때

JSON 형식으로만 응답하세요:
{{
    "destination_reached": true/false,
    "confidence": "high/medium/low",
    "reason": "도달 여부에 대한 설명",
    "car_position_analysis": "RC카 현재 위치 분석", 
    "target_analysis": "목표물과의 관계 분석"
}}""",
                    {"mime_type": "image/jpeg", "data": current_image_data},
                ]
            
            # API 호출 (토큰 2000개)
            response = self.destination_check_model.generate_content(
                content_parts,
                generation_config=genai.GenerationConfig(
                    temperature=0.1,
                    max_output_tokens=2000,
                ),
            )
            
            if not response.text:
                return {
                    "destination_reached": False,
                    "confidence": "low",
                    "reason": "Empty response from stop decision"
                }
            
            # JSON 파싱
            clean_result = self._clean_json_response(response.text)
            result = json.loads(clean_result)
            
            # 로그 출력
            reached = result.get("destination_reached", False)
            confidence = result.get("confidence", "low")
            reason = result.get("reason", "No reason provided")
            
            if reached:
                print(f"🎯 목적지 도달 감지! (신뢰도: {confidence})")
                print(f"   이유: {reason}")
            else:
                print(f"🚗 목적지 미도달 (신뢰도: {confidence})")
                print(f"   이유: {reason}")
            
            return result
                
        except Exception as e:
            print(f"❌ 목적지 도달 판단 실패: {e}")
            return {
                "destination_reached": False,
                "confidence": "low",
                "reason": f"Analysis failed: {str(e)}"
            }
    
    def _clean_json_response(self, response_text: str) -> str:
        """Clean and extract JSON from LLM response"""
        # Remove markdown code blocks
        response_text = response_text.replace("```json", "").replace("```", "")
        
        # Handle double curly braces
        response_text = response_text.replace("{{", "{").replace("}}", "}")
        
        # Find JSON-like content
        start_idx = response_text.find('{')
        end_idx = response_text.rfind('}')
        
        if start_idx != -1 and end_idx != -1:
            return response_text[start_idx:end_idx + 1].strip()
        
        return response_text.strip()
    
    def analyze_two_stage(self, frame, user_instruction: str) -> Dict[str, Any]:
        """
        Complete two-stage analysis (액션 결정용)
        
        Args:
            frame: Image frame
            user_instruction: User's mission instruction
            
        Returns:
            Complete analysis with both stages
        """
        start_time = time.time()
        
        # Stage 1: Arrow Detection (gemini-2.5-pro)
        print("🎯 Stage 1: 화살표 방향 분석 중... (gemini-2.5-pro)")
        stage1_start = time.time()
        arrow_direction, arrow_analysis = self.stage1_arrow_detection(frame)
        stage1_time = time.time() - stage1_start
        
        print(f"   → 화살표 방향: {arrow_direction} (소요시간: {stage1_time:.2f}초)")
        
        # Stage 2: Action Decision (gemini-2.0-flash)
        print("🚗 Stage 2: 액션 결정 중... (gemini-2.0-flash)")
        stage2_start = time.time()
        action_analysis = self.stage2_action_decision(frame, user_instruction, arrow_direction, arrow_analysis)
        stage2_time = time.time() - stage2_start
        
        total_time = time.time() - start_time
        
        print(f"   → 액션: {action_analysis.get('action', 'unknown')} (소요시간: {stage2_time:.2f}초)")
        print(f"📊 총 소요시간: {total_time:.2f}초")
        
        # unclear 체크 - 어느 단계든 unclear이면 stop 처리
        unclear_reasons = []
        arrow_confidence = arrow_analysis.get("confidence", "low")
        stage2_confidence = action_analysis.get("confidence", "low")
        
        if arrow_direction == "unclear" or arrow_confidence == "unclear":
            unclear_reasons.append("Stage 1 (화살표 방향)")
        
        if stage2_confidence == "unclear":
            unclear_reasons.append("Stage 2 (액션 결정)")
        
        if unclear_reasons:
            unclear_reason = f"불명확한 판단: {', '.join(unclear_reasons)}"
            print(f"⚠️ {unclear_reason} - stop으로 처리")
            
            return {
                "two_stage_analysis": True,
                "stage1_time": stage1_time,
                "stage2_time": stage2_time,
                "total_time": total_time,
                "arrow_direction": arrow_direction,
                "action": "stop",
                "original_action": action_analysis.get("action", "stop"),
                "confidence": "low",
                "reason": unclear_reason,
                "stage1_result": arrow_analysis,
                "stage2_result": action_analysis
            }
        
        # 액션 후처리: right/left를 backward로 변경
        original_action = action_analysis.get("action", "stop")
        processed_action = self._post_process_action(original_action)
        
        # Combine results
        result = {
            "two_stage_analysis": True,
            "stage1_time": stage1_time,
            "stage2_time": stage2_time,
            "total_time": total_time,
            "arrow_direction": arrow_direction,
            "action": processed_action,
            "original_action": original_action,
            "confidence": action_analysis.get("confidence", "low"),
            "reason": action_analysis.get("reason", "2단계 추론 완료"),
            "stage1_result": arrow_analysis,
            "stage2_result": action_analysis
        }
        
        return result
    
    def check_destination_reached(self, previous_frame: Optional[np.ndarray], current_frame: np.ndarray, user_instruction: str) -> Dict[str, Any]:
        """
        별도 기능: Check if destination is reached (2단계 추론과 독립적)
        
        Args:
            previous_frame: Previous frame (can be None)
            current_frame: Current frame
            user_instruction: User's mission instruction
            
        Returns:
            Destination check result
        """
        print("🛑 목적지 도달 여부 판단 중... (gemini-2.5-flash-lite, 2000 토큰)")
        check_start = time.time()
        
        result = self._destination_check(previous_frame, current_frame, user_instruction)
        
        check_time = time.time() - check_start
        print(f"   → 도달 여부: {result.get('destination_reached', False)} (소요시간: {check_time:.2f}초)")
        
        result["check_time"] = check_time
        return result
    
    def _post_process_action(self, action: str) -> str:
        """
        액션 후처리: right/left를 backward로 변경
        
        Args:
            action: 원본 액션
            
        Returns:
            str: 후처리된 액션
        """
        if action == "right":
            processed = "backward"
            print(f"🔄 액션 후처리: '{action}' → '{processed}' (후진으로 변경)")
            return processed
        elif action == "left":
            processed = "backward"
            print(f"🔄 액션 후처리: '{action}' → '{processed}' (후진으로 변경)")
            return processed
        else:
            return action
    
    def get_model_info(self) -> Dict[str, Any]:
        """Get information about the analyzer"""
        return {
            "stage1_model_name": self.stage1_model_name,
            "stage2_model_name": self.stage2_model_name,
            "destination_check_model_name": self.destination_check_model_name,
            "analysis_type": "two_stage_plus_destination_check",
            "stage1_prompt_length": len(self.arrow_prompt),
            "stage2_prompt_length": len(self.action_prompt)
        }