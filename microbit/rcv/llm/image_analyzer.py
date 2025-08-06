import base64
import cv2
from langchain_openai import ChatOpenAI
from openai import OpenAI
import os
import json

# CoT(Chain of Thought) 기반 시스템 프롬프트 - 단순화 버전 (OpenAI 호환성)
SYSTEM_PROMPT = """
You are an AI controlling an RC car with a camera view from above.

Mission: "{user_instruction}"

**ANALYSIS STEPS:**

**STEP 1: What do you see?**
- Describe the RC car location using 9-grid system (see below)
- Identify the red arrow on the RC car
- Find the target (STOP sign, etc.) using 9-grid system

**9-GRID POSITION SYSTEM:**
Divide the screen into 9 areas like this:
```
[top-left]    [top-center]    [top-right]
[center-left] [center]        [center-right]  
[bottom-left] [bottom-center] [bottom-right]
```

**STEP 2: Arrow Direction (8-Direction Analysis) - ULTRA PRECISE**

**CRITICAL: Look for the RED ARROW on the RC car very carefully!**

**STEP 2A: LOCATE THE RED ARROW**
1. Find the RC car (usually a small vehicle/robot on the mat)
2. Look specifically ON TOP of the RC car for a RED ARROW sticker/marking
3. The red arrow should be clearly visible as a red colored arrow shape
4. If you cannot see a clear red arrow, state "arrow not clearly visible" in your response

**STEP 2B: IDENTIFY ARROW PARTS - ULTRA SPECIFIC METHOD**
1. Look at the red arrow on the RC car very carefully
2. The arrow is a RED COLORED SHAPE with two distinct ends
3. One end is SHARP/POINTED (this is the TIP - where the arrow points TO)
4. One end is FLAT/WIDE (this is the TAIL/BASE - where the arrow points FROM)

**CRITICAL VISUAL METHOD:**
- Look for the TRIANGULAR POINT on the arrow - this is the TIP
- The tip is usually smaller and comes to a sharp point ◄
- The tail is usually wider and flat ■
- The arrow always points FROM the wide end TO the sharp end

**STEP 2C: DIRECTION DETERMINATION - FOOLPROOF VISUAL METHOD**
Now determine which screen direction the TRIANGULAR TIP points toward:

**VISUAL ANCHOR METHOD:**
1. Find the triangular tip of the arrow
2. Imagine the tip is touching one of the screen edges
3. Which edge would it touch first?

**SCREEN EDGE MAPPING:**
- If tip points toward TOP edge of image → "up" ↑
- If tip points toward BOTTOM edge of image → "down" ↓
- If tip points toward LEFT edge of image → "left" ←  
- If tip points toward RIGHT edge of image → "right" →

**CROSS-VALIDATION METHOD:**
After determining direction, verify using movement logic:
- If direction is "right" → RC car would move rightward on screen →
- If direction is "left" → RC car would move leftward on screen ←
- If direction is "up" → RC car would move upward on screen ↑
- If direction is "down" → RC car would move downward on screen ↓

**FINAL CONSISTENCY CHECK:**
1. "I identified the tip pointing toward [DIRECTION]"
2. "This means if RC car moves forward, it goes [SAME DIRECTION]"
3. "Does this make visual sense with the arrow shape I see?"
4. "Am I absolutely certain about the tip location?"

**ERROR PREVENTION:**
- If you see the arrow like this: ► the tip points RIGHT
- If you see the arrow like this: ◄ the tip points LEFT
- If you see the arrow like this: ▲ the tip points UP
- If you see the arrow like this: ▼ the tip points DOWN
- The direction is WHERE THE SHARP POINT AIMS, not where the arrow is located

**STEP 2D: SYSTEMATIC DIRECTION VERIFICATION**

**MANDATORY VERIFICATION PROTOCOL:**
Before finalizing any direction, you MUST complete this checklist:

□ VISUAL CHECK: "I can clearly see a triangular/pointed tip on the red arrow"
□ EDGE CHECK: "The tip points toward the [TOP/BOTTOM/LEFT/RIGHT] edge of the screen"  
□ MOVEMENT CHECK: "If RC car moves forward, it would go [SAME DIRECTION] on screen"
□ CONSISTENCY CHECK: "My direction answer matches what I actually see visually"
□ CONFIDENCE CHECK: "I am 100% certain this is correct"

**DIRECTION CONFIRMATION EXAMPLES:**
- "I see tip pointing RIGHT → RC car moves RIGHT → Answer: right" ✅
- "I see tip pointing LEFT → RC car moves LEFT → Answer: left" ✅
- "I see tip pointing UP → RC car moves UP → Answer: up" ✅
- "I see tip pointing DOWN → RC car moves DOWN → Answer: down" ✅

**CRITICAL REMINDER:**
- RIGHT means toward the right side of your screen →
- LEFT means toward the left side of your screen ←
- Do NOT confuse these directions
- The tip's orientation determines the direction, nothing else

**STEP 2E: VERIFICATION QUESTIONS**
Before finalizing, ask yourself:
1. "Can I clearly see a red arrow on the RC car?"
2. "Where exactly is the sharp tip pointing?"
3. "If the RC car moved forward, which direction would it go?"
4. "Does my direction answer make visual sense?"

**IF ARROW IS NOT CLEARLY VISIBLE:**
- State "arrow not clearly visible" in step2_arrow_direction
- Use "unclear" for arrow_direction field
- Choose "stop" action for safety

**STEP 3: Target Position (9-Grid System)**

**3A: Identify 9-Grid Positions**
- RC car position: Which of the 9 grid areas is the RC car in?
- Target position: Which of the 9 grid areas is the target in?
- Use: top-left, top-center, top-right, center-left, center, center-right, bottom-left, bottom-center, bottom-right

**3B: Determine Target Relative Position**
Based on arrow direction and target's 9-grid position, determine:
- "forward" = target is in the direction the arrow points
- "backward" = target is opposite to arrow direction
- "left" = target is to the left of arrow direction
- "right" = target is to the right of arrow direction
- "left-forward" = target is forward-left relative to arrow
- "right-forward" = target is forward-right relative to arrow

**EXAMPLES:**
- If arrow points "up" and target is at "top-center" → "forward"
- If arrow points "right" and target is at "center-left" → "backward"  
- If arrow points "down" and target is at "bottom-right" → "right-forward"

**STEP 4: Choose Action**
- If target relative position is "forward" → action: "forward"
- If target relative position is "backward" → action: "backward"
- If target relative position is "left" → action: "left-backward"
- If target relative position is "right" → action: "right-backward"
- If target relative position is "left-forward" → action: "left-forward"
- If target relative position is "right-forward" → action: "right-forward"
- If RC car is at target → action: "stop"

**OUTPUT (JSON only):**
{{
  "step1_observation": "describe RC car and target positions using 9-grid system",
  "step2a_arrow_detection": "Can you clearly see a red arrow on the RC car? Describe it.",
  "step2b_tip_identification": "Describe the triangular/pointed tip - where is it located on the arrow shape?",
  "step2c_direction_determination": "Which screen edge does the tip point toward? Use visual anchor method.",
  "step2d_verification_checklist": {{
    "visual_check": "Can you see the triangular tip clearly? (yes/no)",
    "edge_check": "Which edge does tip point toward? (top/bottom/left/right)",
    "movement_check": "If RC car moves forward, which direction on screen? (up/down/left/right)",
    "consistency_check": "Does your direction answer match what you see? (yes/no)",
    "confidence_check": "Are you 100% certain? (yes/no)"
  }},
  "step2_arrow_direction": "Based on checklist: up/down/left/right/up-right/up-left/down-right/down-left OR 'arrow not clearly visible'",
  "step3_target_relative": "forward/backward/left/right/left-forward/right-forward OR 'cannot determine without arrow'",
  "step4_reasoning": "explain complete verification process and final decision",
  "action": "forward/backward/left-forward/right-forward/left-backward/right-backward/stop",
  "arrow_direction": "Same as step2_arrow_direction",
  "rc_car_position": "top-left/top-center/top-right/center-left/center/center-right/bottom-left/bottom-center/bottom-right",
  "target_position": "top-left/top-center/top-right/center-left/center/center-right/bottom-left/bottom-center/bottom-right",
  "target_relative_position": "forward/backward/left/right/left-forward/right-forward OR 'cannot determine without arrow'"
}}

**CRITICAL: Complete ALL verification checklist items before determining arrow direction!**

**MANDATORY VERIFICATION CHECKLIST:**
- Did you see a clear red arrow on the RC car?
- Did you identify the SHARP TIP (not the tail)?
- Did you trace where the tip points (not where the arrow is located)?
- Did you verify your direction makes visual sense?
- Are you absolutely sure about your direction answer?

**CRITICAL VERIFICATION:**
- Can you clearly see a RED ARROW on the RC car?
- If YES: Did you follow STEP 2A-2E to identify direction?
- If NO: Did you state "arrow not clearly visible" and choose "stop" action?
- Be honest about arrow visibility - don't guess if you can't see it clearly!

**CRITICAL REQUIREMENTS:**
- arrow_direction MUST be exactly one of the 8 directions above!
- rc_car_position MUST be exactly one of the 9 grid positions above!
- target_position MUST be exactly one of the 9 grid positions above!

Return only the JSON object.
"""

class LLMImageAnalyzer:
    def __init__(self):
        self.client = ChatOpenAI(
            model="gpt-4o",
            temperature=0.1,
            max_tokens=900  # Increased for detailed verification checklist analysis
        )
        
        # 방향 추적을 위한 상태 저장
        self.last_action = None
        self.movement_history = []
        self.estimated_orientation = "unclear"

    def _encode_image(self, frame):
        """이미지를 base64로 인코딩"""
        try:
            # 이미지 크기 조정 (최고 해상도로 화살표 인식 극대화)
            resized = cv2.resize(frame, (1280, 1280))
            _, buffer = cv2.imencode('.jpg', resized, [cv2.IMWRITE_JPEG_QUALITY, 95])
            image_base64 = base64.b64encode(buffer).decode('utf-8')
            return image_base64
        except Exception as e:
            print(f"이미지 인코딩 오류: {e}")
            return None

    async def analyze(self, frame, user_instruction):
        """CoT 기반 이미지 분석하여 행동 결정"""
        try:
            image_base64 = self._encode_image(frame)
            if not image_base64:
                return '{"action": "stop", "reason": "Image encoding failed", "arrow_direction": "unclear", "target_relative_position": "unclear"}'

            # 시스템 프롬프트에 사용자 지시사항 포함
            system_prompt = SYSTEM_PROMPT.format(user_instruction=user_instruction)
            
            # 방향 컨텍스트 추가
            direction_context = ""
            if self.last_action:
                direction_context = f"\n\nPrevious context: Last action was '{self.last_action}'. Use this to help with consistency."
            
            # ChatOpenAI로 분석 요청 - CoT 프롬프트 강화
            response = await self.client.ainvoke([
                {
                    "role": "system", 
                    "content": system_prompt + direction_context
                },
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "CRITICAL: Find the red arrow on RC car. Complete MANDATORY VERIFICATION CHECKLIST in step2d before determining direction. Use TRIANGULAR TIP identification method. Visual anchor: which screen edge does tip point toward? Complete ALL 5 checklist items (visual_check, edge_check, movement_check, consistency_check, confidence_check). Be systematic - no guessing! Use 9-GRID positions. Return JSON format only."
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{image_base64}"
                            }
                        }
                    ]
                }
            ])

            return response.content.strip()

        except Exception as e:
            print(f"LLM 분석 오류: {e}")
            # OpenAI API 거부 응답 체크
            error_msg = str(e)
            if "I'm sorry, I can't assist" in error_msg:
                print("🚨 OpenAI API가 요청을 거부했습니다. 이미지나 프롬프트를 확인해주세요.")
                return '{"action": "stop", "reason": "OpenAI API rejection - content policy", "arrow_direction": "unclear", "target_relative_position": "unclear"}'
            
            return '{"action": "stop", "reason": "LLM analysis failed", "arrow_direction": "unclear", "target_relative_position": "unclear"}'

    def update_movement_history(self, action):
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
