"""
youtube_metadata.py 유닛 테스트

yt-dlp 호출은 모킹하여 URL 검증 및 에러 처리 로직 검증
"""

import json
import subprocess
import pytest
from unittest.mock import patch, MagicMock

from src.youtube_metadata import (
    validate_youtube_url,
    extract_metadata,
    VideoMetadata,
    YouTubeMetadataError,
    InvalidURLError,
    YOUTUBE_PATTERNS,
)


# ============================================================
# URL Validation Tests
# ============================================================

class TestValidateYoutubeUrl:
    def test_standard_watch_url(self):
        vid = validate_youtube_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        assert vid == "dQw4w9WgXcQ"

    def test_short_url(self):
        vid = validate_youtube_url("https://youtu.be/dQw4w9WgXcQ")
        assert vid == "dQw4w9WgXcQ"

    def test_embed_url(self):
        vid = validate_youtube_url("https://www.youtube.com/embed/dQw4w9WgXcQ")
        assert vid == "dQw4w9WgXcQ"

    def test_shorts_url(self):
        vid = validate_youtube_url("https://www.youtube.com/shorts/dQw4w9WgXcQ")
        assert vid == "dQw4w9WgXcQ"

    def test_v_url(self):
        vid = validate_youtube_url("https://www.youtube.com/v/dQw4w9WgXcQ")
        assert vid == "dQw4w9WgXcQ"

    def test_http_url(self):
        vid = validate_youtube_url("http://www.youtube.com/watch?v=dQw4w9WgXcQ")
        assert vid == "dQw4w9WgXcQ"

    def test_no_www(self):
        vid = validate_youtube_url("https://youtube.com/watch?v=dQw4w9WgXcQ")
        assert vid == "dQw4w9WgXcQ"

    def test_with_extra_params(self):
        vid = validate_youtube_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=120")
        assert vid == "dQw4w9WgXcQ"

    def test_invalid_url_raises(self):
        with pytest.raises(InvalidURLError):
            validate_youtube_url("https://www.google.com")

    def test_empty_url_raises(self):
        with pytest.raises(InvalidURLError):
            validate_youtube_url("")

    def test_invalid_video_id_format(self):
        with pytest.raises(InvalidURLError):
            validate_youtube_url("https://www.youtube.com/watch?v=short")

    def test_invalid_url_stores_url(self):
        try:
            validate_youtube_url("bad_url")
        except InvalidURLError as e:
            assert e.url == "bad_url"


# ============================================================
# VideoMetadata Dataclass Tests
# ============================================================

class TestVideoMetadata:
    def test_creation(self):
        m = VideoMetadata(
            video_id="test123abcde",
            title="테스트 영상",
            description="설명",
            channel="채널",
            channel_id="UC123",
            upload_date="20240101",
            duration=300,
            view_count=1000,
            tags=["worship", "guitar"],
        )
        assert m.video_id == "test123abcde"
        assert m.title == "테스트 영상"
        assert m.duration == 300
        assert len(m.tags) == 2

    def test_optional_credits(self):
        m = VideoMetadata(
            video_id="x" * 11,
            title="", description="", channel="", channel_id="",
            upload_date="", duration=0, view_count=0, tags=[],
        )
        assert m.parsed_credits is None


# ============================================================
# Extract Metadata Tests (mocked yt-dlp)
# ============================================================

class TestExtractMetadata:
    @patch("src.youtube_metadata.subprocess.run")
    def test_successful_extraction(self, mock_run):
        mock_run.return_value = MagicMock(
            stdout=json.dumps({
                "title": "워십 기타",
                "description": "일렉: 홍길동",
                "channel": "테스트채널",
                "channel_id": "UC123",
                "upload_date": "20240101",
                "duration": 240,
                "view_count": 5000,
                "tags": ["worship"],
            }),
            returncode=0,
        )

        meta = extract_metadata("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        assert meta.video_id == "dQw4w9WgXcQ"
        assert meta.title == "워십 기타"
        assert meta.channel == "테스트채널"
        assert meta.duration == 240

    @patch("src.youtube_metadata.subprocess.run")
    def test_missing_fields_use_defaults(self, mock_run):
        """누락된 필드는 기본값 사용"""
        mock_run.return_value = MagicMock(
            stdout=json.dumps({"title": "test"}),
            returncode=0,
        )

        meta = extract_metadata("https://youtu.be/dQw4w9WgXcQ")
        assert meta.title == "test"
        assert meta.description == ""
        assert meta.duration == 0
        assert meta.tags == []

    @patch("src.youtube_metadata.subprocess.run")
    def test_uses_uploader_as_channel_fallback(self, mock_run):
        """channel 없으면 uploader 사용"""
        mock_run.return_value = MagicMock(
            stdout=json.dumps({"uploader": "테스트업로더"}),
            returncode=0,
        )

        meta = extract_metadata("https://youtu.be/dQw4w9WgXcQ")
        assert meta.channel == "테스트업로더"

    @patch("src.youtube_metadata.subprocess.run")
    def test_timeout_raises(self, mock_run):
        mock_run.side_effect = subprocess.TimeoutExpired(cmd="yt-dlp", timeout=30)

        with pytest.raises(YouTubeMetadataError, match="시간 초과"):
            extract_metadata("https://youtu.be/dQw4w9WgXcQ")

    @patch("src.youtube_metadata.subprocess.run")
    def test_unavailable_video(self, mock_run):
        mock_run.side_effect = subprocess.CalledProcessError(
            returncode=1, cmd="yt-dlp",
            stderr="ERROR: Video unavailable"
        )

        with pytest.raises(YouTubeMetadataError, match="찾을 수 없"):
            extract_metadata("https://youtu.be/dQw4w9WgXcQ")

    @patch("src.youtube_metadata.subprocess.run")
    def test_private_video(self, mock_run):
        mock_run.side_effect = subprocess.CalledProcessError(
            returncode=1, cmd="yt-dlp",
            stderr="ERROR: Private video"
        )

        with pytest.raises(YouTubeMetadataError, match="비공개"):
            extract_metadata("https://youtu.be/dQw4w9WgXcQ")

    @patch("src.youtube_metadata.subprocess.run")
    def test_rate_limit(self, mock_run):
        mock_run.side_effect = subprocess.CalledProcessError(
            returncode=1, cmd="yt-dlp",
            stderr="rate limit reached"
        )

        with pytest.raises(YouTubeMetadataError, match="제한"):
            extract_metadata("https://youtu.be/dQw4w9WgXcQ")

    @patch("src.youtube_metadata.subprocess.run")
    def test_json_decode_error(self, mock_run):
        mock_run.return_value = MagicMock(
            stdout="not valid json {{{",
            returncode=0,
        )

        with pytest.raises(YouTubeMetadataError, match="파싱 실패"):
            extract_metadata("https://youtu.be/dQw4w9WgXcQ")

    @patch("src.youtube_metadata.subprocess.run")
    def test_generic_error(self, mock_run):
        mock_run.side_effect = subprocess.CalledProcessError(
            returncode=1, cmd="yt-dlp",
            stderr="some unknown error happened"
        )

        with pytest.raises(YouTubeMetadataError, match="실패"):
            extract_metadata("https://youtu.be/dQw4w9WgXcQ")

    def test_invalid_url_before_subprocess(self):
        """유효하지 않은 URL은 subprocess 호출 전에 실패"""
        with pytest.raises(InvalidURLError):
            extract_metadata("not-a-youtube-url")


# ============================================================
# YouTube URL Patterns Tests
# ============================================================

class TestYoutubePatterns:
    def test_patterns_list_not_empty(self):
        assert len(YOUTUBE_PATTERNS) >= 4

    def test_all_patterns_are_regex_strings(self):
        import re
        for pattern in YOUTUBE_PATTERNS:
            assert isinstance(pattern, str)
            re.compile(pattern)  # should not raise
