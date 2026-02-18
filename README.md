# Worship Electric Guitar Tone Assistant

Analyze YouTube worship videos and generate Line 6 POD Go / Helix preset recommendations — powered by AI audio analysis.

Paste a YouTube worship URL, select your guitar, and get a complete signal chain with amp, effects, and snapshot settings tailored to your instrument.

## Features

- **Audio-Driven Tone Analysis** — Extracts guitar tone characteristics from actual audio using librosa spectral/dynamics analysis
- **AI Guitar Track Separation** — Isolates the guitar track with Demucs (htdemucs_6s) for cleaner analysis
- **Automatic Song Section Detection** — Identifies Intro, Verse, Chorus, Bridge, Outro with per-section tone profiles
- **Complete Signal Chain** — Compressor → Drive → Amp → Cab → EQ → Delay → Reverb with detailed parameters
- **4-Snapshot Presets** — Clean, Rhythm, Lead, and Ambient snapshots with block on/off states
- **POD Go Preset Export (.pgp)** — Import directly into POD Go Edit
- **BPM-Synced Delay Times** — Dotted eighth, quarter, triplet timing calculated from detected BPM
- **LLM-Enhanced Recommendations** — Optional Claude, OpenAI, or Gemini integration for richer analysis
- **Community Preset Sharing** — Browse, rate, and verify presets shared by other worship guitarists
- **PDF & Markdown Reports** — Export tone guides with Korean font support

## Quick Start

### pip

```bash
pip install -r requirements.txt
streamlit run app.py
```

### Conda

```bash
conda env create -f environment.yml
conda activate worship-tone
streamlit run app.py
```

### Docker

```bash
# CPU
docker-compose up

# GPU (for Demucs separation)
docker-compose --profile gpu up
```

The app will be available at `http://localhost:8501`.

## How It Works

```
YouTube URL
    │
    ├─ [Basic Mode] Template matching (~30s)
    │   └─ Artist/genre → style template → tone recommendation
    │
    └─ [Enhanced Mode] Audio analysis pipeline (~2-3 min)
        ├─ Download audio (yt-dlp)
        ├─ Separate guitar track (Demucs AI)
        ├─ Spectral & dynamics analysis (librosa)
        ├─ Auto section detection (Intro/Verse/Chorus/Bridge/Outro)
        ├─ Per-section tone profile generation
        └─ Confidence scoring (0-100)
            │
            ↓
        Output: Signal chain + parameters + snapshots
            ├─ Markdown report
            ├─ PDF (Korean font support)
            └─ POD Go preset (.pgp)
```

## Supported Worship Artists

70+ worship teams mapped to tone styles, including:

| Team | Style |
|------|-------|
| GIFTED | Ambient |
| Hillsong Worship | Modern Worship |
| Elevation Worship | Modern Worship |
| Bethel Music | Ambient |
| Maverick City | Modern Worship |
| Hillsong Y&F | High Energy |
| Crowder | Bluesy Rock |

## POD Go Amp Models (Worship Picks)

| Model | Based On | Style |
|-------|----------|-------|
| Litigator | Dumble | Ambient, Modern |
| WhoWatt 100 | Hiwatt DR103 | Modern, Clean |
| Matchstick Ch1 | Matchless DC30 | Modern |
| Essex A30 | Vox AC30 | British Rock |
| US Double Nrm | Fender Twin | Clean, Traditional |
| Placater Dirty | Friedman | Rock, High Energy |

## Project Structure

```
├── app.py                    # Streamlit main app
├── src/                      # Core logic (23 modules)
│   ├── tone_assistant.py     # Main orchestrator
│   ├── enhanced_analyzer.py  # Enhanced analysis pipeline
│   ├── audio_analyzer.py     # Spectral/dynamics analysis
│   ├── section_detector.py   # Auto section detection
│   ├── demucs_separator.py   # AI guitar separation
│   ├── audio_driven_generator.py  # Audio → tone settings
│   ├── hlx_exporter.py       # POD Go .pgp export
│   ├── llm_recommender.py    # LLM integration
│   └── ...
├── ui/                       # Streamlit UI components
├── data/                     # POD Go model DB, artist maps
├── tests/                    # pytest test suite
├── Dockerfile
└── docker-compose.yml
```

## Environment Variables (Optional)

For LLM-enhanced recommendations, set one or more:

```bash
export ANTHROPIC_API_KEY=sk-...    # Claude
export OPENAI_API_KEY=sk-...       # OpenAI
export GOOGLE_API_KEY=...          # Gemini
```

## Running Tests

```bash
pytest tests/
```

## Tech Stack

| Area | Technology |
|------|-----------|
| Web Framework | Streamlit |
| Audio Analysis | librosa, scipy, soundfile |
| AI Separation | Demucs (htdemucs_6s), PyTorch |
| YouTube | yt-dlp |
| PDF Export | fpdf2 |
| Validation | pydantic |
| LLM (optional) | anthropic, openai, google-generativeai |

## License

MIT
