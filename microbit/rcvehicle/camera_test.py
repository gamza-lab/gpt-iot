import cv2
import logging
import os

# 로깅 설정
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_camera(camera_url=None):
    """카메라 연결 테스트"""
    cap = None
    try:
        if camera_url:
            logger.info(f"DroidCam 연결 시도: {camera_url}")
            cap = cv2.VideoCapture(camera_url)
        else:
            logger.info("로컬 카메라 연결 시도")
            cap = cv2.VideoCapture(0)
            
        if not cap.isOpened():
            logger.error("카메라 연결 실패")
            return False
            
        logger.info("카메라 연결 성공")
        
        # 프레임 읽기 테스트
        ret, frame = cap.read()
        if not ret:
            logger.error("프레임 읽기 실패")
            return False
            
        logger.info("프레임 읽기 성공")
        
        # 창 생성
        cv2.namedWindow('Camera Test', cv2.WINDOW_NORMAL)
        
        # 5초 동안 프레임 표시
        logger.info("5초 동안 카메라 영상 표시")
        for _ in range(150):  # 150 frames (약 5초)
            ret, frame = cap.read()
            if not ret:
                logger.error("프레임 읽기 실패")
                break
                
            cv2.imshow('Camera Test', frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
                
        return True
        
    except Exception as e:
        logger.error(f"오류 발생: {e}", exc_info=True)
        return False
        
    finally:
        if cap:
            cap.release()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    # DroidCam URL
    droidcam_url = "http://192.168.35.209:4747/video"
    
    # DroidCam 테스트
    logger.info("DroidCam 테스트 시작")
    if not test_camera(droidcam_url):
        logger.warning("DroidCam 연결 실패. 로컬 카메라로 시도합니다.")
        # 로컬 카메라 테스트
        test_camera() 