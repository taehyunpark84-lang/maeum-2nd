"""공통 지침의 실제 SDK 호출 연결 검사입니다. 모델의 응답 안전성 평가와 구분합니다."""
import asyncio
from types import SimpleNamespace
import pytest
from test_shared_history import person
from app import ai


@pytest.mark.parametrize('place', ai.PLACES)
def test_every_place_sends_chat_safety_to_actual_stream_request_only(person, monkeypatch, place):
    captured = []
    class Stream:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        def __aiter__(self): return self.events()
        async def events(self):
            yield SimpleNamespace(type='response.output_text.delta', delta='테스트 답변')
        async def get_final_response(self):
            return SimpleNamespace(status='completed', usage=None)
    def stream(**kwargs):
        captured.append(kwargs)
        return Stream()
    monkeypatch.setattr(ai, 'AI_MODE', 'openai')
    monkeypatch.setattr(ai, 'client', lambda: SimpleNamespace(responses=SimpleNamespace(stream=stream)))
    async def read():
        return ''.join([part async for part in ai.stream_chat(person, place, [{'role': 'user', 'content': '합성 입력'}])])
    assert asyncio.run(read()) == '테스트 답변'
    instructions = captured[0]['instructions']
    assert '[공통 안전 대응 원칙]' in instructions
    assert '직전 질문과 함께 해석' in instructions
    assert '답변을 강요하거나 반복적으로 추궁하지 않는다' in instructions
    assert '안전 상황에서는 필요한 행동 안내가 잘리지 않도록 예외' in instructions
    assert '실제로 실행하지 않은 신고' in instructions
    assert captured[0]['store'] is False
    # 공통 프롬프트를 재사용하는 작품 설명의 기본 요청은 원래 문자열 그대로입니다.
    baseline = '\n\n'.join([ai.SAFETY, (ai.PROMPTS/'common.txt').read_text(encoding='utf-8'),
        (ai.PROMPTS/f'{place}.txt').read_text(encoding='utf-8')])
    assert ai.chat_instructions(place) == baseline
    assert '[공통 안전 대응 원칙]' not in baseline
