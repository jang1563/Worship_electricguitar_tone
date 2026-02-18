"""
LLM-based Tone Recommender - 다중 LLM API 지원

Claude, OpenAI, Gemini API를 사용하여 지능적인 톤 추천 생성
"""

import os
import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Dict, Any, Type

from .config import DEFAULT_LLM_MODELS, LLM_DEFAULTS, TONE_RECOMMENDER_SYSTEM_PROMPT

logger = logging.getLogger(__name__)


class LLMProvider(Enum):
    """지원하는 LLM 프로바이더"""
    CLAUDE = "claude"
    OPENAI = "openai"
    GEMINI = "gemini"


@dataclass
class LLMConfig:
    """LLM 설정"""
    provider: LLMProvider
    api_key: str
    model: str = ""
    temperature: float = LLM_DEFAULTS.TEMPERATURE
    max_tokens: int = LLM_DEFAULTS.MAX_TOKENS

    def __post_init__(self):
        if not self.model:
            # 기본 모델 설정 (config.py에서 관리)
            defaults = {
                LLMProvider.CLAUDE: DEFAULT_LLM_MODELS["claude"],
                LLMProvider.OPENAI: DEFAULT_LLM_MODELS["openai"],
                LLMProvider.GEMINI: DEFAULT_LLM_MODELS["gemini"],
            }
            self.model = defaults.get(self.provider, "")


@dataclass
class SectionToneRecommendation:
    """구간별 톤 추천"""
    section_name: str
    section_time: str  # "0:00 - 0:30"
    snapshot_number: int
    snapshot_name: str

    # 앰프 설정
    amp_model: str
    amp_settings: Dict[str, Any]

    # 이펙트 체인
    effects: List[Dict[str, Any]]

    # 기타 물리 세팅
    pickup_position: str
    tone_knob: str
    volume_knob: str

    # 연주 팁
    playing_tips: List[str] = field(default_factory=list)

    # 설명
    rationale: str = ""


@dataclass
class FullToneRecommendation:
    """전체 톤 추천 결과"""
    song_title: str
    artist: str
    overall_style: str
    key_signature: str
    bpm: float

    # 구간별 추천
    section_recommendations: List[SectionToneRecommendation]

    # 전체 시그널 체인 (기본)
    base_signal_chain: List[Dict[str, Any]]

    # 스냅샷 정의
    snapshot_definitions: Dict[int, Dict[str, Any]]

    # 전반적 조언
    general_advice: List[str]

    # 원본 LLM 응답
    raw_response: str = ""


class BaseLLMClient(ABC):
    """LLM 클라이언트 기본 클래스"""

    def __init__(self, config: LLMConfig):
        self.config = config

    @abstractmethod
    def generate(self, prompt: str, system_prompt: str = "") -> str:
        """텍스트 생성"""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """API 사용 가능 여부"""
        pass


class ClaudeClient(BaseLLMClient):
    """Claude API 클라이언트"""

    def __init__(self, config: LLMConfig):
        super().__init__(config)
        self.client = None
        try:
            from anthropic import Anthropic
            self.client = Anthropic(api_key=config.api_key)
        except ImportError:
            logger.warning("anthropic 패키지가 설치되지 않았습니다: pip install anthropic")

    def is_available(self) -> bool:
        return self.client is not None

    def generate(self, prompt: str, system_prompt: str = "") -> str:
        if not self.client:
            raise RuntimeError("Claude client not initialized")

        messages = [{"role": "user", "content": prompt}]

        response = self.client.messages.create(
            model=self.config.model,
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
            system=system_prompt if system_prompt else None,
            messages=messages,
        )

        return response.content[0].text


class OpenAIClient(BaseLLMClient):
    """OpenAI API 클라이언트"""

    def __init__(self, config: LLMConfig):
        super().__init__(config)
        self.client = None
        try:
            from openai import OpenAI
            self.client = OpenAI(api_key=config.api_key)
        except ImportError:
            logger.warning("openai 패키지가 설치되지 않았습니다: pip install openai")

    def is_available(self) -> bool:
        return self.client is not None

    def generate(self, prompt: str, system_prompt: str = "") -> str:
        if not self.client:
            raise RuntimeError("OpenAI client not initialized")

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        response = self.client.chat.completions.create(
            model=self.config.model,
            messages=messages,
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens,
        )

        return response.choices[0].message.content


class GeminiClient(BaseLLMClient):
    """Google Gemini API 클라이언트"""

    def __init__(self, config: LLMConfig):
        super().__init__(config)
        self.model = None
        try:
            import google.generativeai as genai
            genai.configure(api_key=config.api_key)
            self.model = genai.GenerativeModel(config.model)
        except ImportError:
            logger.warning("google-generativeai 패키지가 설치되지 않았습니다: pip install google-generativeai")

    def is_available(self) -> bool:
        return self.model is not None

    def generate(self, prompt: str, system_prompt: str = "") -> str:
        if not self.model:
            raise RuntimeError("Gemini client not initialized")

        full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt

        response = self.model.generate_content(
            full_prompt,
            generation_config={
                "temperature": self.config.temperature,
                "max_output_tokens": self.config.max_tokens,
            }
        )

        return response.text


# 클라이언트 팩토리
LLM_CLIENTS: Dict[LLMProvider, Type[BaseLLMClient]] = {
    LLMProvider.CLAUDE: ClaudeClient,
    LLMProvider.OPENAI: OpenAIClient,
    LLMProvider.GEMINI: GeminiClient,
}


def create_llm_client(config: LLMConfig) -> BaseLLMClient:
    """LLM 클라이언트 생성"""
    client_class = LLM_CLIENTS.get(config.provider)
    if not client_class:
        raise ValueError(f"지원하지 않는 프로바이더: {config.provider}")
    return client_class(config)


# === 톤 추천 프롬프트 (config.py에서 관리) ===

SYSTEM_PROMPT = TONE_RECOMMENDER_SYSTEM_PROMPT


def build_recommendation_prompt(
    video_title: str,
    channel_name: str,
    guitar_model: str,
    guitar_type: str,
    section_analysis: Dict[str, Any],
    audio_analysis: Optional[Dict[str, Any]] = None,
) -> str:
    """톤 추천 프롬프트 생성"""

    prompt = f"""Analyze this worship song and provide detailed POD Go tone settings for each section.

## Song Information
- **Title**: {video_title}
- **Channel/Artist**: {channel_name}
- **Guitar**: {guitar_model} ({guitar_type})

## Section Analysis
{json.dumps(section_analysis, indent=2, ensure_ascii=False)}
"""

    if audio_analysis:
        prompt += f"""
## Audio Analysis Results
{json.dumps(audio_analysis, indent=2, ensure_ascii=False)}
"""

    prompt += """
## Required Output Format
Respond with a JSON object containing:

```json
{
    "overall_style": "string - detected worship style",
    "general_advice": ["list of general playing tips"],
    "base_signal_chain": [
        {
            "block_type": "string",
            "model": "exact POD Go model name",
            "settings": {"param": value}
        }
    ],
    "snapshot_definitions": {
        "1": {"name": "Clean/Ambient", "description": "...", "changes": []},
        "2": {"name": "Crunch", "description": "...", "changes": []},
        "3": {"name": "Drive", "description": "...", "changes": []},
        "4": {"name": "Lead", "description": "...", "changes": []}
    },
    "section_recommendations": [
        {
            "section_name": "Intro",
            "section_time": "0:00 - 0:30",
            "snapshot_number": 1,
            "snapshot_name": "Clean/Ambient",
            "amp_model": "exact POD Go amp name",
            "amp_settings": {
                "drive": 3.5,
                "bass": 5.0,
                "mid": 6.0,
                "treble": 5.5,
                "presence": 4.0,
                "master": 7.0
            },
            "effects": [
                {
                    "type": "Compressor",
                    "model": "LA Studio Comp",
                    "settings": {"peak_reduction": 4.0}
                },
                {
                    "type": "Delay",
                    "model": "Transistor Tape",
                    "settings": {"time": "dotted 8th", "mix": 35}
                }
            ],
            "pickup_position": "Neck or Middle",
            "tone_knob": "7-8",
            "volume_knob": "8-10",
            "playing_tips": ["Use swells with volume knob", "Let notes ring"],
            "rationale": "Clean ambient tone for building atmosphere"
        }
    ]
}
```

IMPORTANT:
- Use EXACT POD Go model names (e.g., "US Double Nrm", "Matchstick Ch1", "Placater Clean")
- Provide specific numeric values for all settings (0-10 scale)
- Consider the detected audio characteristics when choosing amp/effects
- Match recommendations to the energy level of each section
"""

    return prompt


class ToneRecommender:
    """LLM 기반 톤 추천 시스템"""

    def __init__(self, config: LLMConfig):
        self.config = config
        self.client = create_llm_client(config)

        if not self.client.is_available():
            raise RuntimeError(f"{config.provider.value} 클라이언트를 초기화할 수 없습니다")

    def recommend(
        self,
        video_title: str,
        channel_name: str,
        guitar_model: str,
        guitar_type: str,
        section_analysis: Dict[str, Any],
        audio_analysis: Optional[Dict[str, Any]] = None,
    ) -> FullToneRecommendation:
        """전체 톤 추천 생성"""

        prompt = build_recommendation_prompt(
            video_title=video_title,
            channel_name=channel_name,
            guitar_model=guitar_model,
            guitar_type=guitar_type,
            section_analysis=section_analysis,
            audio_analysis=audio_analysis,
        )

        logger.info("Generating LLM recommendation...")
        raw_response = self.client.generate(prompt, SYSTEM_PROMPT)

        # JSON 파싱
        try:
            # JSON 블록 추출
            if "```json" in raw_response:
                json_str = raw_response.split("```json")[1].split("```")[0]
            elif "```" in raw_response:
                json_str = raw_response.split("```")[1].split("```")[0]
            else:
                json_str = raw_response

            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.error(f"JSON 파싱 실패: {e}")
            logger.debug(f"Raw response: {raw_response}")
            raise ValueError(f"LLM 응답을 파싱할 수 없습니다: {e}")

        # 결과 구성
        section_recs = []
        for sec in data.get("section_recommendations", []):
            section_recs.append(SectionToneRecommendation(
                section_name=sec.get("section_name", "Unknown"),
                section_time=sec.get("section_time", ""),
                snapshot_number=sec.get("snapshot_number", 1),
                snapshot_name=sec.get("snapshot_name", ""),
                amp_model=sec.get("amp_model", ""),
                amp_settings=sec.get("amp_settings", {}),
                effects=sec.get("effects", []),
                pickup_position=sec.get("pickup_position", ""),
                tone_knob=sec.get("tone_knob", ""),
                volume_knob=sec.get("volume_knob", ""),
                playing_tips=sec.get("playing_tips", []),
                rationale=sec.get("rationale", ""),
            ))

        return FullToneRecommendation(
            song_title=video_title,
            artist=channel_name,
            overall_style=data.get("overall_style", "Unknown"),
            key_signature=section_analysis.get("key", "Unknown"),
            bpm=section_analysis.get("bpm", 0),
            section_recommendations=section_recs,
            base_signal_chain=data.get("base_signal_chain", []),
            snapshot_definitions=data.get("snapshot_definitions", {}),
            general_advice=data.get("general_advice", []),
            raw_response=raw_response,
        )


def get_available_providers() -> List[LLMProvider]:
    """사용 가능한 LLM 프로바이더 목록"""
    available = []

    # Claude
    if os.environ.get("ANTHROPIC_API_KEY"):
        available.append(LLMProvider.CLAUDE)

    # OpenAI
    if os.environ.get("OPENAI_API_KEY"):
        available.append(LLMProvider.OPENAI)

    # Gemini
    if os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY"):
        available.append(LLMProvider.GEMINI)

    return available


def format_full_recommendation(rec: FullToneRecommendation) -> str:
    """전체 추천 결과를 마크다운으로 포맷"""

    lines = []
    lines.append(f"# 🎸 {rec.song_title} - 톤 세팅 가이드\n")

    # 곡 정보
    lines.append("## 곡 정보")
    lines.append(f"- **아티스트**: {rec.artist}")
    lines.append(f"- **스타일**: {rec.overall_style}")
    lines.append(f"- **BPM**: {rec.bpm:.0f}")
    lines.append(f"- **키**: {rec.key_signature}")
    lines.append("")

    # 전반적 조언
    if rec.general_advice:
        lines.append("## 💡 연주 팁")
        for tip in rec.general_advice:
            lines.append(f"- {tip}")
        lines.append("")

    # 스냅샷 정의
    lines.append("## 📷 스냅샷 구성")
    for num, snap in rec.snapshot_definitions.items():
        lines.append(f"### Snapshot {num}: {snap.get('name', '')}")
        lines.append(f"_{snap.get('description', '')}_")
        lines.append("")

    # 기본 시그널 체인
    lines.append("## ⛓️ 기본 시그널 체인")
    for i, block in enumerate(rec.base_signal_chain, 1):
        lines.append(f"{i}. **{block.get('block_type', '')}**: {block.get('model', '')}")
        if block.get('settings'):
            settings_str = ", ".join([f"{k}={v}" for k, v in block['settings'].items()])
            lines.append(f"   - {settings_str}")
    lines.append("")

    # 구간별 세팅
    lines.append("## 🎵 구간별 상세 세팅")

    for sec in rec.section_recommendations:
        lines.append(f"### {sec.section_name} ({sec.section_time})")
        lines.append(f"**Snapshot {sec.snapshot_number}**: {sec.snapshot_name}")
        lines.append("")

        # 앰프
        lines.append(f"**앰프**: {sec.amp_model}")
        if sec.amp_settings:
            settings = []
            for k, v in sec.amp_settings.items():
                settings.append(f"{k.title()}: {v}")
            lines.append(f"  - {', '.join(settings)}")

        # 이펙트
        if sec.effects:
            lines.append("**이펙트**:")
            for eff in sec.effects:
                lines.append(f"  - {eff.get('type', '')}: {eff.get('model', '')}")

        # 물리 세팅
        lines.append(f"**기타 세팅**: 픽업 {sec.pickup_position} / 톤 {sec.tone_knob} / 볼륨 {sec.volume_knob}")

        # 연주 팁
        if sec.playing_tips:
            lines.append("**팁**:")
            for tip in sec.playing_tips:
                lines.append(f"  - {tip}")

        lines.append(f"\n> {sec.rationale}\n")
        lines.append("---")

    return "\n".join(lines)


# 테스트
if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)

    # 환경변수에서 API 키 확인
    providers = get_available_providers()
    print(f"Available LLM providers: {[p.value for p in providers]}")

    if not providers:
        print("No LLM API keys found. Set ANTHROPIC_API_KEY, OPENAI_API_KEY, or GOOGLE_API_KEY")
        sys.exit(1)
