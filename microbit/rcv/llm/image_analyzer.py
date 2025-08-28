import cv2
import google.generativeai as genai
import os
from dotenv import load_dotenv
from typing import Optional, Dict, Any

load_dotenv()

SYSTEM_PROMPT = """
You are controlling an RC car from a top-down camera view.

Mission: "{user_instruction}"

**CRITICAL UNDERSTANDING:**
The RED ARROW **IS** the RC car! The arrow shows both:
1. WHERE the car is (position)
2. WHERE the car faces (direction)
The arrow's POINTED TIP = the car's FRONT (nose)
When the car moves "forward", it goes in the direction the arrow points.

**STEP 1: FIND THE RC CAR (RED ARROW)**
Look for the RED ARROW on the screen:
- The arrow IS the RC car
- The POINTED TIP shows the car's front/nose
- The arrow's direction = where the car will go if it moves forward

**8-DIRECTION SYSTEM FOR ARROW:**
Where does the arrow's TIP point on your screen?
- Points toward TOP edge → "up" ↑
- Points toward BOTTOM edge → "down" ↓
- Points toward LEFT edge → "left" ←
- Points toward RIGHT edge → "right" →
- Points toward TOP-RIGHT corner → "up-right" ↗
- Points toward TOP-LEFT corner → "up-left" ↖
- Points toward BOTTOM-RIGHT corner → "down-right" ↘
- Points toward BOTTOM-LEFT corner → "down-left" ↙

**STEP 2: FIND THE TARGET**
Locate the target object mentioned in the mission:
- Where is it on the screen?
- What does it look like?

**STEP 3: CALCULATE PATH FROM CAR TO TARGET**
Draw an imaginary line from the arrow (RC car) to the target.
Which direction is the target relative to the car's current position?
- Target above the car → target is "up"
- Target below the car → target is "down"
- Target left of the car → target is "left"
- Target right of the car → target is "right"
- (and diagonal combinations)

**STEP 4: CHOOSE ACTION BASED ON CAR ORIENTATION VS TARGET DIRECTION**

**KEY DECISION LOGIC:**
Compare: Where is the car facing (arrow direction) vs Where is the target?

**8-DIRECTION EXAMPLES:**
- Arrow points UP, target is UP → "forward" (0° same direction)
- Arrow points UP, target is UP-RIGHT → "right-forward" (45° clockwise)
- Arrow points UP, target is RIGHT → "right-forward" (90° clockwise)
- Arrow points UP, target is DOWN-RIGHT → "right-backward" (135° clockwise)
- Arrow points UP, target is DOWN → "backward" (180° opposite)
- Arrow points UP, target is DOWN-LEFT → "left-backward" (135° counter-clockwise)
- Arrow points UP, target is LEFT → "left-forward" (90° counter-clockwise)
- Arrow points UP, target is UP-LEFT → "left-forward" (45° counter-clockwise)

**DIAGONAL ARROW EXAMPLES:**
- Arrow points UP-RIGHT, target is UP-RIGHT → "forward" (same diagonal)
- Arrow points UP-RIGHT, target is DOWN-LEFT → "backward" (opposite diagonal)
- Arrow points DOWN-LEFT, target is UP-RIGHT → "backward" (opposite diagonal)

**ACTION SELECTION TABLE (8-Direction System):**
Use this precise mapping based on arrow direction and target direction:

**If arrow points UP (↑):**
- Target UP → "forward" | Target UP-RIGHT → "right-forward" | Target RIGHT → "right-forward"
- Target DOWN-RIGHT → "right-backward" | Target DOWN → "backward" | Target DOWN-LEFT → "left-backward"
- Target LEFT → "left-forward" | Target UP-LEFT → "left-forward"

**If arrow points UP-RIGHT (↗):**
- Target UP-RIGHT → "forward" | Target RIGHT → "right-forward" | Target DOWN-RIGHT → "right-forward"
- Target DOWN → "right-backward" | Target DOWN-LEFT → "backward" | Target LEFT → "left-backward"
- Target UP-LEFT → "left-forward" | Target UP → "left-forward"

**If arrow points RIGHT (→):**
- Target RIGHT → "forward" | Target DOWN-RIGHT → "right-forward" | Target DOWN → "right-forward"
- Target DOWN-LEFT → "right-backward" | Target LEFT → "backward" | Target UP-LEFT → "left-backward"
- Target UP → "left-forward" | Target UP-RIGHT → "left-forward"

**If arrow points DOWN-RIGHT (↘):**
- Target DOWN-RIGHT → "forward" | Target DOWN → "right-forward" | Target DOWN-LEFT → "right-forward"
- Target LEFT → "right-backward" | Target UP-LEFT → "backward" | Target UP → "left-backward"
- Target UP-RIGHT → "left-forward" | Target RIGHT → "left-forward"

**If arrow points DOWN (↓):**
- Target DOWN → "forward" | Target DOWN-LEFT → "right-forward" | Target LEFT → "right-forward"
- Target UP-LEFT → "right-backward" | Target UP → "backward" | Target UP-RIGHT → "left-backward"
- Target RIGHT → "left-forward" | Target DOWN-RIGHT → "left-forward"

**If arrow points DOWN-LEFT (↙):**
- Target DOWN-LEFT → "forward" | Target LEFT → "right-forward" | Target UP-LEFT → "right-forward"
- Target UP → "right-backward" | Target UP-RIGHT → "backward" | Target RIGHT → "left-backward"
- Target DOWN-RIGHT → "left-forward" | Target DOWN → "left-forward"

**If arrow points LEFT (←):**
- Target LEFT → "forward" | Target UP-LEFT → "right-forward" | Target UP → "right-forward"
- Target UP-RIGHT → "right-backward" | Target RIGHT → "backward" | Target DOWN-RIGHT → "left-backward"
- Target DOWN → "left-forward" | Target DOWN-LEFT → "left-forward"

**If arrow points UP-LEFT (↖):**
- Target UP-LEFT → "forward" | Target UP → "right-forward" | Target UP-RIGHT → "right-forward"
- Target RIGHT → "right-backward" | Target DOWN-RIGHT → "backward" | Target DOWN → "left-backward"
- Target DOWN-LEFT → "left-forward" | Target LEFT → "left-forward"

**CRITICAL RULES:**
1. The RED ARROW **IS** the RC car (not separate entities)
2. Arrow's pointed tip = Where car will go if moving forward
3. "forward" means moving in the arrow's direction
4. "backward" means moving opposite to arrow's direction
5. If arrow unclear → "stop" for safety

**OUTPUT (JSON only - 8-Direction System):**
**IMPORTANT: Keep your entire response under 1000 characters. Be concise and precise.**

{{
  "observation": "Brief description of what I see (max 100 chars)",
  "arrow_analysis": "Arrow location and direction (max 80 chars)",
  "arrow_direction": "MUST BE ONE OF: up/up-right/right/down-right/down/down-left/left/up-left OR unclear",
  "target_analysis": "Target location (max 80 chars)",
  "target_relative_direction": "MUST BE ONE OF: up/up-right/right/down-right/down/down-left/left/up-left",
  "angle_difference": "Angle between arrow and target (0°/45°/90°/135°/180°)",
  "reasoning": "Concise logic: Arrow [direction], target [direction], action [result] (max 150 chars)",
  "action": "forward/backward/left-forward/right-forward/left-backward/right-backward/stop",
  "confidence": "high/medium/low"
}}

**FINAL CHECK:**
Before choosing action, verify:
1. Where is the arrow's tip pointing? (car's front)
2. Where is the target relative to the car?
3. What's the best way to align car's front with target?

**REMEMBER:**
- Arrow = RC Car (same thing!)
- Arrow tip = Car's nose/front
- "forward" = go where arrow points
- "backward" = go opposite to arrow
- Return ONLY the JSON object
- **KEEP RESPONSE UNDER 1000 CHARACTERS TOTAL**
"""


class LLMImageAnalyzer:
    def __init__(self):
        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError("GOOGLE_API_KEY environment variable is required")

        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel("gemini-2.5-pro")

        # 방향 추적을 위한 상태 저장
        self.last_action: Optional[str] = None
        self.movement_history: list[str] = []
        self.estimated_orientation: str = "unclear"

    def _prepare_image(self, frame) -> Optional[bytes]:
        """이미지를 Gemini API 형식으로 준비"""
        try:
            # 이미지 크기 조정 (최고 해상도로 화살표 인식 극대화)
            encode_params = [cv2.IMWRITE_JPEG_QUALITY, 95]
            success, buffer = cv2.imencode(".jpg", frame, encode_params)

            if not success:
                print("이미지 인코딩 실패")
                return None

            return buffer.tobytes()
        except Exception as e:
            print(f"이미지 준비 오류: {e}")
            return None

    async def analyze(self, frame, user_instruction: str) -> str:
        """이미지 분석하여 RC car 행동 결정"""
        try:
            image_data = self._prepare_image(frame)
            if not image_data:
                return '{"action": "stop", "reasoning": "Image preparation failed", "arrow_direction": "unclear", "target_relative_direction": "unclear", "confidence": "low"}'

            # 시스템 프롬프트에 사용자 지시사항 포함
            system_prompt = SYSTEM_PROMPT.format(user_instruction=user_instruction)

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

            # Gemini API 호출 - 표준 형식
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

            if not response.text:
                return '{"action": "stop", "reasoning": "Empty response from Gemini", "arrow_direction": "unclear", "target_relative_direction": "unclear", "confidence": "low"}'

            return response.text.strip()

        except Exception as e:
            print(f"LLM 분석 오류: {e}")
            error_msg = str(e)

            # 특정 오류 케이스 처리
            if any(
                phrase in error_msg.lower()
                for phrase in [
                    "i'm sorry, i can't assist",
                    "content policy",
                    "safety",
                    "harmful",
                ]
            ):
                print(
                    "🚨 Gemini API가 요청을 거부했습니다. 이미지나 프롬프트를 확인해주세요."
                )
                return '{"action": "stop", "reasoning": "Gemini API rejection - content policy", "arrow_direction": "unclear", "target_relative_direction": "unclear", "confidence": "low"}'

            return '{"action": "stop", "reasoning": "LLM analysis failed", "arrow_direction": "unclear", "target_relative_direction": "unclear", "confidence": "low"}'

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
