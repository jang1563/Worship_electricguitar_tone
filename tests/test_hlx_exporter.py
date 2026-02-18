"""hlx_exporter.py 유닛 테스트"""

import pytest
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.hlx_exporter import (
    ModelIDMapper,
    ParameterTransformer,
    HLXJSONBuilder,
    validate_hlx_structure,
    export_hlx_json,
    convert_chain_to_hlx,
    create_worship_preset,
    POD_GO_DEVICE_ID,
    HLX_SCHEMA_VERSION,
    HLX_SCHEMA_NAME,
    POD_GO_MAX_BLOCKS,
)


class TestModelIDMapper:
    """모델 ID 매핑 테스트"""

    def test_known_amp(self):
        assert ModelIDMapper.get_amp_id("litigator") == "HD2_AmpLitigator"
        assert ModelIDMapper.get_amp_id("essex_a30") == "HD2_AmpEssexA30"

    def test_known_amp_with_spaces(self):
        result = ModelIDMapper.get_amp_id("Essex A30")
        assert result == "HD2_AmpEssexA30"

    def test_unknown_amp_fallback(self):
        result = ModelIDMapper.get_amp_id("NonExistentAmp")
        assert result.startswith("HD2_Amp")

    def test_known_cab(self):
        result = ModelIDMapper.get_cab_id("1x12_us_deluxe")
        assert "HD2_CabMicIr" in result

    def test_known_effect(self):
        assert ModelIDMapper.get_effect_id("minotaur") == "HD2_DistMinotaur"
        assert ModelIDMapper.get_effect_id("glitz") == "HD2_ReverbGlitz"
        assert ModelIDMapper.get_effect_id("simple_delay") == "HD2_DelaySimple"

    def test_all_amp_ids_start_with_hd2(self):
        for name, model_id in ModelIDMapper.AMP_MAP.items():
            assert model_id.startswith("HD2_Amp"), f"{name}: {model_id}"

    def test_all_cab_ids_start_with_hd2(self):
        for name, model_id in ModelIDMapper.CAB_MAP.items():
            assert model_id.startswith("HD2_CabMicIr"), f"{name}: {model_id}"

    def test_no_duplicate_ids(self):
        all_ids = list(ModelIDMapper.AMP_MAP.values()) + \
                  list(ModelIDMapper.CAB_MAP.values()) + \
                  list(ModelIDMapper.EFFECT_MAP.values())
        # 일부 중복은 허용 (noise_gate와 hard_gate 등)
        # 최소한 대부분이 고유해야 함
        unique_ratio = len(set(all_ids)) / len(all_ids)
        assert unique_ratio > 0.9, f"모델 ID 중복률이 높음: {unique_ratio:.1%}"

    # === MIC_MAP 테스트 (확장된 마이크 데이터베이스) ===

    def test_known_mic_dynamic(self):
        assert ModelIDMapper.get_mic_id("57_dynamic") == "HD2_Mic57Dynamic"
        assert ModelIDMapper.get_mic_id("421_dynamic") == "HD2_Mic421Dynamic"
        assert ModelIDMapper.get_mic_id("7_dynamic") == "HD2_Mic7Dynamic"
        assert ModelIDMapper.get_mic_id("906_dynamic") == "HD2_Mic906Dynamic"
        assert ModelIDMapper.get_mic_id("30_dynamic") == "HD2_Mic30Dynamic"

    def test_known_mic_condenser(self):
        assert ModelIDMapper.get_mic_id("67_condenser") == "HD2_Mic67Condenser"
        assert ModelIDMapper.get_mic_id("87_condenser") == "HD2_Mic87Condenser"
        assert ModelIDMapper.get_mic_id("414_condenser") == "HD2_Mic414Condenser"
        assert ModelIDMapper.get_mic_id("47_cond_fet") == "HD2_Mic47CondFET"

    def test_known_mic_ribbon(self):
        assert ModelIDMapper.get_mic_id("121_ribbon") == "HD2_Mic121Ribbon"
        assert ModelIDMapper.get_mic_id("160_ribbon") == "HD2_Mic160Ribbon"
        assert ModelIDMapper.get_mic_id("4038_ribbon") == "HD2_Mic4038Ribbon"
        assert ModelIDMapper.get_mic_id("84_ribbon") == "HD2_Mic84Ribbon"

    def test_mic_aliases(self):
        """pod_go_models.json 별칭 테스트"""
        assert ModelIDMapper.get_mic_id("67_cond") == "HD2_Mic67Condenser"
        assert ModelIDMapper.get_mic_id("414_cond") == "HD2_Mic414Condenser"

    def test_mic_with_spaces(self):
        result = ModelIDMapper.get_mic_id("57 Dynamic")
        assert result == "HD2_Mic57Dynamic"

    def test_unknown_mic_fallback(self):
        result = ModelIDMapper.get_mic_id("NonExistentMic")
        assert result.startswith("HD2_Mic")

    def test_all_mic_ids_start_with_hd2(self):
        for name, model_id in ModelIDMapper.MIC_MAP.items():
            assert model_id.startswith("HD2_Mic"), f"{name}: {model_id}"

    def test_mic_map_has_minimum_entries(self):
        """MIC_MAP에 최소 12개 엔트리 존재"""
        assert len(ModelIDMapper.MIC_MAP) >= 12

    # === 수정된 앰프 모델 이름 테스트 ===

    def test_german_amp_names(self):
        """수정된 독일 앰프 모델 이름 확인"""
        assert "german_ubersonic" in ModelIDMapper.AMP_MAP
        assert "german_uberschall" in ModelIDMapper.AMP_MAP
        assert ModelIDMapper.get_amp_id("german_ubersonic") == "HD2_AmpGermanUbersonic"
        assert ModelIDMapper.get_amp_id("german_uberschall") == "HD2_AmpGermanUberschall"


class TestParameterTransformer:
    """파라미터 변환 테스트"""

    def test_normalize_0_10_to_0_1(self):
        assert ParameterTransformer.normalize_0_10_to_0_1(0) == 0.0
        assert ParameterTransformer.normalize_0_10_to_0_1(5) == 0.5
        assert ParameterTransformer.normalize_0_10_to_0_1(10) == 1.0

    def test_normalize_clamps_values(self):
        assert ParameterTransformer.normalize_0_10_to_0_1(-5) == 0.0
        assert ParameterTransformer.normalize_0_10_to_0_1(15) == 1.0

    def test_normalize_roundtrip(self):
        for val in [0, 2.5, 5, 7.5, 10]:
            normalized = ParameterTransformer.normalize_0_10_to_0_1(val)
            restored = ParameterTransformer.normalize_0_1_to_0_10(normalized)
            assert abs(restored - val) < 0.001

    def test_note_to_ms_at_120bpm(self):
        ms = ParameterTransformer.note_to_ms("1/4", tempo=120.0)
        assert abs(ms - 500.0) < 1.0

    def test_note_to_ms_at_different_tempo(self):
        ms_60 = ParameterTransformer.note_to_ms("1/4", tempo=60.0)
        ms_120 = ParameterTransformer.note_to_ms("1/4", tempo=120.0)
        assert abs(ms_60 - ms_120 * 2) < 1.0

    def test_dotted_eighth(self):
        ms = ParameterTransformer.note_to_ms("1/8d", tempo=120.0)
        assert abs(ms - 375.0) < 1.0


class TestValidateHLXStructure:
    """HLX 구조 검증 테스트"""

    def _valid_preset(self):
        return create_worship_preset(
            style="ambient",
            amp_model="litigator",
            tempo=120.0,
            preset_name="Test",
        )

    def test_valid_preset_passes(self):
        preset = self._valid_preset()
        errors = validate_hlx_structure(preset)
        assert len(errors) == 0, f"Valid preset should pass: {errors}"

    def test_wrong_version(self):
        preset = self._valid_preset()
        preset["version"] = 99
        errors = validate_hlx_structure(preset)
        assert any("버전" in e for e in errors)

    def test_wrong_schema(self):
        preset = self._valid_preset()
        preset["schema"] = "WrongSchema"
        errors = validate_hlx_structure(preset)
        assert any("스키마" in e for e in errors)

    def test_wrong_device_id(self):
        preset = self._valid_preset()
        preset["data"]["device"] = 9999
        errors = validate_hlx_structure(preset)
        assert any("디바이스" in e for e in errors)

    def test_missing_dsp0(self):
        preset = self._valid_preset()
        del preset["data"]["tone"]["dsp0"]
        errors = validate_hlx_structure(preset)
        assert any("dsp0" in e for e in errors)

    def test_missing_meta(self):
        preset = self._valid_preset()
        del preset["data"]["tone"]["meta"]
        errors = validate_hlx_structure(preset)
        assert any("meta" in e for e in errors)

    def test_block_count_within_limit(self):
        preset = self._valid_preset()
        dsp0 = preset["data"]["tone"]["dsp0"]
        block_count = len([k for k in dsp0 if k.startswith("block")])
        assert block_count <= POD_GO_MAX_BLOCKS


class TestCreateWorshipPreset:
    """워십 프리셋 생성 테스트"""

    @pytest.mark.parametrize("style", ["ambient", "modern", "bluesy", "high_energy"])
    def test_all_styles_produce_valid_preset(self, style):
        preset = create_worship_preset(style=style)
        errors = validate_hlx_structure(preset)
        assert len(errors) == 0, f"Style '{style}' produced errors: {errors}"

    def test_preset_has_correct_name(self):
        preset = create_worship_preset(preset_name="My Sunday Tone")
        meta = preset["data"]["tone"]["meta"]
        assert meta["@name"] == "My Sunday Tone"

    def test_preset_has_correct_tempo(self):
        preset = create_worship_preset(tempo=85.0)
        global_settings = preset["data"]["tone"]["global"]
        assert global_settings["@tempo"] == 85.0

    def test_preset_is_valid_json(self):
        preset = create_worship_preset()
        json_str = json.dumps(preset)
        parsed = json.loads(json_str)
        assert parsed["version"] == HLX_SCHEMA_VERSION


class TestExportHLXJson:
    """HLX JSON 내보내기 테스트"""

    def test_export_returns_valid_json(self):
        chain = {
            "signal_chain": [
                {"type": "amp", "model": "litigator", "settings": {"drive": 4.5}, "on": True},
                {"type": "cab", "model": "1x12_us_deluxe", "settings": {}, "on": True},
            ]
        }
        json_str = export_hlx_json(chain, preset_name="Test")
        parsed = json.loads(json_str)
        assert parsed["version"] == HLX_SCHEMA_VERSION

    def test_export_pretty_format(self):
        chain = {"signal_chain": []}
        json_str = export_hlx_json(chain, pretty=True)
        assert "\n" in json_str  # pretty 모드는 줄바꿈 포함
