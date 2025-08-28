#!/usr/bin/env python3
"""
RC Car Prompt Evaluation System
CSV 테스트 데이터를 이용한 이미지 분석 프롬프트 성능 평가
"""

import asyncio
import csv
import json
import os
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import cv2
import numpy as np
from dataclasses import dataclass
from collections import defaultdict

# 현재 디렉터리를 sys.path에 추가
sys.path.append(str(Path(__file__).parent))

from llm.image_analyzer import LLMImageAnalyzer

def calculate_action_score(expected: str, actual: str) -> float:
    """
    액션 간 유사도에 따른 점수 계산
    - 완전 일치: 100점
    - 인접한 방향: 50점
    - 전혀 다름: 0점
    """
    if expected == actual:
        return 100.0
    
    # 방향 매핑 (8방향 + stop)
    direction_groups = {
        'forward': ['forward', 'left-forward', 'right-forward'],
        'backward': ['backward', 'left-backward', 'right-backward'],
        'left-forward': ['left-forward', 'forward', 'backward'],  # forward와 인접
        'right-forward': ['right-forward', 'forward', 'backward'],  # forward와 인접
        'left-backward': ['left-backward', 'backward', 'forward'],  # backward와 인접
        'right-backward': ['right-backward', 'backward', 'forward'],  # backward와 인접
        'stop': ['stop']  # stop은 인접 없음
    }
    
    # 인접 관계 정의 (양방향)
    adjacent_pairs = [
        ('forward', 'left-forward'),
        ('forward', 'right-forward'),
        ('backward', 'left-backward'),
        ('backward', 'right-backward'),
        ('left-forward', 'left-backward'),  # 좌측 방향들
        ('right-forward', 'right-backward'),  # 우측 방향들
    ]
    
    # 인접한 방향인지 확인
    for pair in adjacent_pairs:
        if (expected in pair and actual in pair) or (actual in pair and expected in pair):
            return 50.0
    
    # 반대 방향 관계 (약간의 점수)
    opposite_pairs = [
        ('forward', 'backward'),
        ('left-forward', 'right-backward'),
        ('right-forward', 'left-backward'),
    ]
    
    for pair in opposite_pairs:
        if (expected in pair and actual in pair) or (actual in pair and expected in pair):
            return 25.0  # 반대 방향은 25점
    
    return 0.0  # 완전히 다른 경우

@dataclass
class TestCase:
    """테스트 케이스 데이터 클래스"""
    image_path: str
    prompt: str
    expected_action: str
    actual_action: Optional[str] = None
    confidence: Optional[str] = None
    analysis_result: Optional[Dict] = None
    processing_time: Optional[float] = None
    success: bool = False
    score: float = 0.0  # 부분 점수 (0-100)

class PromptEvaluator:
    """프롬프트 성능 평가 클래스"""
    
    def __init__(self, test_data_path: str = "test/test.csv", test_images_dir: str = "test/"):
        self.test_data_path = Path(test_data_path)
        self.test_images_dir = Path(test_images_dir)
        self.analyzer = None
        self.test_cases: List[TestCase] = []
        self.start_time = time.strftime('%Y%m%d_%H%M%S')  # 실행 시작 시간 저장
        self.prompt_info = None  # 사용된 프롬프트 정보 저장
        self.results = {
            'total_tests': 0,
            'successful_tests': 0,
            'failed_tests': 0,
            'accuracy': 0.0,
            'avg_score': 0.0,  # 평균 점수 추가
            'avg_processing_time': 0.0,
            'confidence_distribution': defaultdict(int),
            'action_accuracy': defaultdict(lambda: {'correct': 0, 'total': 0, 'avg_score': 0.0}),
            'error_analysis': []
        }
        
    def load_test_data(self) -> bool:
        """CSV 파일에서 테스트 데이터 로드"""
        try:
            if not self.test_data_path.exists():
                print(f"❌ 테스트 데이터 파일을 찾을 수 없습니다: {self.test_data_path}")
                return False
            
            self.test_cases = []
            with open(self.test_data_path, 'r', encoding='utf-8') as file:
                reader = csv.DictReader(file)
                for row in reader:
                    # CSV에서 빈 행 건너뛰기
                    if not row.get('path') or not row.get('path').strip():
                        continue
                        
                    # 이미지 경로 처리
                    image_path = row['path'].strip()
                    if image_path.startswith('./'):
                        image_path = image_path[2:]
                    
                    full_image_path = self.test_images_dir / image_path
                    
                    test_case = TestCase(
                        image_path=str(full_image_path),
                        prompt=row['prompt'].strip().strip('"'),
                        expected_action=row['action'].strip()
                    )
                    self.test_cases.append(test_case)
            
            print(f"✅ {len(self.test_cases)}개의 테스트 케이스를 로드했습니다.")
            return True
            
        except Exception as e:
            print(f"❌ 테스트 데이터 로드 실패: {e}")
            return False
    
    def validate_test_images(self) -> List[str]:
        """테스트 이미지 파일 존재 여부 확인"""
        missing_images = []
        
        for test_case in self.test_cases:
            if not Path(test_case.image_path).exists():
                missing_images.append(test_case.image_path)
        
        if missing_images:
            print(f"⚠️ {len(missing_images)}개의 이미지 파일을 찾을 수 없습니다:")
            for img in missing_images[:5]:  # 최대 5개까지만 표시
                print(f"   - {img}")
            if len(missing_images) > 5:
                print(f"   ... 그리고 {len(missing_images) - 5}개 더")
        
        return missing_images
    
    async def initialize_analyzer(self) -> bool:
        """이미지 분석기 초기화"""
        try:
            self.analyzer = LLMImageAnalyzer()
            
            # 프롬프트 정보 수집
            from llm.image_analyzer import SYSTEM_PROMPT
            self.prompt_info = {
                'model_name': self.analyzer.model.model_name if hasattr(self.analyzer.model, 'model_name') else 'gemini-2.5-flash-lite',
                'system_prompt_length': len(SYSTEM_PROMPT),
                'full_system_prompt': SYSTEM_PROMPT
            }
            
            print("✅ LLM 이미지 분석기 초기화 완료")
            print(f"📝 사용 모델: {self.prompt_info['model_name']}")
            print(f"📏 시스템 프롬프트 길이: {self.prompt_info['system_prompt_length']}자")
            return True
        except Exception as e:
            print(f"❌ LLM 분석기 초기화 실패: {e}")
            print("💡 GOOGLE_API_KEY 환경 변수가 설정되어 있는지 확인하세요.")
            return False
    
    async def run_single_test(self, test_case: TestCase) -> bool:
        """단일 테스트 케이스 실행"""
        try:
            # 이미지 로드
            if not Path(test_case.image_path).exists():
                print(f"⚠️ 이미지 파일 없음: {test_case.image_path}")
                return False
            
            frame = cv2.imread(test_case.image_path)
            if frame is None:
                print(f"⚠️ 이미지 로드 실패: {test_case.image_path}")
                return False
            
            print(f"🔍 분석 중: {Path(test_case.image_path).name} | 프롬프트: {test_case.prompt}")
            
            # 시간 측정 시작
            start_time = time.time()
            
            # LLM 분석 실행
            analysis_result = await self.analyzer.analyze(frame, test_case.prompt)
            
            # 처리 시간 계산
            test_case.processing_time = time.time() - start_time
            
            # API 제한 방지를 위한 지연 (1초 대기)
            await asyncio.sleep(1)
            
            # JSON 파싱
            try:
                # JSON 응답 정리
                clean_result = analysis_result.strip()
                if clean_result.startswith("```json"):
                    clean_result = clean_result[7:]
                if clean_result.startswith("```"):
                    clean_result = clean_result[3:]
                if clean_result.endswith("```"):
                    clean_result = clean_result[:-3]
                clean_result = clean_result.strip()
                
                analysis_data = json.loads(clean_result)
                test_case.analysis_result = analysis_data
                test_case.actual_action = analysis_data.get("action", "unknown")
                test_case.confidence = analysis_data.get("confidence", "low")
                
                # 점수 계산 (부분 점수 포함)
                test_case.score = calculate_action_score(test_case.expected_action, test_case.actual_action)
                test_case.success = (test_case.score == 100.0)  # 완전 일치만 성공으로 간주
                
                # 결과 표시 (점수에 따른 이모지)
                if test_case.score == 100.0:
                    result_symbol = "✅"
                elif test_case.score >= 50.0:
                    result_symbol = "🟡"  # 부분 점수
                elif test_case.score >= 25.0:
                    result_symbol = "🟠"  # 반대 방향
                else:
                    result_symbol = "❌"  # 완전 틀림
                
                print(f"   {result_symbol} 예측: {test_case.actual_action} | 정답: {test_case.expected_action} | 점수: {test_case.score:.0f}점 | 신뢰도: {test_case.confidence} | 시간: {test_case.processing_time:.2f}s")
                
                return True
                
            except json.JSONDecodeError as e:
                print(f"   ❌ JSON 파싱 실패: {e}")
                print(f"   원본 응답: {analysis_result[:100]}...")
                test_case.actual_action = "parse_error"
                test_case.success = False
                return False
                
        except Exception as e:
            print(f"   ❌ 테스트 실행 실패: {e}")
            test_case.success = False
            return False
    
    async def run_all_tests(self, max_tests: Optional[int] = None) -> None:
        """모든 테스트 케이스 실행"""
        print(f"\n🚀 테스트 실행 시작...")
        print(f"📊 총 {len(self.test_cases)}개 테스트 케이스")
        
        if max_tests:
            test_cases_to_run = self.test_cases[:max_tests]
            print(f"🎯 최대 {max_tests}개 테스트만 실행")
        else:
            test_cases_to_run = self.test_cases
        
        print("-" * 70)
        
        successful_count = 0
        total_processing_time = 0.0
        
        for i, test_case in enumerate(test_cases_to_run, 1):
            print(f"\n[{i}/{len(test_cases_to_run)}]", end=" ")
            
            success = await self.run_single_test(test_case)
            if success and test_case.success:
                successful_count += 1
            
            if test_case.processing_time:
                total_processing_time += test_case.processing_time
            
            # 진행률 표시
            if i % 5 == 0 or i == len(test_cases_to_run):
                accuracy = (successful_count / i) * 100
                avg_time = total_processing_time / i
                print(f"\n📈 중간 결과: {successful_count}/{i} ({accuracy:.1f}%) | 평균 시간: {avg_time:.2f}s")
        
        print(f"\n✅ 모든 테스트 완료!")
    
    def calculate_results(self) -> None:
        """결과 통계 계산"""
        self.results['total_tests'] = len(self.test_cases)
        self.results['successful_tests'] = sum(1 for tc in self.test_cases if tc.success)
        self.results['failed_tests'] = self.results['total_tests'] - self.results['successful_tests']
        
        if self.results['total_tests'] > 0:
            self.results['accuracy'] = (self.results['successful_tests'] / self.results['total_tests']) * 100
            # 평균 점수 계산
            total_score = sum(tc.score for tc in self.test_cases if tc.score is not None)
            self.results['avg_score'] = total_score / self.results['total_tests']
        
        # 처리 시간 통계
        processing_times = [tc.processing_time for tc in self.test_cases if tc.processing_time]
        if processing_times:
            self.results['avg_processing_time'] = sum(processing_times) / len(processing_times)
        
        # 신뢰도 분포
        for test_case in self.test_cases:
            if test_case.confidence:
                self.results['confidence_distribution'][test_case.confidence] += 1
        
        # 액션별 정확도 및 평균 점수
        action_scores = defaultdict(list)
        for test_case in self.test_cases:
            if test_case.expected_action and test_case.actual_action:
                action = test_case.expected_action
                self.results['action_accuracy'][action]['total'] += 1
                if test_case.success:
                    self.results['action_accuracy'][action]['correct'] += 1
                action_scores[action].append(test_case.score)
        
        # 액션별 평균 점수 계산
        for action, scores in action_scores.items():
            if scores:
                self.results['action_accuracy'][action]['avg_score'] = sum(scores) / len(scores)
        
        # 오류 분석
        for test_case in self.test_cases:
            if not test_case.success:
                error_info = {
                    'image': Path(test_case.image_path).name,
                    'prompt': test_case.prompt,
                    'expected': test_case.expected_action,
                    'actual': test_case.actual_action,
                    'confidence': test_case.confidence
                }
                self.results['error_analysis'].append(error_info)
    
    def print_detailed_results(self) -> None:
        """상세 결과 출력"""
        print("\n" + "="*70)
        print("📊 테스트 결과 상세 분석")
        print("="*70)
        
        # 전체 성능
        print(f"\n🎯 전체 성능:")
        print(f"   총 테스트: {self.results['total_tests']}개")
        print(f"   완전 정답: {self.results['successful_tests']}개")
        print(f"   불완전/오답: {self.results['failed_tests']}개")
        print(f"   정확도 (완전 일치): {self.results['accuracy']:.2f}%")
        print(f"   평균 점수 (부분 점수 포함): {self.results['avg_score']:.1f}점")
        print(f"   평균 처리 시간: {self.results['avg_processing_time']:.2f}초")
        
        # 신뢰도 분포
        print(f"\n🎭 신뢰도 분포:")
        total_confidence = sum(self.results['confidence_distribution'].values())
        for confidence, count in sorted(self.results['confidence_distribution'].items()):
            percentage = (count / total_confidence * 100) if total_confidence > 0 else 0
            print(f"   {confidence}: {count}개 ({percentage:.1f}%)")
        
        # 액션별 정확도 및 점수
        print(f"\n🎮 액션별 성능:")
        for action, stats in sorted(self.results['action_accuracy'].items()):
            if stats['total'] > 0:
                accuracy = (stats['correct'] / stats['total']) * 100
                avg_score = stats.get('avg_score', 0.0)
                print(f"   {action}: 완전정답 {stats['correct']}/{stats['total']} ({accuracy:.1f}%) | 평균점수 {avg_score:.1f}점")
        
        # 주요 오류 패턴
        if self.results['error_analysis']:
            print(f"\n❌ 주요 오류 사례 (최대 10개):")
            for i, error in enumerate(self.results['error_analysis'][:10], 1):
                print(f"   {i}. {error['image']}")
                print(f"      프롬프트: {error['prompt']}")
                print(f"      예상: {error['expected']} → 실제: {error['actual']}")
                print(f"      신뢰도: {error['confidence']}")
                print()
    
    def save_results_to_file(self, output_file: str = None) -> None:
        """결과를 파일로 저장"""
        try:
            # 파일명 자동 생성 (시간 + 모델명 포함)
            if output_file is None:
                model_name = self.prompt_info.get('model_name', 'unknown') if self.prompt_info else 'unknown'
                model_name = model_name.replace('/', '_').replace('-', '_')  # 파일명에 안전한 문자로 변경
                output_file = f"./results/test_results_{self.start_time}_{model_name}.json"
            
            # 테스트 케이스 데이터를 딕셔너리로 변환
            test_cases_data = []
            for tc in self.test_cases:
                test_cases_data.append({
                    'image_path': tc.image_path,
                    'prompt': tc.prompt,
                    'expected_action': tc.expected_action,
                    'actual_action': tc.actual_action,
                    'confidence': tc.confidence,
                    'processing_time': tc.processing_time,
                    'success': tc.success,
                    'score': tc.score,  # 점수 추가
                    'analysis_result': tc.analysis_result
                })
            
            output_data = {
                'test_info': {
                    'start_time': self.start_time,
                    'end_time': time.strftime('%Y%m%d_%H%M%S'),
                    'test_data_file': str(self.test_data_path),
                    'test_images_dir': str(self.test_images_dir)
                },
                'prompt_info': self.prompt_info,  # 프롬프트 정보 추가
                'test_summary': self.results,
                'test_cases': test_cases_data,
                'timestamp': time.strftime('%Y-%m-%d %H:%M:%S')
            }
            
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(output_data, f, indent=2, ensure_ascii=False)
            
            print(f"\n💾 결과가 {output_file}에 저장되었습니다.")
            print(f"📄 파일 정보:")
            print(f"   - 실행 시간: {self.start_time}")
            print(f"   - 사용 모델: {self.prompt_info.get('model_name', 'unknown') if self.prompt_info else 'unknown'}")
            print(f"   - 프롬프트 길이: {self.prompt_info.get('system_prompt_length', 0) if self.prompt_info else 0}자")
            
        except Exception as e:
            print(f"❌ 결과 저장 실패: {e}")

async def main():
    """메인 함수"""
    print("🧪 RC Car Prompt Evaluation System")
    print("=" * 50)
    
    # 평가기 초기화
    evaluator = PromptEvaluator()
    
    # 1. 테스트 데이터 로드
    if not evaluator.load_test_data():
        print("❌ 테스트 데이터 로드 실패. 프로그램을 종료합니다.")
        return
    
    # 2. 이미지 파일 검증
    missing_images = evaluator.validate_test_images()
    if missing_images:
        response = input(f"\n⚠️ {len(missing_images)}개의 이미지가 누락되었습니다. 계속 진행하시겠습니까? (y/n): ")
        if response.lower() != 'y':
            print("❌ 사용자에 의해 중단되었습니다.")
            return
    
    # 3. LLM 분석기 초기화
    if not await evaluator.initialize_analyzer():
        print("❌ LLM 분석기 초기화 실패. 프로그램을 종료합니다.")
        return
    
    # 4. 테스트 실행 옵션
    print(f"\n🎯 테스트 실행 옵션:")
    print(f"1. 전체 테스트 실행 ({len(evaluator.test_cases)}개)")
    print(f"2. 일부 테스트만 실행 (개수 지정)")
    print(f"3. 빠른 테스트 (5개만)")
    
    choice = input("선택 (1/2/3) [기본값: 3]: ").strip()
    
    max_tests = None
    if choice == "1":
        max_tests = None
    elif choice == "2":
        try:
            max_tests = int(input("실행할 테스트 개수: "))
        except ValueError:
            max_tests = 5
    else:  # 기본값 또는 "3"
        max_tests = 5
    
    # 5. 테스트 실행
    try:
        await evaluator.run_all_tests(max_tests)
    except KeyboardInterrupt:
        print("\n🛑 사용자에 의해 중단되었습니다.")
        return
    
    # 6. 결과 분석 및 출력
    evaluator.calculate_results()
    evaluator.print_detailed_results()
    
    # 7. 결과 저장 여부 확인
    save_results = input("\n💾 결과를 파일로 저장하시겠습니까? (y/n) [기본값: y]: ").strip()
    if save_results.lower() != 'n':
        evaluator.save_results_to_file()
    
    print("\n✅ 평가 완료!")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        print(f"❌ 프로그램 실행 중 오류 발생: {e}")
