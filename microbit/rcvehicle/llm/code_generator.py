#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
코드 생성기 - LLM을 통해 자율주행 코드를 생성하는 모듈
"""

import os
import json
import aiohttp
import asyncio

# OpenAI API 키 환경 변수에서 가져오기
API_KEY = os.environ.get("OPENAI_API_KEY", "")
API_ENDPOINT = "https://api.openai.com/v1/chat/completions"

# 기본 코드 템플릿
CODE_TEMPLATE = """
def autonomous_control(analysis_result):
    \"\"\"
    이미지 분석 결과에 따라 RC카 제어 명령을 생성하는 함수
    
    Args:
        analysis_result (dict): 이미지 분석 결과
        
    Returns:
        str: RC카 제어 명령 (forward, backward, left, right, stop 등)
    \"\"\"
    # 조건에 따른 제어 로직
    {control_logic}
    
    # 기본값: 정지
    return "stop"
"""

async def generate_code(processed_input):
    """
    처리된 입력을 기반으로 Python 코드 생성
    
    Args:
        processed_input (dict): 처리된 자율주행 조건
        
    Returns:
        str: 생성된 Python 코드
    """
    if not API_KEY:
        print("경고: OpenAI API 키가 설정되지 않았습니다. 샘플 코드를 반환합니다.")
        # 샘플 코드 반환
        return generate_sample_code(processed_input)
    
    # 코드 생성을 위한 프롬프트 구성
    prompt = f"""
사용자의 자율주행 조건에 따라 Python 함수를 생성해주세요.
이 함수는 이미지 분석 결과를 받아서 RC카 제어 명령을 반환해야 합니다.

자율주행 조건:
{json.dumps(processed_input, indent=2, ensure_ascii=False)}

이미지 분석 결과 형식:
{{
  "obstacles": [
    {{
      "position": "front", // front, left, right
      "distance": 0.8 // 0.0 ~ 1.0 (가까울수록 0에 가까움)
    }}
  ],
  "colors": [
    {{
      "color": "red", // red, green, blue, yellow 등
      "position": "left", // center, left, right
      "size": 0.3 // 0.0 ~ 1.0 (클수록 1에 가까움)
    }}
  ]
}}

RC카 제어 명령:
- "forward": 전진
- "backward": 후진
- "left": 좌회전
- "right": 우회전
- "stop": 정지
- "left-forward": 좌회전하면서 전진
- "right-forward": 우회전하면서 전진
- "left-backward": 좌회전하면서 후진
- "right-backward": 우회전하면서 후진

다음 형식의 Python 함수만 반환해주세요:

def autonomous_control(analysis_result):
    # 코드
    return "command"
"""
    
    messages = [
        {"role": "system", "content": "자율주행 RC카 제어를 위한 Python 코드를 생성하는 AI 프로그래머입니다."},
        {"role": "user", "content": prompt}
    ]
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                API_ENDPOINT,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {API_KEY}"
                },
                json={
                    "model": "gpt-4",
                    "messages": messages,
                    "temperature": 0.2
                }
            ) as response:
                if response.status == 200:
                    result = await response.json()
                    content = result["choices"][0]["message"]["content"]
                    
                    # 코드 추출
                    import re
                    code_match = re.search(r'def\s+autonomous_control.*?return.*?[\'"]\w+[\'"]', content, re.DOTALL)
                    if code_match:
                        return code_match.group(0)
                    else:
                        print(f"오류: 코드를 추출할 수 없습니다: {content}")
                        return generate_sample_code(processed_input)
                else:
                    print(f"API 요청 오류: {response.status}")
                    error_text = await response.text()
                    print(error_text)
                    return generate_sample_code(processed_input)
    
    except Exception as e:
        print(f"코드 생성 중 오류 발생: {e}")
        return generate_sample_code(processed_input)

def generate_sample_code(processed_input):
    """
    샘플 코드 생성 (API 키가 없거나 오류 발생 시 사용)
    
    Args:
        processed_input (dict): 처리된 자율주행 조건
        
    Returns:
        str: 생성된 샘플 Python 코드
    """
    control_logic = """
    # 장애물 감지
    for obstacle in analysis_result.get('obstacles', []):
        if obstacle['position'] == 'front' and obstacle['distance'] < 0.5:
            return "backward"  # 앞에 장애물이 있으면 후진
    
    # 색상 감지
    for color_obj in analysis_result.get('colors', []):
        if color_obj['color'] == 'red':
            if color_obj['position'] == 'left':
                return "left-forward"  # 빨간색이 왼쪽에 있으면 왼쪽으로 이동
            elif color_obj['position'] == 'right':
                return "right-forward"  # 빨간색이 오른쪽에 있으면 오른쪽으로 이동
            elif color_obj['position'] == 'center' and color_obj['size'] > 0.7:
                return "stop"  # 빨간색이 가운데 크게 있으면 정지
            else:
                return "forward"  # 빨간색이 보이면 전진
    """
    
    return CODE_TEMPLATE.format(control_logic=control_logic)

# 테스트 코드
if __name__ == "__main__":
    async def test():
        sample_input = {
            "conditions": [
                {"type": "obstacle", "action": "turn_around"},
                {"type": "color", "value": "red", "action": "approach_and_stop"}
            ]
        }
        code = await generate_code(sample_input)
        print(code)
    
    asyncio.run(test()) 