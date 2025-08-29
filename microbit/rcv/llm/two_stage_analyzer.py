"""
Two-Stage Image Analysis for RC Car Control
Stage 1: Arrow Direction Detection
Stage 2: Action Decision based on Arrow Direction
"""

import cv2
import base64
import json
import time
from typing import Dict, Any, Optional, Tuple
import google.generativeai as genai
from dotenv import load_dotenv
import os

load_dotenv()

class TwoStageAnalyzer:
    """
    2단계 추론 시스템:
    1. Arrow 프롬프트로 화살표 방향 추론
    2. 추론된 화살표 방향을 바탕으로 액션 결정
    """
    
    def __init__(self, model_name: str = "gemini-2.5-pro"):
        """
        Initialize the two-stage analyzer
        
        Args:
            model_name: Gemini model to use for both stages
        """
        genai.configure(api_key=os.getenv('GOOGLE_API_KEY'))
        self.model_name = model_name
        self.model = genai.GenerativeModel(model_name)
        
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
    
    def _prepare_image(self, frame) -> str:
        """Prepare image for Gemini API"""
        _, buffer = cv2.imencode('.jpg', frame)
        image_base64 = base64.b64encode(buffer).decode('utf-8')
        return f"data:image/jpeg;base64,{image_base64}"
    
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
    
    def stage1_arrow_detection(self, frame) -> Tuple[str, Dict[str, Any]]:
        """
        Stage 1: Detect arrow direction using arrow prompt
        
        Returns:
            Tuple of (arrow_direction, full_analysis_result)
        """
        try:
            image_data = self._prepare_image(frame)
            
            # Call Gemini API for arrow detection
            response = self.model.generate_content([
                self.arrow_prompt,
                {"mime_type": "image/jpeg", "data": base64.b64decode(image_data.split(',')[1])}
            ])
            
            # Parse JSON response
            clean_result = self._clean_json_response(response.text)
            analysis_data = json.loads(clean_result)
            
            arrow_direction = analysis_data.get("arrow_direction", "unclear")
            
            return arrow_direction, analysis_data
            
        except Exception as e:
            print(f"Stage 1 오류: {e}")
            return "unclear", {"error": str(e)}
    
    def stage2_action_decision(self, frame, user_instruction: str, arrow_direction: str, arrow_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """
        Stage 2: Decide action based on detected arrow direction
        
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
            
            # Create enhanced prompt with stage 1 results
            enhanced_prompt = self.action_prompt.format(
                user_instruction=user_instruction,
                arrow_direction=arrow_direction
            )
            
            # Call Gemini API for action decision
            response = self.model.generate_content([
                enhanced_prompt,
                {"mime_type": "image/jpeg", "data": base64.b64decode(image_data.split(',')[1])}
            ])
            
            # Parse JSON response
            clean_result = self._clean_json_response(response.text)
            analysis_data = json.loads(clean_result)
            
            # Add stage information
            analysis_data["stage1_arrow_direction"] = arrow_direction
            analysis_data["stage1_analysis"] = arrow_analysis
            
            return analysis_data
            
        except Exception as e:
            print(f"Stage 2 오류: {e}")
            return {
                "error": str(e),
                "action": "stop",
                "confidence": "low",
                "stage1_arrow_direction": arrow_direction,
                "stage1_analysis": arrow_analysis
            }
    
    def analyze_two_stage(self, frame, user_instruction: str) -> Dict[str, Any]:
        """
        Complete two-stage analysis
        
        Args:
            frame: Image frame
            user_instruction: User's mission instruction
            
        Returns:
            Complete analysis with both stages
        """
        start_time = time.time()
        
        # Stage 1: Arrow Detection
        print("🎯 Stage 1: 화살표 방향 분석 중...")
        stage1_start = time.time()
        arrow_direction, arrow_analysis = self.stage1_arrow_detection(frame)
        stage1_time = time.time() - stage1_start
        
        print(f"   → 화살표 방향: {arrow_direction} (소요시간: {stage1_time:.2f}초)")
        
        # Stage 2: Action Decision
        print("🚗 Stage 2: 액션 결정 중...")
        stage2_start = time.time()
        action_analysis = self.stage2_action_decision(frame, user_instruction, arrow_direction, arrow_analysis)
        stage2_time = time.time() - stage2_start
        
        total_time = time.time() - start_time
        
        print(f"   → 액션: {action_analysis.get('action', 'unknown')} (소요시간: {stage2_time:.2f}초)")
        print(f"📊 총 소요시간: {total_time:.2f}초")
        
        # Combine results
        result = {
            "two_stage_analysis": True,
            "stage1_time": stage1_time,
            "stage2_time": stage2_time,
            "total_time": total_time,
            "arrow_direction": arrow_direction,
            "action": action_analysis.get("action", "stop"),
            "confidence": action_analysis.get("confidence", "low"),
            "stage1_result": arrow_analysis,
            "stage2_result": action_analysis
        }
        
        return result
    
    def get_model_info(self) -> Dict[str, Any]:
        """Get information about the analyzer"""
        return {
            "model_name": self.model_name,
            "analysis_type": "two_stage",
            "stage1_prompt_length": len(self.arrow_prompt),
            "stage2_prompt_length": len(self.action_prompt)
        }
