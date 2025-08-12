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
    os.environ['OPENCV_AVFOUNDATION_SKIP_AUTH'] = '1'
    # Qt 백엔드 관련 설정 (더 안전한 설정)
    os.environ['QT_MAC_WANTS_LAYER'] = '1'
    os.environ['QT_LOGGING_RULES'] = '*.debug=false'
    # OpenCV 백엔드 우선순위 설정 (안정성 우선)
    os.environ['OPENCV_VIDEOIO_PRIORITY_MSMF'] = '0'
    os.environ['OPENCV_VIDEOIO_PRIORITY_DSHOW'] = '0'
    # GPU 가속 완전 비활성화 (안정성 개선)
    os.environ['OPENCV_OPENCL_RUNTIME'] = '0'
    os.environ['OPENCV_OPENCL_DEVICE'] = 'disabled'
    # 멀티스레드 관련 설정
    os.environ['OPENCV_IO_MAX_IMAGE_PIXELS'] = '1073741824'  # 1GB limit

    GUI_AVAILABLE = True
    print("✅ macOS OpenCV 설정 완료 (메인 스레드 GUI 모드)")
else:
    GUI_AVAILABLE = True

# 현재 파일의 상위 디렉터리를 sys.path에 추가하여 모듈 임포트
import sys
sys.path.append(str(Path(__file__).parent))

from webcam.webcam import Webcam
from llm.image_analyzer import LLMImageAnalyzer
from microbit.RCCarController import RCCarController

# 로깅 설정 - 중요한 정보만 표시
logging.basicConfig(level=logging.WARNING, format='%(asctime)s - %(levelname)s - %(message)s')

# 사용자 정의 로거 생성 (중요한 정보만 출력)
main_logger = logging.getLogger('MAIN')
main_logger.setLevel(logging.INFO)
handler = logging.StreamHandler()
handler.setFormatter(logging.Formatter('%(message)s'))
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
    "right-backward": 6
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
            "C:/Windows/Fonts/gulim.ttc",   # 굴림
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
        cv2.putText(img, str(text).encode('ascii', 'ignore').decode('ascii'), pos, 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        return img

# 전역 변수 - 시각화용 (메인 스레드 안전)
current_action = "stop"
current_reason = "초기화 중..."
display_frame = None
display_lock = threading.Lock()
frame_queue = queue.Queue(maxsize=5)  # 프레임을 메인 스레드로 전달하기 위한 큐

# === JSON 파싱 유틸 ===
def extract_first_json_object(text: str) -> str:
    """임의의 텍스트에서 첫 번째 JSON 객체만 추출"""
    start = text.find('{')
    end = text.rfind('}')
    if start == -1 or end == -1 or end <= start:
        raise ValueError("JSON braces not found")
    return text[start:end+1]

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
            
            cv2.rectangle(overlay_frame, (10, 10), (box_width, box_height), (0, 0, 0), -1)
            cv2.rectangle(overlay_frame, (10, 10), (box_width, box_height), (0, 255, 0), 2)
        except:
            pass
        
        try:
            # 액션 표시
            action_text = f"Action: {safe_action.upper()}"
            font_size = max(20, min(40, width // 20))
            overlay_frame = put_korean_text(overlay_frame, action_text, (20, 40), 
                                          font_size, (0, 255, 0))
        except:
            pass
        
        try:
            # 이유 표시
            max_chars = max(30, width // 10)
            if len(safe_reason) > max_chars:
                reason_lines = [safe_reason[i:i+max_chars] for i in range(0, len(safe_reason), max_chars)]
            else:
                reason_lines = [safe_reason]
            
            y_offset = 70
            font_size_small = max(16, min(24, width // 30))
            for line in reason_lines[:2]:
                if y_offset < height - 20:
                    overlay_frame = put_korean_text(overlay_frame, f"Reason: {line}", (20, y_offset), 
                                                   font_size_small, (255, 255, 255))
                    y_offset += 30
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
                cv2.arrowedLine(overlay_frame, (center_x, center_y), (center_x, end_y), arrow_color, arrow_thickness)
            if "backward" in safe_action:
                end_y = min(center_y + arrow_length, height - 10)
                cv2.arrowedLine(overlay_frame, (center_x, center_y), (center_x, end_y), arrow_color, arrow_thickness)
            if "left" in safe_action and "forward" not in safe_action and "backward" not in safe_action:
                end_x = max(center_x - arrow_length, 10)
                cv2.arrowedLine(overlay_frame, (center_x, center_y), (end_x, center_y), arrow_color, arrow_thickness)
            if "right" in safe_action and "forward" not in safe_action and "backward" not in safe_action:
                end_x = min(center_x + arrow_length, width - 10)
                cv2.arrowedLine(overlay_frame, (center_x, center_y), (end_x, center_y), arrow_color, arrow_thickness)
            
            # 대각선 4방향 추가
            if safe_action == "left-forward":
                end_x = max(center_x - int(arrow_length * 0.7), 10)
                end_y = max(center_y - int(arrow_length * 0.7), 10)
                cv2.arrowedLine(overlay_frame, (center_x, center_y), (end_x, end_y), arrow_color, arrow_thickness)
            if safe_action == "right-forward":
                end_x = min(center_x + int(arrow_length * 0.7), width - 10)
                end_y = max(center_y - int(arrow_length * 0.7), 10)
                cv2.arrowedLine(overlay_frame, (center_x, center_y), (end_x, end_y), arrow_color, arrow_thickness)
            if safe_action == "left-backward":
                end_x = max(center_x - int(arrow_length * 0.7), 10)
                end_y = min(center_y + int(arrow_length * 0.7), height - 10)
                cv2.arrowedLine(overlay_frame, (center_x, center_y), (end_x, end_y), arrow_color, arrow_thickness)
            if safe_action == "right-backward":
                end_x = min(center_x + int(arrow_length * 0.7), width - 10)
                end_y = min(center_y + int(arrow_length * 0.7), height - 10)
                cv2.arrowedLine(overlay_frame, (center_x, center_y), (end_x, end_y), arrow_color, arrow_thickness)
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
        analysis_result = await analyzer.analyze(frame, prompt)
        
        # 1차 파싱 시도 (깨끗한 JSON 기대)
        try:
            clean_result = analysis_result.strip()
            # 코드펜스 제거
            if clean_result.startswith("```json"):
                clean_result = clean_result[7:]
            if clean_result.startswith("```"):
                clean_result = clean_result[3:]
            if clean_result.endswith("```"):
                clean_result = clean_result[:-3]
            clean_result = clean_result.strip()

            # 중괄호 기반 추출 시도
            if not (clean_result.startswith('{') and clean_result.endswith('}')):
                clean_result = extract_first_json_object(clean_result)
            
            analysis_data = json.loads(clean_result)
        except Exception:
            # 2차 재시도: 더 엄격한 지시 재전송
            retry_instruction = prompt + "\n\nIMPORTANT: Return a SINGLE JSON object only. Do not include any commentary."
            retry_result = await analyzer.analyze(frame, retry_instruction)
            retry_text = retry_result.strip()
            try:
                if retry_text.startswith("```json"):
                    retry_text = retry_text[7:]
                if retry_text.startswith("```"):
                    retry_text = retry_text[3:]
                if retry_text.endswith("```"):
                    retry_text = retry_text[:-3]
                retry_text = retry_text.strip()
                if not (retry_text.startswith('{') and retry_text.endswith('}')):
                    retry_text = extract_first_json_object(retry_text)
                analysis_data = json.loads(retry_text)
            except Exception as e2:
                reason = f"JSON 파싱 실패 - 응답 일부: {retry_text[:120]}..."
                update_display_info("stop", reason, frame)
                main_logger.info(f"🤖 분석 결과: stop (이유: {reason})")
                return "stop"

        action = analysis_data.get("action", "stop")
        
        # CoT 추론 단계별 정보 추출 (체크리스트 기반 화살표 분석)
        step1_observation = analysis_data.get("step1_observation", "")
        step2a_arrow_detection = analysis_data.get("step2a_arrow_detection", "")
        step2b_tip_identification = analysis_data.get("step2b_tip_identification", "")
        step2c_direction_determination = analysis_data.get("step2c_direction_determination", "")
        step2d_verification_checklist = analysis_data.get("step2d_verification_checklist", {})
        step2_arrow_direction = analysis_data.get("step2_arrow_direction", "")
        step3_target_relative = analysis_data.get("step3_target_relative", "")
        step4_reasoning = analysis_data.get("step4_reasoning", "")
        
        # reason은 step4_reasoning을 사용 (새 프롬프트 형식)
        reason = step4_reasoning if step4_reasoning else "추론 정보 없음"
        
        # 8방향 화살표 정보
        arrow_direction = analysis_data.get("arrow_direction", "unclear")
        # 6방향 상대 위치 정보
        target_relative_position = analysis_data.get("target_relative_position", "unclear")
        # RC카 위치 (화살표 위치와 동일)
        rc_car_position = analysis_data.get("rc_car_position", "unclear")
        target_position = analysis_data.get("target_position", "unclear")
        
        # CoT 상세 분석 로그 (체크리스트 기반 화살표 분석)
        print(f"\n🧠 === 체크리스트 기반 화살표 분석 결과 ===")
        print(f"👀 1단계 - 관찰: {step1_observation}")
        print(f"🔍 2A단계 - 화살표 탐지: {step2a_arrow_detection}")
        print(f"📍 2B단계 - TIP 식별: {step2b_tip_identification}")
        print(f"📏 2C단계 - 방향 결정: {step2c_direction_determination}")
        
        # 체크리스트 결과 상세 표시
        if step2d_verification_checklist:
            print(f"✅ 2D단계 - 검증 체크리스트:")
            visual_check = step2d_verification_checklist.get("visual_check", "")
            edge_check = step2d_verification_checklist.get("edge_check", "")
            movement_check = step2d_verification_checklist.get("movement_check", "")
            consistency_check = step2d_verification_checklist.get("consistency_check", "")
            confidence_check = step2d_verification_checklist.get("confidence_check", "")
            
            print(f"   📋 시각 확인: {visual_check}")
            print(f"   📋 모서리 확인: {edge_check}")
            print(f"   📋 움직임 확인: {movement_check}")
            print(f"   📋 일관성 확인: {consistency_check}")
            print(f"   📋 확신도 확인: {confidence_check}")
        
        print(f"🎯 2단계 - 최종 화살표 방향: {step2_arrow_direction}")
        print(f"📍 3단계 - 타겟 상대위치: {step3_target_relative}")
        print(f"🧮 4단계 - 추론: {step4_reasoning}")
        print(f"=" * 70)
        print(f"🎯 화살표 방향: {arrow_direction}")
        print(f"📍 RC카 위치: {rc_car_position}")
        print(f"🎯 타겟 위치: {target_position}")
        print(f"🔄 타겟 상대위치: {target_relative_position}")
        print(f"🚗 최종 행동: {action}")
        print(f"💭 이유: {reason}")
        print(f"=" * 70)
        
        # 화살표 방향 검증 로그 추가
        print(f"🔍 === 화살표 방향 상세 검증 ===")
        
        # 각 단계별 검증
        if step2a_arrow_detection:
            if "clearly see" in step2a_arrow_detection.lower():
                print(f"✅ 2A - 화살표 탐지: 성공")
            else:
                print(f"⚠️ 2A - 화살표 탐지: 문제 가능성")
            print(f"   📝 {step2a_arrow_detection}")
        
        if step2b_tip_identification:
            if "tip" in step2b_tip_identification.lower() or "point" in step2b_tip_identification.lower():
                print(f"✅ 2B - TIP 식별: 성공")
            else:
                print(f"⚠️ 2B - TIP 식별: 불분명")
            print(f"   📝 {step2b_tip_identification}")
        
        if step2c_direction_determination:
            print(f"✅ 2C - 방향 결정:")
            print(f"   📝 {step2c_direction_determination}")
        
        if step2d_verification_checklist:
            print(f"✅ 2D - 검증 체크리스트:")
            print(f"   📋 시각 확인: {visual_check}")
            print(f"   📋 모서리 확인: {edge_check}")
            print(f"   📋 움직임 확인: {movement_check}")
            print(f"   📋 일관성 확인: {consistency_check}")
            print(f"   📋 확신도 확인: {confidence_check}")
        
        # 최종 방향 검증 (체크리스트 기반)
        if arrow_direction == "unclear" or "not clearly visible" in str(step2_arrow_direction):
            print(f"⚠️  최종 화살표 인식 실패: {step2_arrow_direction}")
            print(f"💡 문제점 진단:")
            print(f"   1. 화살표가 실제로 보이지 않음")
            print(f"   2. 화살표 크기가 너무 작음")
            print(f"   3. 빨간색이 불분명함")
            print(f"   4. 각도나 조명 문제")
        elif arrow_direction in ["up", "down", "left", "right", "up-left", "up-right", "down-left", "down-right"]:
            print(f"✅ 최종 방향 인식 성공: {arrow_direction}")
            
            # 체크리스트 검증 결과 분석
            if step2d_verification_checklist:
                checklist_issues = []
                if visual_check.lower() != "yes":
                    checklist_issues.append("시각 확인 실패")
                if edge_check.lower() not in ["top", "bottom", "left", "right"]:
                    checklist_issues.append("모서리 확인 모호")
                if movement_check.lower() not in ["up", "down", "left", "right"]:
                    checklist_issues.append("움직임 확인 모호")
                if consistency_check.lower() != "yes":
                    checklist_issues.append("일관성 확인 실패")
                if confidence_check.lower() != "yes":
                    checklist_issues.append("확신도 부족")
                
                if checklist_issues:
                    print(f"⚠️  체크리스트 문제점: {', '.join(checklist_issues)}")
                    print(f"💡 이 문제들이 방향 오인식을 일으킬 수 있습니다")
                else:
                    print(f"✅ 모든 체크리스트 항목 통과")
            
            # 실제 이미지와 대조해서 확인할 수 있도록 도움말 제공
            print(f"💡 검증 방법:")
            print(f"   1. RC카 위 빨간 화살표의 삼각형 끝(tip) 확인")
            print(f"   2. 삼각형 끝이 실제로 {arrow_direction} 방향을 가리키는지 확인")
            print(f"   3. 만약 다르다면 LLM이 tip을 잘못 식별했을 가능성")
            if step2d_verification_checklist:
                print(f"   4. 체크리스트 결과: 모서리={edge_check}, 움직임={movement_check}")
        else:
            print(f"❌ 잘못된 방향 형식: {arrow_direction}")
            print(f"⚠️ 8방향 중 하나여야 함: up, down, left, right, up-left, up-right, down-left, down-right")
        
        print(f"=" * 70)
        
        # 요약 정보 로깅
        main_logger.info(f"🎯 종합 결론:")
        main_logger.info(f"   RC카 위치: {rc_car_position}")
        main_logger.info(f"   목표 화면위치: {target_position}")
        main_logger.info(f"   화살표 방향: {arrow_direction}")
        main_logger.info(f"   방향 관계: {target_relative_position}")
        main_logger.info(f"   선택된 행동: {action}")
        
        # 상세 이유 생성 (종합 정보 포함)
        detailed_reason = f"{reason} | RC위치:{rc_car_position} | 화살표:{arrow_direction} | 관계:{target_relative_position}"
        
        update_display_info(action, detailed_reason, frame)
        main_logger.info(f"🤖 최종 결과: {action} (이유: {reason})")
        return action
    except Exception as e:
        reason = f"분석 에러 - {str(e)[:50]}..."
        update_display_info("stop", reason, frame)
        main_logger.info(f"🤖 분석 결과: stop (이유: {reason})")
        return "stop"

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
        if key == 27 or key == ord('q'):  # ESC 또는 Q 키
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
    env_path = Path(__file__).parent.parent.parent / '.env'
    if env_path.exists():
        load_dotenv(dotenv_path=env_path)

    # 초기화
    webcam = Webcam()
    analyzer = LLMImageAnalyzer()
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
    user_prompt = input("🤖 Driving goal? (e.g., 'move toward the red arrow target', 'follow the line') / 주행 목표를 입력하세요\n> ")
    
    # 영상 표시 방법 선택
    print("📺 실시간 영상 표시 방법을 선택하세요:")
    if platform.system() == "Darwin":
        print("1. OpenCV 창 (✅ 메인 스레드 GUI - 안정화)")
        print("2. 웹 브라우저")  
        print("3. 표시 안함 (터미널만)")
        choice = input("선택 (1/2/3) [기본값: 1]: ").strip()
        if not choice:
            choice = '1'  # macOS에서 기본값을 개선된 GUI로
    else:
        print("1. OpenCV 창 (기본)")
        print("2. 웹 브라우저")  
        print("3. 표시 안함 (터미널만)")
        choice = input("선택 (1/2/3) [기본값: 3]: ").strip()

    # GUI 창 초기화 (메인 스레드에서)
    gui_mode = False
    if choice == '1':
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
                web_t = threading.Thread(target=lambda: start_web_viewer(8080), daemon=True)
                web_t.start()
                time.sleep(1)
                print("✅ 웹 브라우저 모드로 전환 완료")
            except ImportError:
                print("📝 터미널 모드로 실행합니다.")
            GUI_AVAILABLE = False
    elif choice == '2':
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

    consecutive_stops = 0  # 연속 정지 카운터
    max_consecutive_stops = 3  # 최대 연속 정지 횟수
    
    try:
        while True:
            # 1. 정지 및 이미지 캡처
            controller.send_command("0") # 정지
            await asyncio.sleep(0.5) # 안정화 대기
            
            frame = webcam.get_frame()
            if frame is None:
                await asyncio.sleep(1)
                continue

            # 2. 이미지 분석
            action = await analyze_and_control(analyzer, controller, frame, user_prompt)
            
            # 방향 추적 업데이트
            analyzer.update_movement_history(action)
            
            # 3. GUI 이벤트 처리 (메인 스레드에서)
            if gui_mode and GUI_AVAILABLE:
                if not process_gui_events():
                    print("🛑 GUI 창이 닫혔습니다.")
                    break
            
            # 4. 연속 정지 감지 및 처리
            if action == "stop":
                consecutive_stops += 1
                if consecutive_stops >= max_consecutive_stops:
                    print(f"🎯 목표 달성! {consecutive_stops}번 연속 정지로 목표에 도달한 것으로 판단됩니다.")
                    print("🏁 주행을 완료합니다.")
                    break
            else:
                consecutive_stops = 0  # 다른 동작이면 카운터 리셋
            
            # 5. 분석 결과에 따라 이동
            command_number = COMMAND_TO_NUMBER.get(action)
            if command_number is not None:
                main_logger.info(f"📟 이동 명령 전송: {command_number} ({action})")
                controller.send_command(str(command_number))
            else:
                main_logger.info(f"⚠️ 알 수 없는 행동 '{action}' 수신. 정지합니다.")
                controller.send_command("0")

            # 6. 일정 시간 동안 이동
            move_duration = 1.0 if action != "stop" else 0.5  # stop일 때는 더 짧은 대기
            print(f"⏱️ {move_duration}초 동안 {action} 실행 중...")
            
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
        controller.send_command("0") # 정지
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