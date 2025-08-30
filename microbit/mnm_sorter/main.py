# main.py

from webcam import WebCam
from image_analyzer import ImageAnalyzer
from microbit import MicroBit

def main():
    print("🤖 M&M 색상 분류기")
    
    # 클래스 인스턴스 생성
    camera = WebCam()
    analyzer = ImageAnalyzer()
    microbit = MicroBit()
    
    # 카메라 초기화
    if not camera.initialize():
        print("❌ 카메라 초기화 실패. 프로그램을 종료합니다.")
        return
    
    # 카메라 프리뷰 시작
    camera.start_preview()
    
    while True:
        user_input = input("\n명령 입력: ").strip()
        
        if user_input.lower() in ("exit", "quit"):
            camera.stop()
            print("👋 프로그램 종료")
            break
        elif user_input:
            # 프레임 캡처 및 분석
            frame = camera.capture_frame()
            
            if frame is None:
                print("❌ 카메라 프레임 없음")
                continue
            
            result = analyzer.analyze_frame(frame, user_input)
            
            color = result.get("color", "unknown")
            action = result.get("action", "stop")
            reason = result.get("reason", "")
            
            print(f"색상: {color}, 액션: {action}")
            print(f"이유: {reason}")
            
            # 액션 실행
            if action == "move_left":
                microbit.send_command("left")
            elif action == "move_right":
                microbit.send_command("right")
            elif action == "stop":
                microbit.send_command("center")


if __name__ == "__main__":
    main()
