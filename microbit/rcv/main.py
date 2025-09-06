# RC Car Vision Control - 교육용 간단 버전
# AI를 사용한 자율 주행 RC카

import asyncio
import time
from pathlib import Path
from dotenv import load_dotenv
import sys


from webcam.webcam import Webcam
from webcam.gui import GUI
from llm.image_analyzer import ImageAnalyzer
from microbit.microbit import Microbit

# 명령어-숫자 매핑
COMMAND_TO_NUMBER = {
    "stop": 0,
    "forward": 1,
    "left-forward": 2,
    "right-forward": 3,
    "backward": 4,
    "left-backward": 5,
    "right-backward": 6,
}


async def analyze_frame(analyzer, frame, prompt):
    """이미지 분석 후 분석 결과 반환"""
    try:
        # 2단계 추론 분석
        analysis_result = analyzer.analyze_two_stage(frame, prompt)
        
        action = analysis_result.get("action", "stop")
        confidence = analysis_result.get("confidence", "low")
        reason = analysis_result.get("reason", "")
        arrow_direction = analysis_result.get("arrow_direction", "unclear")
        
        print(f"🤖 AI 분석: {action} (신뢰도: {confidence})")
        print(f"🎯 화살표: {arrow_direction}")
        print(f"💭 이유: {reason}")
        
        return analysis_result
    except Exception as e:
        print(f"❌ 분석 실패: {e}")
        return {
            "action": "stop",
            "confidence": "low",
            "arrow_direction": "unclear",
            "reason": f"분석 실패: {e}"
        }

async def main():
    """메인 함수"""
    # .env 파일 로드 (API 키용)
    load_dotenv()
    # config.env 파일 로드 (웹캠 설정용)
    load_dotenv('config.env')
    
    print("🚗 RC카 자율 주행 시스템 시작")
    
    # 컨텍스트 매니저로 자원 관리
    with Webcam() as webcam, Microbit() as controller:
        # 웹캠 연결
        if not webcam.connect():
            print("❌ 웹캠 연결 실패")
            return
        
        # 마이크로비트 연결
        if not controller.connect():
            print("❌ 마이크로비트 연결 실패")
            return
        
        print("✅ 모든 연결 성공")
        
        # AI 분석기 초기화
        analyzer = ImageAnalyzer()
        
        # GUI 초기화
        gui = GUI()
        gui.create_window()
        
        # 사용자 목표 입력
        user_prompt = input("🎯 목표를 입력하세요 (예: '노란색 물체를 향해 이동'): ")
        
        print("🚗 자율 주행 시작! (ESC 키로 종료)")
        print("-" * 50)
        
        previous_frame = None
        
        try:
            while True:
                # 1. 정지 후 이미지 캡처
                controller.send_command("0")
                await asyncio.sleep(0.5)
                
                frame = webcam.get_frame()
                if frame is None:
                    await asyncio.sleep(1)
                    continue
                
                # 2. 목적지 도달 여부 확인 (3번째 프레임부터)
                if previous_frame is not None:
                    destination_check = analyzer.check_destination_reached(previous_frame, frame, user_prompt)
                    
                    if destination_check.get("destination_reached", False):
                        confidence_level = destination_check.get("confidence", "low")
                        reason = destination_check.get("reason", "목적지 도달")
                        
                        print(f"🎯 목적지 도달 완료! (신뢰도: {confidence_level})")
                        print(f"📝 이유: {reason}")
                        print("🏁 자율 주행을 완료합니다.")
                        break
                    else:
                        confidence_level = destination_check.get("confidence", "low")
                        reason = destination_check.get("reason", "목적지 미도달")
                        print(f"🚗 목적지 미도달 (신뢰도: {confidence_level})")
                        print(f"   이유: {reason}")
                
                # 3. AI 분석
                analysis_result = await analyze_frame(analyzer, frame, user_prompt)
                action = analysis_result.get("action", "stop")
                confidence = analysis_result.get("confidence", "low")
                arrow_direction = analysis_result.get("arrow_direction", "unclear")
                arrow_reason = analysis_result.get("arrow_reason", "화살표 감지 완료")
                action_reason = analysis_result.get("action_reason", "액션 결정 완료")
                
                print(f"🤖 AI 분석: {action} (신뢰도: {confidence})")
                print(f"🎯 화살표: {arrow_direction} - {arrow_reason}")
                print(f"🚗 액션: {action} - {action_reason}")
                
                # 4. 이전 프레임 업데이트
                previous_frame = frame.copy()
                
                # 5. 화면에 결과 표시
                display_frame = gui.draw_overlay(frame, action, arrow_direction)
                gui.add_frame(display_frame)
                
                # 6. 명령 실행
                command_number = COMMAND_TO_NUMBER.get(action)
                if command_number is not None:
                    controller.send_command(str(command_number))
                    print(f"📟 명령 실행: {action}")
                else:
                    controller.send_command("0")
                    print("⚠️ 알 수 없는 명령, 정지")
                
                # 7. 이동 시간 (신뢰도에 따라 조절)
                if confidence == "high":
                    move_duration = 1.0
                elif confidence == "medium":
                    move_duration = 0.7
                else:
                    move_duration = 0.5
                
                print(f"⏱️ {move_duration}초 동안 {action} 실행")
                
                # 8. 이동 시간 대기 (분석된 프레임 유지)
                end_time = time.time() + move_duration
                while time.time() < end_time:
                    if not gui.process_events():
                        print("🛑 GUI 창이 닫혔습니다.")
                        return
                    
                    await asyncio.sleep(0.1)  # 100ms마다 GUI 업데이트
                        
        except KeyboardInterrupt:
            print("\n🛑 프로그램 중단")
        finally:
            # 정지 명령 전송
            controller.send_command("0")
            gui.destroy()
            print("✅ 완료")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        print(f"❌ 오류 발생: {e}")