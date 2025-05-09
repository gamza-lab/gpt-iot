#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
이미지 분석기 - 캡처된 이미지를 분석하여 장애물 및 색상 정보를 추출하는 모듈
"""

import os
import cv2
import json
import numpy as np
import aiohttp
import asyncio

# OpenAI API 키 환경 변수에서 가져오기
API_KEY = os.environ.get("OPENAI_API_KEY", "")
API_ENDPOINT = "https://api.openai.com/v1/chat/completions"

class ImageAnalyzer:
    def __init__(self):
        """이미지 분석기 초기화"""
        self.last_result = None
        self.last_analysis_time = 0
        self.analysis_interval = 0.5  # 분석 간격 (초)
        self.use_llm = True  # LLM 사용 여부
        
    async def analyze(self, image):
        """
        이미지 분석 수행
        
        Args:
            image (numpy.ndarray): 분석할 이미지
            
        Returns:
            dict: 분석 결과
        """
        current_time = asyncio.get_event_loop().time()
        
        # 분석 간격 확인 (너무 자주 요청하지 않도록)
        if (self.last_result is not None and 
            current_time - self.last_analysis_time < self.analysis_interval):
            return self.last_result
            
        # 이미지 전처리
        processed_image = self._preprocess_image(image)
        
        # LLM 기반 이미지 분석 또는 로컬 분석
        if self.use_llm and API_KEY:
            try:
                # 이미지를 Base64로 인코딩하여 LLM에 전송
                result = await self._analyze_with_llm(processed_image)
            except Exception as e:
                print(f"LLM 분석 오류: {e}")
                # 오류 시 로컬 분석으로 폴백
                result = self._analyze_locally(processed_image)
        else:
            # 로컬 분석 수행
            result = self._analyze_locally(processed_image)
            
        # 결과 저장
        self.last_result = result
        self.last_analysis_time = current_time
        
        return result
        
    def _preprocess_image(self, image):
        """
        이미지 전처리
        
        Args:
            image (numpy.ndarray): 원본 이미지
            
        Returns:
            numpy.ndarray: 전처리된 이미지
        """
        # 이미지 크기 조정 (처리 속도 향상)
        resized = cv2.resize(image, (320, 240))
        
        # 노이즈 제거
        denoised = cv2.GaussianBlur(resized, (5, 5), 0)
        
        return denoised
        
    async def _analyze_with_llm(self, image):
        """
        LLM을 사용한 이미지 분석
        
        Args:
            image (numpy.ndarray): 전처리된 이미지
            
        Returns:
            dict: 분석 결과
        """
        # 이미지를 JPG로 인코딩
        _, img_encoded = cv2.imencode('.jpg', image)
        
        # Base64로 인코딩
        import base64
        img_base64 = base64.b64encode(img_encoded).decode('utf-8')
        
        # 프롬프트 구성
        prompt = """
분석해야 할 이미지가 제공됩니다. 이 이미지는 자율주행 RC카의 시점에서 캡처되었습니다.
다음 정보를 JSON 형식으로 추출해주세요:

1. 장애물 정보:
   - 장애물의 위치 (front, left, right)
   - 장애물까지의 상대적 거리 (0.0 ~ 1.0, 가까울수록 0에 가까움)

2. 색상 정보:
   - 감지된 주요 색상 (red, green, blue, yellow 등)
   - 색상의 위치 (center, left, right)
   - 색상 영역의 상대적 크기 (0.0 ~ 1.0, 클수록 1에 가까움)

JSON 형식 예시:
{
  "obstacles": [
    {
      "position": "front",
      "distance": 0.8
    }
  ],
  "colors": [
    {
      "color": "red",
      "position": "left",
      "size": 0.3
    }
  ]
}

전체 응답을 유효한 JSON 형식으로만 제공해주세요.
"""
        
        # API 요청
        async with aiohttp.ClientSession() as session:
            async with session.post(
                API_ENDPOINT,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {API_KEY}"
                },
                json={
                    "model": "gpt-4-vision-preview",
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt},
                                {
                                    "type": "image_url",
                                    "image_url": {
                                        "url": f"data:image/jpeg;base64,{img_base64}"
                                    }
                                }
                            ]
                        }
                    ],
                    "max_tokens": 1000
                }
            ) as response:
                if response.status == 200:
                    result = await response.json()
                    content = result["choices"][0]["message"]["content"]
                    
                    # JSON 추출
                    try:
                        return json.loads(content)
                    except json.JSONDecodeError:
                        # JSON 부분만 추출 시도
                        import re
                        json_match = re.search(r'\{.*\}', content, re.DOTALL)
                        if json_match:
                            json_str = json_match.group(0)
                            return json.loads(json_str)
                        else:
                            print(f"JSON 파싱 오류: {content}")
                            # 기본값 반환
                            return {"obstacles": [], "colors": []}
                else:
                    print(f"API 요청 오류: {response.status}")
                    return {"obstacles": [], "colors": []}
    
    def _analyze_locally(self, image):
        """
        로컬 이미지 분석
        
        Args:
            image (numpy.ndarray): 전처리된 이미지
            
        Returns:
            dict: 분석 결과
        """
        result = {"obstacles": [], "colors": []}
        
        # HSV 색 공간으로 변환
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        
        # 이미지 분할 (상, 하, 좌, 우, 중앙)
        height, width = image.shape[:2]
        
        # 전방 장애물 감지 (하단 부분 분석)
        bottom_roi = image[height//2:, :]
        gray_bottom = cv2.cvtColor(bottom_roi, cv2.COLOR_BGR2GRAY)
        _, thresh_bottom = cv2.threshold(gray_bottom, 50, 255, cv2.THRESH_BINARY_INV)
        
        # 하단 부분에 어두운 영역이 있으면 장애물로 간주
        obstacle_ratio = np.sum(thresh_bottom) / (thresh_bottom.shape[0] * thresh_bottom.shape[1] * 255)
        if obstacle_ratio > 0.2:
            # 위치 및 거리 계산
            obstacle_position = "front"
            obstacle_distance = max(0.0, min(1.0, 1.0 - obstacle_ratio))
            result["obstacles"].append({
                "position": obstacle_position,
                "distance": obstacle_distance
            })
        
        # 색상 감지
        # 빨간색 HSV 범위 (빨간색은 HSV에서 시작과 끝에 걸쳐 있어 두 범위 필요)
        lower_red1 = np.array([0, 100, 100])
        upper_red1 = np.array([10, 255, 255])
        lower_red2 = np.array([160, 100, 100])
        upper_red2 = np.array([180, 255, 255])
        
        # 빨간색 마스크
        red_mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
        red_mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
        red_mask = cv2.bitwise_or(red_mask1, red_mask2)
        
        # 빨간색 영역 비율
        red_ratio = np.sum(red_mask) / (red_mask.shape[0] * red_mask.shape[1] * 255)
        
        if red_ratio > 0.05:  # 일정 비율 이상이면 감지
            # 이미지를 좌/중앙/우로 분할하여 위치 파악
            left_mask = red_mask[:, :width//3]
            center_mask = red_mask[:, width//3:2*width//3]
            right_mask = red_mask[:, 2*width//3:]
            
            left_ratio = np.sum(left_mask) / np.sum(red_mask) if np.sum(red_mask) > 0 else 0
            center_ratio = np.sum(center_mask) / np.sum(red_mask) if np.sum(red_mask) > 0 else 0
            right_ratio = np.sum(right_mask) / np.sum(red_mask) if np.sum(red_mask) > 0 else 0
            
            # 위치 판단
            if left_ratio > center_ratio and left_ratio > right_ratio:
                position = "left"
            elif right_ratio > center_ratio and right_ratio > left_ratio:
                position = "right"
            else:
                position = "center"
                
            # 크기 계산 (최대 1.0)
            size = min(1.0, red_ratio * 8)  # 비율에 가중치 적용
            
            result["colors"].append({
                "color": "red",
                "position": position,
                "size": size
            })
            
        # 여기에 다른 색상 감지 로직 추가 가능
        
        return result

# 테스트 코드
if __name__ == "__main__":
    import asyncio
    from camera import CameraManager
    
    async def test():
        camera = CameraManager()
        analyzer = ImageAnalyzer()
        
        try:
            if camera.connect():
                print("이미지 분석 테스트 시작")
                
                # 5회 테스트
                for i in range(5):
                    frame = camera.capture_image()
                    if frame is not None:
                        # 이미지 표시
                        camera.display_image(frame)
                        
                        # 분석 수행
                        print(f"\n[테스트 {i+1}] 이미지 분석 수행 중...")
                        result = await analyzer.analyze(frame)
                        print(json.dumps(result, indent=2, ensure_ascii=False))
                        
                        # 1초 대기
                        await asyncio.sleep(1)
                
                print("\n이미지 분석 테스트 완료")
                
        finally:
            camera.release()
            cv2.destroyAllWindows()
    
    asyncio.run(test()) 