#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
LLM 프로세서 - 사용자 입력을 처리하는 모듈
"""

import os
import json
import aiohttp
import asyncio

# OpenAI API 키 환경 변수에서 가져오기 (실제 사용 시 설정 필요)
API_KEY = os.environ.get("OPENAI_API_KEY", "")
API_ENDPOINT = "https://api.openai.com/v1/chat/completions"

async def process_user_input(user_input):
    """
    사용자 입력을 LLM에 전달하여 처리하고 자율주행 조건을 추출
    
    Args:
        user_input (str): 사용자가 입력한 자율주행 조건
        
    Returns:
        dict: 처리된 자율주행 조건 (JSON 형식)
    """
    if not API_KEY:
        print("경고: OpenAI API 키가 설정되지 않았습니다. 샘플 응답을 반환합니다.")
        # 샘플 응답 반환
        return {
            "conditions": [
                {"type": "obstacle", "action": "turn_around"},
                {"type": "color", "value": "red", "action": "approach_and_stop"}
            ]
        }
    
    # LLM 프롬프트 구성
    messages = [
        {"role": "system", "content": "자율주행 RC카를 제어하기 위한 조건을 분석합니다. 사용자의 요구사항을 분석하여 JSON 형식으로 변환해주세요."},
        {"role": "user", "content": f"다음 자율주행 조건을 분석하여 JSON 형식으로 변환해주세요: '{user_input}'"}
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
                    
                    # JSON 문자열을 파싱
                    try:
                        parsed_json = json.loads(content)
                        return parsed_json
                    except json.JSONDecodeError:
                        # JSON 추출 시도
                        import re
                        json_match = re.search(r'\{.*\}', content, re.DOTALL)
                        if json_match:
                            json_str = json_match.group(0)
                            return json.loads(json_str)
                        else:
                            print(f"오류: JSON 형식으로 변환할 수 없습니다: {content}")
                            raise
                else:
                    print(f"API 요청 오류: {response.status}")
                    error_text = await response.text()
                    print(error_text)
                    raise Exception(f"API 요청 실패: {response.status}")
    
    except Exception as e:
        print(f"LLM 처리 중 오류 발생: {e}")
        # 오류 발생 시 기본 응답 반환
        return {
            "conditions": [
                {"type": "obstacle", "action": "turn_around"}
            ]
        }

# 테스트 코드
if __name__ == "__main__":
    async def test():
        result = await process_user_input("앞에 장애물이 있으면 뒤로 돌고, 빨간색 물체를 찾으면 그 물체 앞으로 가서 정지하게 만들어줘.")
        print(json.dumps(result, indent=2, ensure_ascii=False))
    
    asyncio.run(test()) 