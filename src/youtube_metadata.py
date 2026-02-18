"""
YouTube 메타데이터 추출기

오디오는 다운로드하지 않고 메타데이터만 추출
- 제목, 설명란, 채널명, 업로드 날짜 등
"""

import subprocess
import json
import re
import logging
from dataclasses import dataclass
from typing import Optional, List
from pathlib import Path

logger = logging.getLogger(__name__)

# YouTube URL 패턴
YOUTUBE_PATTERNS = [
    r'(?:https?://)?(?:www\.)?youtube\.com/watch\?v=([a-zA-Z0-9_-]{11})',
    r'(?:https?://)?(?:www\.)?youtube\.com/v/([a-zA-Z0-9_-]{11})',
    r'(?:https?://)?(?:www\.)?youtube\.com/embed/([a-zA-Z0-9_-]{11})',
    r'(?:https?://)?(?:www\.)?youtu\.be/([a-zA-Z0-9_-]{11})',
    r'(?:https?://)?(?:www\.)?youtube\.com/shorts/([a-zA-Z0-9_-]{11})',
]


@dataclass
class VideoMetadata:
    """YouTube 영상 메타데이터"""
    video_id: str
    title: str
    description: str
    channel: str
    channel_id: str
    upload_date: str
    duration: int  # 초
    view_count: int
    tags: List[str]

    # 파싱된 추가 정보
    parsed_credits: Optional[dict] = None


class YouTubeMetadataError(Exception):
    """YouTube 메타데이터 추출 오류"""
    pass


class InvalidURLError(YouTubeMetadataError):
    """잘못된 YouTube URL"""
    def __init__(self, url: str):
        super().__init__(f"유효하지 않은 YouTube URL: {url}")
        self.url = url


def validate_youtube_url(url: str) -> str:
    """YouTube URL 유효성 검사 및 video_id 추출"""
    for pattern in YOUTUBE_PATTERNS:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    raise InvalidURLError(url)


def extract_metadata(url: str) -> VideoMetadata:
    """
    YouTube URL에서 메타데이터만 추출 (오디오 다운로드 X)

    Args:
        url: YouTube URL

    Returns:
        VideoMetadata 객체
    """
    video_id = validate_youtube_url(url)
    normalized_url = f"https://www.youtube.com/watch?v={video_id}"

    logger.info(f"Extracting metadata from: {normalized_url}")

    # yt-dlp로 메타데이터만 추출 (다운로드 X)
    cmd = [
        "yt-dlp",
        "--skip-download",  # 다운로드 안 함
        "--print-json",     # JSON 출력
        "--no-playlist",
        normalized_url
    ]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=True,
            timeout=30
        )

        data = json.loads(result.stdout)

        return VideoMetadata(
            video_id=video_id,
            title=data.get('title', ''),
            description=data.get('description', ''),
            channel=data.get('channel', data.get('uploader', '')),
            channel_id=data.get('channel_id', ''),
            upload_date=data.get('upload_date', ''),
            duration=data.get('duration', 0),
            view_count=data.get('view_count', 0),
            tags=data.get('tags', [])
        )

    except subprocess.TimeoutExpired:
        raise YouTubeMetadataError("요청 시간 초과")
    except subprocess.CalledProcessError as e:
        error_msg = e.stderr.lower() if e.stderr else ""

        if 'video unavailable' in error_msg:
            raise YouTubeMetadataError("영상을 찾을 수 없습니다")
        if 'private video' in error_msg:
            raise YouTubeMetadataError("비공개 영상입니다")
        if 'rate limit' in error_msg:
            raise YouTubeMetadataError("YouTube 요청 제한에 걸렸습니다")

        raise YouTubeMetadataError(f"메타데이터 추출 실패: {e.stderr[:200] if e.stderr else '알 수 없는 오류'}")
    except json.JSONDecodeError:
        raise YouTubeMetadataError("메타데이터 파싱 실패")


# 테스트
if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)

    if len(sys.argv) < 2:
        print("Usage: python youtube_metadata.py <youtube_url>")
        sys.exit(1)

    try:
        meta = extract_metadata(sys.argv[1])
        print(f"제목: {meta.title}")
        print(f"채널: {meta.channel}")
        print(f"업로드: {meta.upload_date}")
        print(f"길이: {meta.duration}초")
        print(f"\n설명란:\n{meta.description[:500]}...")
    except YouTubeMetadataError as e:
        print(f"오류: {e}")
        sys.exit(1)
