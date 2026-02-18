# Worship Electric Guitar Tone Assistant
# Multi-stage build: base + GPU-optional

FROM python:3.11-slim AS base

WORKDIR /app

# 시스템 패키지 (librosa, soundfile 의존성)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libsndfile1 \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Python 패키지 설치
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 앱 복사
COPY . .

# Streamlit 설정
RUN mkdir -p /root/.streamlit
COPY <<'EOF' /root/.streamlit/config.toml
[server]
port = 8501
headless = true
enableCORS = false
enableXsrfProtection = false

[browser]
gatherUsageStats = false

[theme]
primaryColor = "#4A90D9"
backgroundColor = "#0E1117"
secondaryBackgroundColor = "#262730"
textColor = "#FAFAFA"
EOF

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8501/_stcore/health || exit 1

ENTRYPOINT ["streamlit", "run", "app.py", "--server.address=0.0.0.0"]


# === GPU Stage (CUDA + Demucs) ===
FROM base AS gpu

# PyTorch + Demucs (GPU 지원)
RUN pip install --no-cache-dir \
    torch>=2.0.0 \
    torchaudio>=2.0.0 \
    demucs>=4.0.0
