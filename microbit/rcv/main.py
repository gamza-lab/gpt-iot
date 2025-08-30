# microbit/rcv/main_gui_fixed.py
# macOS OpenCV GUI 문제를 메인 스레드 기반으로 해결한 버전

import asyncio
import logging
import json
from pathlib import Path
from dotenv import load_dotenv
import time
import cv2
import threading
import os
import platform
import queue
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# macOS에서 OpenCV GUI 문제 해결 - 메인 스레드 기반
if platform.system() == "Darwin":  # macOS
    # AVFoundation 권한 문제 해결
    os.environ["OPENCV_AVFOUNDATION_SKIP_AUTH"] = "1"
    # Qt 백엔드 관련 설정 (더 안전한 설정)
    os.environ["QT_MAC_WANTS_LAYER"] = "1"
    os.environ["QT_LOGGING_RULES"] = "*.debug=false"
    # OpenCV 백엔드 우선순위 설정 (안정성 우선)
    os.environ["OPENCV_VIDEOIO_PRIORITY_MSMF"] = "0"
    os.environ["OPENCV_VIDEOIO_PRIORITY_DSHOW"] = "0"
    # GPU 가속 완전 비활성화 (안정성 개선)
    os.environ["OPENCV_OPENCL_RUNTIME"] = "0"
    os.environ["OPENCV_OPENCL_DEVICE"] = "disabled"
    # 멀티스레드 관련 설정
    os.environ["OPENCV_IO_MAX_IMAGE_PIXELS"] = "1073741824"  # 1GB limit

    GUI_AVAILABLE = True
    print("✅ macOS OpenCV 설정 완료 (메인 스레드 GUI 모드)")
else:
    GUI_AVAILABLE = True

# 현재 파일의 상위 디렉터리를 sys.path에 추가하여 모듈 임포트
import sys

sys.path.append(str(Path(__file__).parent))

from webcam.webcam import Webcam
from llm.two_stage_analyzer import TwoStageAnalyzer
from microbit.RCCarController import RCCarController

# 로깅 설정 - 중요한 정보만 표시
logging.basicConfig(
    level=logging.WARNING, format="%(asctime)s - %(levelname)s - %(message)s"
)

# 사용자 정의 로거 생성 (중요한 정보만 출력)
main_logger = logging.getLogger("MAIN")
main_logger.setLevel(logging.INFO)
handler = logging.StreamHandler()
handler.setFormatter(logging.Formatter("%(message)s"))
main_logger.addHandler(handler)
main_logger.propagate = False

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


# 한글 폰트 처리
def get_korean_font(size=20):
    """시스템에서 한글 폰트를 찾아서 반환"""
    font_paths = []

    if platform.system() == "Darwin":  # macOS
        font_paths = [
            "/System/Library/Fonts/AppleSDGothicNeo.ttc",  # 애플 고딕
            "/System/Library/Fonts/Helvetica.ttc",
            "/Library/Fonts/Arial Unicode MS.ttf",
        ]
    elif platform.system() == "Windows":  # Windows
        font_paths = [
            "C:/Windows/Fonts/malgun.ttf",  # 맑은 고딕
            "C:/Windows/Fonts/gulim.ttc",  # 굴림
            "C:/Windows/Fonts/batang.ttc",  # 바탕
        ]
    else:  # Linux
        font_paths = [
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]

    for font_path in font_paths:
        try:
            if os.path.exists(font_path):
                return ImageFont.truetype(font_path, size)
        except:
            continue

    # 기본 폰트 사용
    try:
        return ImageFont.load_default()
    except:
        return None


def put_korean_text(img, text, pos, font_size=20, color=(255, 255, 255)):
    """OpenCV 이미지에 한글 텍스트 추가"""
    try:
        # OpenCV 이미지를 PIL 이미지로 변환
        img_pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(img_pil)

        # 한글 폰트 로드
        font = get_korean_font(font_size)
        if font is None:
            # 폰트 로드 실패시 기본 텍스트로 대체
            cv2.putText(img, "Font Error", pos, cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
            return img

        # PIL로 텍스트 그리기
        draw.text(pos, text, font=font, fill=color[::-1])  # BGR -> RGB 변환

        # PIL 이미지를 다시 OpenCV 이미지로 변환
        img_result = cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)
        return img_result

    except Exception as e:
        # 실패시 기본 OpenCV 텍스트 사용 (물음표로 나올 수 있음)
        cv2.putText(
            img,
            str(text).encode("ascii", "ignore").decode("ascii"),
            pos,
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            color,
            2,
        )
        return img


# 전역 변수 - 시각화용 (메인 스레드 안전)
current_action = "stop"
current_reason = "초기화 중..."
display_frame = None
display_lock = threading.Lock()
frame_queue = queue.Queue(maxsize=5)  # 프레임을 메인 스레드로 전달하기 위한 큐
previous_frame = None  # 이전 프레임 저장용


def update_display_info(action, reason, frame):
    """시각화용 전역 변수 업데이트 및 디버그 이미지 저장 - 메인 스레드 안전"""
    global current_action, current_reason, display_frame

    try:
        with display_lock:
            current_action = action
            current_reason = reason
            if frame is not None and frame.size > 0:
                try:
                    display_frame = frame.copy()

                    # 메인 스레드로 프레임 전달 (GUI 표시용)
                    overlay_frame = draw_overlay(frame, action, reason)
                    if overlay_frame is not None:
                        try:
                            frame_queue.put_nowait(overlay_frame)
                        except queue.Full:
                            # 큐가 가득 찬 경우 가장 오래된 프레임 제거 후 추가
                            try:
                                frame_queue.get_nowait()
                                frame_queue.put_nowait(overlay_frame)
                            except queue.Empty:
                                pass

                except Exception as copy_error:
                    print(f"⚠️ 프레임 복사 실패: {copy_error}")
                    display_frame = None

                # 디버깅용 이미지 저장
                try:
                    save_debug_image(frame, action, reason)
                except Exception as debug_error:
                    print(f"⚠️ 디버그 이미지 저장 실패: {debug_error}")
            else:
                print("⚠️ 유효하지 않은 프레임, 이미지 저장 건너뜀")

    except Exception as e:
        print(f"❌ display_info 업데이트 실패: {e}")
        # 최소한의 상태는 업데이트
        try:
            current_action = action if action else "stop"
            current_reason = reason if reason else "에러 발생"
        except:
            pass


def save_debug_image(frame, action, reason):
    """디버그 이미지 저장 (별도 함수로 분리)"""
    import os
    import datetime

    debug_dir = "debug_images"
    if not os.path.exists(debug_dir):
        os.makedirs(debug_dir, exist_ok=True)

    # 타임스탬프와 액션을 포함한 파일명
    timestamp = datetime.datetime.now().strftime("%H%M%S")
    filename = f"{debug_dir}/frame_{timestamp}_{action}.jpg"

    # 오버레이가 그려진 이미지 저장
    overlay_frame = draw_overlay(frame, action, reason)
    if overlay_frame is not None and overlay_frame.size > 0:
        try:
            height, width = overlay_frame.shape[:2]
            if height > 0 and width > 0:
                success = cv2.imwrite(filename, overlay_frame)
                if success:
                    print(f"🖼️ 디버그 이미지 저장: {filename}")
                else:
                    print(f"⚠️ 이미지 저장 실패: {filename}")
        except cv2.error as cv_error:
            print(f"⚠️ OpenCV 이미지 저장 에러: {cv_error}")
        except Exception as save_error:
            print(f"⚠️ 이미지 저장 예외: {save_error}")


def draw_overlay(frame, action, reason):
    """프레임에 분석 결과 오버레이 그리기 - OpenCV 에러 방지"""
    if frame is None or frame.size == 0:
        return None

    try:
        overlay_frame = frame.copy()
        height, width = overlay_frame.shape[:2]

        if height < 150 or width < 200:
            return overlay_frame

        safe_action = str(action) if action else "unknown"
        safe_reason = str(reason) if reason else "no reason"

        try:
            # 반투명 배경 박스
            box_width = min(width - 20, width - 10)
            box_height = min(120, height - 20)

            cv2.rectangle(
                overlay_frame, (10, 10), (box_width, box_height), (0, 0, 0), -1
            )
            cv2.rectangle(
                overlay_frame, (10, 10), (box_width, box_height), (0, 255, 0), 2
            )
        except:
            pass

        try:
            # 액션 표시
            action_text = f"Action: {safe_action.upper()}"
            font_size = max(20, min(40, width // 20))
            overlay_frame = put_korean_text(
                overlay_frame, action_text, (20, 40), font_size, (0, 255, 0)
            )
        except:
            pass

        try:
            # Stage2 실제 reasoning 표시
            max_chars = max(50, width // 6)
            if len(safe_reason) > max_chars:
                display_text = safe_reason[:max_chars] + "..."
            else:
                display_text = safe_reason

            font_size_small = max(16, min(24, width // 30))
            overlay_frame = put_korean_text(
                overlay_frame,
                display_text,
                (20, 70),
                font_size_small,
                (255, 255, 255),
            )
        except:
            pass

        try:
            # 방향 화살표 그리기 (8방향 지원)
            center_x, center_y = width // 2, height // 2
            arrow_length = min(50, min(width, height) // 8)
            arrow_color = (0, 255, 255)
            arrow_thickness = max(3, min(5, width // 100))

            # 기본 4방향
            if "forward" in safe_action:
                end_y = max(center_y - arrow_length, 10)
                cv2.arrowedLine(
                    overlay_frame,
                    (center_x, center_y),
                    (center_x, end_y),
                    arrow_color,
                    arrow_thickness,
                )
            if "backward" in safe_action:
                end_y = min(center_y + arrow_length, height - 10)
                cv2.arrowedLine(
                    overlay_frame,
                    (center_x, center_y),
                    (center_x, end_y),
                    arrow_color,
                    arrow_thickness,
                )
            if (
                "left" in safe_action
                and "forward" not in safe_action
                and "backward" not in safe_action
            ):
                end_x = max(center_x - arrow_length, 10)
                cv2.arrowedLine(
                    overlay_frame,
                    (center_x, center_y),
                    (end_x, center_y),
                    arrow_color,
                    arrow_thickness,
                )
            if (
                "right" in safe_action
                and "forward" not in safe_action
                and "backward" not in safe_action
            ):
                end_x = min(center_x + arrow_length, width - 10)
                cv2.arrowedLine(
                    overlay_frame,
                    (center_x, center_y),
                    (end_x, center_y),
                    arrow_color,
                    arrow_thickness,
                )

            # 대각선 4방향 추가
            if safe_action == "left-forward":
                end_x = max(center_x - int(arrow_length * 0.7), 10)
                end_y = max(center_y - int(arrow_length * 0.7), 10)
                cv2.arrowedLine(
                    overlay_frame,
                    (center_x, center_y),
                    (end_x, end_y),
                    arrow_color,
                    arrow_thickness,
                )
            if safe_action == "right-forward":
                end_x = min(center_x + int(arrow_length * 0.7), width - 10)
                end_y = max(center_y - int(arrow_length * 0.7), 10)
                cv2.arrowedLine(
                    overlay_frame,
                    (center_x, center_y),
                    (end_x, end_y),
                    arrow_color,
                    arrow_thickness,
                )
            if safe_action == "left-backward":
                end_x = max(center_x - int(arrow_length * 0.7), 10)
                end_y = min(center_y + int(arrow_length * 0.7), height - 10)
                cv2.arrowedLine(
                    overlay_frame,
                    (center_x, center_y),
                    (end_x, end_y),
                    arrow_color,
                    arrow_thickness,
                )
            if safe_action == "right-backward":
                end_x = min(center_x + int(arrow_length * 0.7), width - 10)
                end_y = min(center_y + int(arrow_length * 0.7), height - 10)
                cv2.arrowedLine(
                    overlay_frame,
                    (center_x, center_y),
                    (end_x, end_y),
                    arrow_color,
                    arrow_thickness,
                )
        except:
            pass

        return overlay_frame

    except Exception as e:
        try:
            return frame.copy() if frame is not None else None
        except:
            return None


async def analyze_and_control(analyzer, controller, frame, prompt):
    """이미지 분석 후 제어 명령을 반환"""
    try:
        # 2단계 추론 분석 실행
        analysis_result = analyzer.analyze_two_stage(frame, prompt)
        
        # 2단계 추론 결과 추출
        action = analysis_result.get("action", "stop")
        confidence = analysis_result.get("confidence", "low")
        reason = analysis_result.get("reason", "")
        arrow_direction = analysis_result.get("arrow_direction", "unclear")
        total_time = analysis_result.get("total_time", 0)

        # 추론 과정 상세 출력
        print(f"\n🧠 === AI 추론 과정 ({total_time:.2f}초) ===")
        
        # Stage 1 결과
        stage1_result = analysis_result.get("stage1_result", {})
        stage1_time = analysis_result.get("stage1_time", 0)
        print(f"🎯 화살표 인식 ({stage1_time:.2f}초)")
        print(f"   결과: {arrow_direction}")
        if stage1_result.get("confidence"):
            print(f"   신뢰도: {stage1_result.get('confidence', 'unknown')}")
        
        # Stage 2 결과  
        stage2_result = analysis_result.get("stage2_result", {})
        stage2_time = analysis_result.get("stage2_time", 0)
        original_action = analysis_result.get("original_action", action)
        print(f"🚗 행동 결정 ({stage2_time:.2f}초)")
        print(f"   결과: {original_action}")
        if original_action != action:
            print(f"   후처리: {original_action} → {action}")
        print(f"   신뢰도: {confidence}")
        
        # 추론 이유 출력 및 디버깅
        stage2_reason = stage2_result.get("reason", "")
        print(f"🔍 디버그 - stage2_result 내용:")
        for key, value in stage2_result.items():
            if isinstance(value, str) and len(value) > 0:
                print(f"   {key}: {value[:100]}...")
        
        if reason and reason != "no reason" and reason.strip():
            if "불명확한 판단" in reason:
                print(f"⚠️ {reason}")
            else:
                print(f"💭 AI 판단: {reason}")
        elif stage2_reason and stage2_reason.strip():
            print(f"💭 AI 판단: {stage2_reason}")
        
        print("-" * 50)

        # stage2 결과에서 실제 reasoning 추출
        print(stage2_result)
        stage2_output = stage2_result.get("reason", "")
        if not stage2_output or stage2_output == "no reason":
            # stage2_result 전체에서 다른 필드들 확인
            for key in ["reasoning", "analysis", "explanation", "thought"]:
                if stage2_result.get(key):
                    stage2_output = stage2_result.get(key)
                    break
            else:
                stage2_output = f"화살표: {arrow_direction} → 액션: {action}"
        
        main_logger.info(f"🤖 최종 결과: {action} (이유: {stage2_output})")
        update_display_info(action, stage2_output, frame)
        
        return action, confidence
    except Exception as e:
        reason = f"분석 에러: {str(e)}"
        print(f"❌ 분석 실패: {reason}")
        main_logger.error(f"분석 오류: {e}")
        update_display_info("stop", reason, frame)
        return "stop", "low"


def process_gui_events():
    """메인 스레드에서 GUI 이벤트 처리"""
    global GUI_AVAILABLE

    if not GUI_AVAILABLE:
        return False

    try:
        # 큐에서 프레임 가져오기
        try:
            frame = frame_queue.get_nowait()
            cv2.imshow("RC Car Vision", frame)
        except queue.Empty:
            pass

        # 키 입력 처리
        key = cv2.waitKey(1) & 0xFF
        if key == 27 or key == ord("q"):  # ESC 또는 Q 키
            return False

        return True

    except cv2.error as e:
        print(f"⚠️ GUI 이벤트 처리 에러: {e}")
        GUI_AVAILABLE = False
        return False
    except Exception as e:
        print(f"⚠️ GUI 처리 예외: {e}")
        return True


async def main():
    """메인 비동기 함수 - 메인 스레드 GUI 지원"""
    global GUI_AVAILABLE

    # .env 파일 로드
    env_path = Path(__file__).parent / ".env"
    if env_path.exists():
        load_dotenv(dotenv_path=env_path)

    # 초기화
    webcam = Webcam()
    
    print("✅ 2단계 추론 분석기 사용 (gemini-2.5-pro + gemini-2.0-flash)")
    analyzer = TwoStageAnalyzer(
        stage1_model="gemini-2.5-pro",  # 화살표 방향 분석
        stage2_model="gemini-2.0-flash"  # 액션 결정
    )
    
    controller = RCCarController()

    # 마이크로비트 연결
    if not controller.connect():
        print("❌ 마이크로비트 연결 실패. 프로그램을 종료합니다.")
        return

    # 웹캠 연결
    try:
        webcam.connect()
    except Exception as e:
        print(f"❌ 웹캠 연결 실패: {e}")
        controller.disconnect()
        return

    print("✅ 마이크로비트 및 웹캠 연결 성공!")

    # 사용자 프롬프트 입력 (관찰 카메라 시점)
    print("📹 관찰 카메라 모드: 외부에서 RC카를 관찰하는 시점입니다")
    user_prompt = input(
        "🤖 어떤 조건으로 주행할까요? (예: '노란색 물체를 향해 이동', '선을 따라 이동')\n> "
    )

    # 영상 표시 방법 선택
    print("📺 실시간 영상 표시 방법을 선택하세요:")
    if platform.system() == "Darwin":
        print("1. OpenCV 창 (✅ 메인 스레드 GUI - 안정화)")
        print("2. 웹 브라우저")
        print("3. 표시 안함 (터미널만)")
        choice = input("선택 (1/2/3) [기본값: 1]: ").strip()
        if not choice:
            choice = "1"  # macOS에서 기본값을 개선된 GUI로
    else:
        print("1. OpenCV 창 (기본)")
        print("2. 웹 브라우저")
        print("3. 표시 안함 (터미널만)")
        choice = input("선택 (1/2/3) [기본값: 3]: ").strip()

    # GUI 창 초기화 (메인 스레드에서)
    gui_mode = False
    if choice == "1":
        try:
            cv2.namedWindow("RC Car Vision", cv2.WINDOW_AUTOSIZE)
            print("✅ OpenCV 창 생성 성공 (메인 스레드)")
            gui_mode = True
            GUI_AVAILABLE = True
        except Exception as e:
            print(f"❌ OpenCV 창 생성 실패: {e}")
            print("🔄 웹 브라우저 모드로 전환합니다...")
            try:
                from web_viewer import start_web_viewer

                web_t = threading.Thread(
                    target=lambda: start_web_viewer(8080), daemon=True
                )
                web_t.start()
                time.sleep(1)
                print("✅ 웹 브라우저 모드로 전환 완료")
            except ImportError:
                print("📝 터미널 모드로 실행합니다.")
            GUI_AVAILABLE = False
    elif choice == "2":
        try:
            from web_viewer import start_web_viewer

            web_t = threading.Thread(target=lambda: start_web_viewer(8080), daemon=True)
            web_t.start()
            time.sleep(1)
            print("✅ 웹 서버 시작 완료")
            print("🌐 브라우저에서 http://localhost:8080 을 열어주세요")
        except ImportError:
            print("❌ 웹 뷰어 모듈을 찾을 수 없습니다.")
            print("📝 터미널 로그만 표시합니다.")
    else:
        print("📝 터미널 로그만 표시합니다.")

    print(f"🎯 목표: {user_prompt}")
    print("🚗 순차적 자율 주행을 시작합니다... (Ctrl+C로 종료)")
    print("-" * 50)

    global previous_frame

    try:
        while True:
            # 1. 정지 및 이미지 캡처
            controller.send_command("0")  # 정지
            await asyncio.sleep(0.5)  # 안정화 대기

            frame = webcam.get_frame()
            if frame is None:
                await asyncio.sleep(1)
                continue

            # 2. 목적지 도달 여부 확인 (3번째 프레임부터)
            if previous_frame is not None:
                destination_check = analyzer.check_destination_reached(
                    previous_frame, frame, user_prompt
                )
                
                if destination_check.get("destination_reached", False):
                    confidence_level = destination_check.get("confidence", "low")
                    reason = destination_check.get("reason", "목적지 도달")
                    
                    # 매우 느슨한 종료 조건: 어떤 신뢰도든 도달했다고 판단되면 종료
                    print(f"🎯 목적지 도달 완료! (신뢰도: {confidence_level})")
                    print(f"📝 이유: {reason}")
                    print("🏁 자율 주행을 완료합니다.")
                    break
                else:
                    confidence_level = destination_check.get("confidence", "low")
                    reason = destination_check.get("reason", "목적지 미도달")
                    print(f"🚗 목적지 미도달 (신뢰도: {confidence_level})")
                    print(f"   이유: {reason}")
                    print("🚗 주행을 계속합니다...")

            # 3. 이미지 분석
            action, confidence = await analyze_and_control(
                analyzer, controller, frame, user_prompt
            )

            # 4. 이전 프레임 업데이트
            previous_frame = frame.copy()

            # 5. GUI 이벤트 처리 (메인 스레드에서)
            if gui_mode and GUI_AVAILABLE:
                if not process_gui_events():
                    print("🛑 GUI 창이 닫혔습니다.")
                    break

            # 6. (연속 정지 로직 제거됨)

            # 7. 분석 결과에 따라 이동
            command_number = COMMAND_TO_NUMBER.get(action)
            if command_number is not None:
                main_logger.info(f"📟 이동 명령 전송: {command_number} ({action})")
                controller.send_command(str(command_number))
            else:
                main_logger.info(f"⚠️ 알 수 없는 행동 '{action}' 수신. 정지합니다.")
                controller.send_command("0")

            # 8. 신뢰도에 따른 동작 시간 조절
            if confidence == "high":
                move_duration = 1.2  # 확실할 때는 더 길게
            elif confidence == "medium":
                move_duration = 0.8  # 중간
            else:  # low
                move_duration = 0.5  # 불확실할 때는 짧게
                if action != "stop":
                    print(f"⚠️  낮은 신뢰도로 인해 짧은 이동")

            print(
                f"⏱️ {move_duration}초 동안 {action} 실행 중... (신뢰도: {confidence})"
            )

            # GUI 모드에서는 이동 중에도 GUI 업데이트
            if gui_mode and GUI_AVAILABLE:
                end_time = time.time() + move_duration
                while time.time() < end_time:
                    if not process_gui_events():
                        print("🛑 GUI 창이 닫혔습니다.")
                        return
                    await asyncio.sleep(0.1)
            else:
                await asyncio.sleep(move_duration)

            print(f"✅ {action} 완료, 다음 분석 시작")

    except KeyboardInterrupt:
        print("\n🛑 사용자에 의해 프로그램이 중단되었습니다.")
    finally:
        # 종료 처리
        print("🔧 자원을 정리하고 프로그램을 종료합니다.")
        controller.send_command("0")  # 정지
        controller.disconnect()
        webcam.release()
        if GUI_AVAILABLE:
            cv2.destroyAllWindows()
        print("✅ 모든 자원 정리 완료.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        print(f"❌ 프로그램 실행 중 치명적인 오류 발생: {e}")
