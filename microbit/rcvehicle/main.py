#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
메인 시스템 - LLM 기반 자율주행 RC카 제어
"""

import time
import asyncio
from llm.processor import process_user_input
from llm.code_generator import generate_code
from vision.camera import CameraManager
from vision.analyzer import ImageAnalyzer
from microbit.controller import MicrobitController

class MainSystem:
    def __init__(self):
        self.camera_manager = CameraManager()
        self.image_analyzer = ImageAnalyzer()
        self.microbit_controller = MicrobitController()
        self.user_code = None
        self.running = False
        
    async def process_user_request(self, user_input):
        """사용자 입력을 처리하고 Python 코드 생성"""
        print(f"사용자 요청: {user_input}")
        processed_input = await process_user_input(user_input)
        generated_code = await generate_code(processed_input)
        
        # 생성된 코드를 동적으로 로드
        self.user_code = generated_code
        print("코드 생성 완료")
        return self.user_code
        
    async def analyze_image(self, image):
        """이미지 분석 및 조건 확인"""
        analysis_result = await self.image_analyzer.analyze(image)
        return analysis_result
    
    async def execute_action(self, analysis_result):
        """분석 결과에 따라 RC카 제어"""
        # 사용자 코드 실행 (생성된 코드에 분석 결과 전달)
        if self.user_code:
            action = eval(self.user_code)
            commands = action(analysis_result)
            
            # Microbit에 명령 전송
            if commands:
                await self.microbit_controller.send_commands(commands)
    
    async def main_loop(self):
        """메인 실행 루프"""
        self.running = True
        
        # Microbit 연결
        await self.microbit_controller.connect()
        
        try:
            while self.running:
                # 이미지 캡처
                image = self.camera_manager.capture_image()
                
                # 이미지 분석
                analysis_result = await self.analyze_image(image)
                
                # 액션 실행
                await self.execute_action(analysis_result)
                
                # 처리 간격
                await asyncio.sleep(0.1)
        
        finally:
            # 리소스 정리
            self.camera_manager.release()
            await self.microbit_controller.disconnect()
    
    def stop(self):
        """시스템 중지"""
        self.running = False

async def get_user_input():
    """사용자 입력을 비동기적으로 받음"""
    return input("자율주행 조건을 입력하세요: ")

async def main():
    system = MainSystem()
    
    # 사용자 입력 받기
    user_input = await get_user_input()
    
    # 사용자 요청 처리
    await system.process_user_request(user_input)
    
    # 메인 루프 실행
    await system.main_loop()

if __name__ == "__main__":
    asyncio.run(main())
