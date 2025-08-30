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
from llm.two_stage_analyzer import TwoStageAnalyzer

def calculate_action_score(expected: str, actual: str) -> float:
    """
    액션 간 유사도에 따른 점수 계산 (8방향 기반, 0-1 스케일)
    - 완전 일치: 1.0
    - 인접한 방향: 0.8
    - 나머지: 0.0
    
    8방향 액션 시계방향: forward → right-forward → right → right-backward → backward → left-backward → left → left-forward
    """
    if expected == actual:
        return 1.0
    
    # 8방향 기반 액션 인접 관계 (시계방향 기준, 45도 차이)
    adjacent_pairs = [
        # 시계방향으로 인접한 관계들 (45도 차이)
        ('forward', 'right-forward'),         # 0° → 45°
        ('right-forward', 'right'),           # 45° → 90°
        ('right', 'right-backward'),          # 90° → 135°
        ('right-backward', 'backward'),       # 135° → 180°
        ('backward', 'left-backward'),        # 180° → 225°
        ('left-backward', 'left'),            # 225° → 270°
        ('left', 'left-forward'),             # 270° → 315°
        ('left-forward', 'forward'),          # 315° → 0° (원형)
    ]
    
    # 인접한 액션인지 확인 (양방향)
    for pair in adjacent_pairs:
        if (expected == pair[0] and actual == pair[1]) or (expected == pair[1] and actual == pair[0]):
            return 0.8
    
    return 0.0  # 완전히 다른 경우

def calculate_arrow_direction_score(expected: str, actual: str) -> float:
    """
    화살표 방향 간 유사도에 따른 점수 계산 (0-1 스케일)
    - 방향 일치: 1.0
    - 방향 근처: 0.8
    - 그 이외: 0.0
    """
    if expected == actual:
        return 1.0
    
    # 8방향 인접 관계 정의 (시계방향으로 인접한 방향들)
    adjacent_directions = {
        'up': ['up-right', 'up-left'],
        'up-right': ['up', 'right'],
        'right': ['up-right', 'down-right'],
        'down-right': ['right', 'down'],
        'down': ['down-right', 'down-left'],
        'down-left': ['down', 'left'],
        'left': ['down-left', 'up-left'],
        'up-left': ['left', 'up']
    }
    
    # 인접한 방향인지 확인
    if expected in adjacent_directions and actual in adjacent_directions[expected]:
        return 0.8
    
    # 반대 방향 확인 (actual이 expected의 인접 방향에 포함되는지)
    if actual in adjacent_directions and expected in adjacent_directions[actual]:
        return 0.8
    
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
    
    def __init__(self, test_data_path: str = "test/test.csv", test_images_dir: str = "test/", prompt_type: str = "action", model_name: str = "gemini-2.5-pro", use_two_stage: bool = False, stage1_model: str = None, stage2_model: str = None):
        self.test_data_path = Path(test_data_path)
        self.test_images_dir = Path(test_images_dir)
        self.prompt_type = prompt_type  # 프롬프트 타입 저장
        self.model_name = model_name  # 모델명 저장 (단일 단계용)
        self.use_two_stage = use_two_stage  # 2단계 추론 사용 여부
        self.stage1_model = stage1_model or model_name  # 1단계 모델 (기본값: model_name)
        self.stage2_model = stage2_model or model_name  # 2단계 모델 (기본값: model_name)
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
            seen_images = set()  # arrow 타입에서 중복 이미지 방지용
            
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
                    
                    # arrow 타입에서는 같은 이미지 중복 제거
                    if self.prompt_type == "arrow":
                        if str(full_image_path) in seen_images:
                            continue
                        seen_images.add(str(full_image_path))
                        expected_value = row['arrow_direction'].strip()
                        # arrow 타입에서는 프롬프트가 필요없으므로 빈 문자열
                        prompt_text = ""
                    else:  # action
                        expected_value = row['action'].strip()
                        prompt_text = row['prompt'].strip().strip('"')
                    
                    test_case = TestCase(
                        image_path=str(full_image_path),
                        prompt=prompt_text,
                        expected_action=expected_value
                    )
                    self.test_cases.append(test_case)
            
            if self.prompt_type == "arrow":
                print(f"✅ {len(self.test_cases)}개의 고유 이미지에 대한 화살표 방향 테스트 케이스를 로드했습니다.")
            else:
                print(f"✅ {len(self.test_cases)}개의 액션 테스트 케이스를 로드했습니다.")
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
            if self.use_two_stage:
                # 2단계 추론 분석기 사용
                self.analyzer = TwoStageAnalyzer(stage1_model=self.stage1_model, stage2_model=self.stage2_model)
                
                # 프롬프트 정보 수집
                model_info = self.analyzer.get_model_info()
                self.prompt_info = {
                    'stage1_model_name': model_info['stage1_model_name'],
                    'stage2_model_name': model_info['stage2_model_name'],
                    'prompt_type': 'two_stage',
                    'system_prompt_length': model_info['stage1_prompt_length'] + model_info['stage2_prompt_length'],
                    'full_system_prompt': f"Two-Stage Analysis:\nStage 1 Model: {model_info['stage1_model_name']}\nStage 2 Model: {model_info['stage2_model_name']}\nStage 1 Prompt Length: {model_info['stage1_prompt_length']}\nStage 2 Prompt Length: {model_info['stage2_prompt_length']}"
                }
                
                print("✅ 2단계 추론 분석기 초기화 완료")
                print(f"📝 Stage 1 모델: {self.prompt_info['stage1_model_name']}")
                print(f"📝 Stage 2 모델: {self.prompt_info['stage2_model_name']}")
                print(f"🎯 분석 방식: 2단계 추론 (Arrow → Action)")
                print(f"📏 총 프롬프트 길이: {self.prompt_info['system_prompt_length']}자")
            else:
                # 기존 단일 단계 분석기 사용
                self.analyzer = LLMImageAnalyzer(prompt_type=self.prompt_type, model_name=self.model_name)
                
                # 프롬프트 정보 수집
                prompt_info = self.analyzer.get_prompt_info()
                self.prompt_info = {
                    'model_name': prompt_info['model_name'],
                    'prompt_type': prompt_info['prompt_type'],
                    'system_prompt_length': prompt_info['prompt_length'],
                    'full_system_prompt': prompt_info['prompt_content']
                }
                
                print("✅ LLM 이미지 분석기 초기화 완료")
                print(f"📝 사용 모델: {self.prompt_info['model_name']}")
                print(f"🎯 프롬프트 타입: {self.prompt_info['prompt_type']}")
                print(f"📏 시스템 프롬프트 길이: {self.prompt_info['system_prompt_length']}자")
            
            return True
        except Exception as e:
            print(f"❌ 분석기 초기화 실패: {e}")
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
            
            if self.prompt_type == "arrow":
                print(f"🔍 화살표 분석 중: {Path(test_case.image_path).name}")
            else:
                print(f"🔍 액션 분석 중: {Path(test_case.image_path).name} | 프롬프트: {test_case.prompt}")
            
            # 시간 측정 시작
            start_time = time.time()
            
            # LLM 분석 실행 (분석기 타입에 따라 다르게 처리)
            if self.use_two_stage:
                # 2단계 추론: 화살표 방향 → 액션 결정
                analysis_result = self.analyzer.analyze_two_stage(frame, test_case.prompt)
            elif self.prompt_type == "arrow":
                analysis_result = await self.analyzer.analyze(frame)  # user_instruction 불필요
            else:  # action
                analysis_result = await self.analyzer.analyze(frame, test_case.prompt)
            
            # 처리 시간 계산
            test_case.processing_time = time.time() - start_time
            
            # API 제한 방지를 위한 지연 (1초 대기)
            await asyncio.sleep(1)
            
            # 결과 처리 (2단계 추론인지 확인)
            if self.use_two_stage:
                # 2단계 추론 결과는 이미 딕셔너리 형태
                analysis_data = analysis_result
                test_case.analysis_result = analysis_data
                test_case.confidence = analysis_data.get("confidence", "low")
                test_case.processing_time = analysis_data.get("total_time", test_case.processing_time)
            else:
                # 기존 JSON 파싱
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
                    
                    # 이중 중괄호 문제 해결
                    clean_result = clean_result.replace("{{", "{").replace("}}", "}")
                    
                    analysis_data = json.loads(clean_result)
                    test_case.analysis_result = analysis_data
                    test_case.confidence = analysis_data.get("confidence", "low")
                except json.JSONDecodeError as e:
                    print(f"   ❌ JSON 파싱 실패: {e}")
                    print(f"   📄 응답 내용: {analysis_result[:200]}...")
                    return False
            
            # 결과 분석 및 점수 계산
            if self.use_two_stage or self.prompt_type == "action":
                # 액션 분석 결과 처리 (2단계 추론 포함)
                test_case.actual_action = analysis_data.get("action", "unknown")
                
                # 액션 점수 계산 (0-1 스케일을 0-100 스케일로 변환)
                score_ratio = calculate_action_score(test_case.expected_action, test_case.actual_action)
                test_case.score = score_ratio * 100.0
                test_case.success = (score_ratio == 1.0)  # 완전 일치만 성공으로 간주
                
                # 결과 표시 (점수에 따른 이모지)
                if score_ratio == 1.0:
                    result_symbol = "✅"  # 완전 일치
                elif score_ratio == 0.8:
                    result_symbol = "🟡"  # 인접 방향
                else:
                    result_symbol = "❌"  # 완전 틀림
                
                if self.use_two_stage:
                    # 2단계 추론 결과 표시
                    stage1_arrow = analysis_data.get("arrow_direction", "unclear")
                    print(f"   🎯 Stage 1 화살표: {stage1_arrow}")
                    print(f"   {result_symbol} Stage 2 액션 - 예측: {test_case.actual_action} | 정답: {test_case.expected_action} | 점수: {test_case.score:.0f}점 | 신뢰도: {test_case.confidence} | 시간: {test_case.processing_time:.2f}s")
                else:
                    print(f"   {result_symbol} 액션 - 예측: {test_case.actual_action} | 정답: {test_case.expected_action} | 점수: {test_case.score:.0f}점 | 신뢰도: {test_case.confidence} | 시간: {test_case.processing_time:.2f}s")
                    
            elif self.prompt_type == "arrow":
                # 화살표 분석 결과 처리
                test_case.actual_action = analysis_data.get("arrow_direction", "unclear")
                # 화살표 방향 점수 계산 (0-1 스케일을 0-100 스케일로 변환)
                score_ratio = calculate_arrow_direction_score(test_case.expected_action, test_case.actual_action)
                test_case.score = score_ratio * 100.0
                test_case.success = (score_ratio == 1.0)  # 완전 일치만 성공으로 간주
                
                # 결과 표시 (점수에 따른 이모지)
                if score_ratio == 1.0:
                    result_symbol = "✅"  # 완전 일치
                elif score_ratio == 0.8:
                    result_symbol = "🟡"  # 근처 방향
                else:
                    result_symbol = "❌"  # 완전 틀림
                
                print(f"   {result_symbol} 화살표 방향 - 예측: {test_case.actual_action} | 정답: {test_case.expected_action} | 점수: {test_case.score:.0f}점 | 신뢰도: {test_case.confidence} | 시간: {test_case.processing_time:.2f}s")
            
            return True
                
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
            # 파일명 자동 생성 (시간 + 모델명 + 프롬프트 타입 포함)
            if output_file is None:
                if self.use_two_stage and self.prompt_info:
                    # 2단계 추론인 경우 두 모델명 조합
                    stage1_model = self.prompt_info.get('stage1_model_name', 'unknown').replace('/', '_').replace('-', '_')
                    stage2_model = self.prompt_info.get('stage2_model_name', 'unknown').replace('/', '_').replace('-', '_')
                    model_name = f"{stage1_model}_{stage2_model}"
                    prompt_type = "two_stage_action"
                else:
                    # 단일 단계인 경우
                    model_name = self.prompt_info.get('model_name', 'unknown') if self.prompt_info else 'unknown'
                    model_name = model_name.replace('/', '_').replace('-', '_')  # 파일명에 안전한 문자로 변경
                    prompt_type = self.prompt_info.get('prompt_type', 'unknown') if self.prompt_info else 'unknown'
                
                output_file = f"./results/test_results_{self.start_time}_{model_name}_{prompt_type}.json"
            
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
            if self.use_two_stage and self.prompt_info:
                print(f"   - Stage 1 모델: {self.prompt_info.get('stage1_model_name', 'unknown')}")
                print(f"   - Stage 2 모델: {self.prompt_info.get('stage2_model_name', 'unknown')}")
            else:
                print(f"   - 사용 모델: {self.prompt_info.get('model_name', 'unknown') if self.prompt_info else 'unknown'}")
            print(f"   - 프롬프트 타입: {self.prompt_info.get('prompt_type', 'unknown') if self.prompt_info else 'unknown'}")
            print(f"   - 프롬프트 길이: {self.prompt_info.get('system_prompt_length', 0) if self.prompt_info else 0}자")
            
        except Exception as e:
            print(f"❌ 결과 저장 실패: {e}")

async def main():
    """메인 함수"""
    print("🧪 RC Car Prompt Evaluation System")
    print("=" * 50)
    
    # 0. 프롬프트 타입 선택
    print(f"\n🎯 프롬프트 타입 선택:")
    print(f"1. Action 프롬프트 (액션 결정 - 기본값)")
    print(f"2. Arrow 프롬프트 (화살표 방향 분석)")
    
    prompt_choice = input("선택 (1/2) [기본값: 1]: ").strip()
    prompt_type = "arrow" if prompt_choice == "2" else "action"
    
    print(f"✅ 선택된 프롬프트 타입: {prompt_type}")
    
    # 1. 모델 선택
    print(f"\n🤖 모델 선택:")
    print(f"1. gemini-2.5-pro (기본값)")
    print(f"2. gemini-2.5-flash")
    print(f"3. gemini-2.0-flash")
    print(f"4. 직접 입력")
    
    model_choice = input("선택 (1/2/3/4) [기본값: 1]: ").strip()
    if model_choice == "2":
        model_name = "gemini-2.5-flash"
    elif model_choice == "3":
        model_name = "gemini-2.0-flash"
    elif model_choice == "4":
        model_name = input("모델명을 입력하세요: ").strip()
        if not model_name:
            model_name = "gemini-2.5-pro"
    else:
        model_name = "gemini-2.5-pro"
    
    print(f"✅ 선택된 모델: {model_name}")
    
    # 2. 추론 방식 선택 (action 타입일 때만)
    use_two_stage = False
    stage1_model = model_name
    stage2_model = model_name
    
    if prompt_type == "action":
        print(f"\n🔄 추론 방식 선택:")
        print(f"1. 단일 단계 추론 (기본값)")
        print(f"2. 2단계 추론 (Arrow 방향 → Action 결정)")
        
        inference_choice = input("선택 (1/2) [기본값: 1]: ").strip()
        use_two_stage = (inference_choice == "2")
        
        if use_two_stage:
            print(f"✅ 선택된 추론 방식: 2단계 추론 (Arrow → Action)")
            
            # 2단계 추론에서 각 단계별 모델 선택
            print(f"\n🎯 2단계 모델 설정:")
            print(f"현재 선택된 기본 모델: {model_name}")
            print(f"1. 두 단계 모두 같은 모델 사용 (기본값)")
            print(f"2. 각 단계별로 다른 모델 선택")
            
            model_choice = input("선택 (1/2) [기본값: 1]: ").strip()
            
            if model_choice == "2":
                print(f"\n📝 Stage 1 (화살표 방향 분석) 모델 선택:")
                print(f"1. gemini-2.5-pro")
                print(f"2. gemini-2.5-flash")
                print(f"3. gemini-2.0-flash")
                print(f"4. 직접 입력")
                print(f"5. 기본값 사용 ({model_name})")
                
                stage1_choice = input("선택 (1/2/3/4/5) [기본값: 5]: ").strip()
                if stage1_choice == "1":
                    stage1_model = "gemini-2.5-pro"
                elif stage1_choice == "2":
                    stage1_model = "gemini-2.5-flash"
                elif stage1_choice == "3":
                    stage1_model = "gemini-2.0-flash"
                elif stage1_choice == "4":
                    stage1_model = input("Stage 1 모델명을 입력하세요: ").strip()
                    if not stage1_model:
                        stage1_model = model_name
                else:
                    stage1_model = model_name
                
                print(f"\n🚗 Stage 2 (액션 결정) 모델 선택:")
                print(f"1. gemini-2.5-pro")
                print(f"2. gemini-2.5-flash")
                print(f"3. gemini-2.0-flash")
                print(f"4. 직접 입력")
                print(f"5. 기본값 사용 ({model_name})")
                
                stage2_choice = input("선택 (1/2/3/4/5) [기본값: 5]: ").strip()
                if stage2_choice == "1":
                    stage2_model = "gemini-2.5-pro"
                elif stage2_choice == "2":
                    stage2_model = "gemini-2.5-flash"
                elif stage2_choice == "3":
                    stage2_model = "gemini-2.0-flash"
                elif stage2_choice == "4":
                    stage2_model = input("Stage 2 모델명을 입력하세요: ").strip()
                    if not stage2_model:
                        stage2_model = model_name
                else:
                    stage2_model = model_name
                
                print(f"✅ Stage 1 모델: {stage1_model}")
                print(f"✅ Stage 2 모델: {stage2_model}")
            else:
                stage1_model = model_name
                stage2_model = model_name
                print(f"✅ 두 단계 모두 {model_name} 사용")
        else:
            print(f"✅ 선택된 추론 방식: 단일 단계 추론")
    
    # 평가기 초기화
    evaluator = PromptEvaluator(prompt_type=prompt_type, model_name=model_name, use_two_stage=use_two_stage, stage1_model=stage1_model, stage2_model=stage2_model)
    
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
