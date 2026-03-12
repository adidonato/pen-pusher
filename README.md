# pen-pusher

A Claude Code plugin that transcribes and summarizes audio/video files to PDF.

Uses `whisper.cpp` (Metal-accelerated on Apple Silicon) for local transcription, Claude for summarization, and `fpdf2` for PDF generation. Supports local files and URLs (YouTube, Vimeo, direct links — anything `yt-dlp` handles).

## Install

### Prerequisites

```bash
brew install ffmpeg whisper-cpp yt-dlp
pip3 install fpdf2
```

Download a Whisper model (medium recommended):

```bash
mkdir -p ~/.local/share/whisper-cpp/models
curl -L -o ~/.local/share/whisper-cpp/models/ggml-medium.bin \
  https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-medium.bin
```

### Plugin

```bash
claude --plugin-dir /path/to/pen-pusher
```

Or install persistently:

```bash
claude plugin install pen-pusher@your-marketplace
```

## Usage

```
/transcribe <file-or-url> [flags]
```

### Examples

```bash
# Local file
/transcribe meeting.mp4

# YouTube video
/transcribe https://www.youtube.com/watch?v=dQw4w9WgXcQ

# Direct URL to audio file
/transcribe https://example.com/podcast.mp3

# Summary only, save to specific path
/transcribe lecture.wav --summary-only --output ~/notes/lecture.pdf

# Full transcript only, use larger model
/transcribe interview.mkv --transcript-only --model large-v3

# Combine flags
/transcribe https://vimeo.com/123456 --summary-only --model small --output ./out/
```

### Flags

| Flag | Default | Description |
|------|---------|-------------|
| `--summary-only` | off | PDF contains only the summary |
| `--transcript-only` | off | PDF contains only the full transcript |
| `--model <size>` | `medium` | Whisper model: `tiny`, `base`, `small`, `medium`, `large-v3` |
| `--output <path>` | ask | Output path (file or directory) |

## How It Works

```
Input (file or URL)
  │
  ├─ URL? ──→ yt-dlp downloads audio
  │
  ▼
ffmpeg ──→ extract/convert to 16kHz WAV
  │
  ▼
whisper-cli ──→ transcribe via Metal GPU
  │
  ▼
Claude ──→ summarize (in-context, no API call)
  │
  ▼
generate_pdf.py ──→ PDF with summary + transcript
```

## Whisper Models

| Model | Size | Speed | Quality |
|-------|------|-------|---------|
| `tiny` | 75 MB | Fastest | Rough drafts |
| `base` | 142 MB | Very fast | Decent for clear audio |
| `small` | 466 MB | Fast | Good for most use |
| `medium` | 1.5 GB | Moderate | Best balance |
| `large-v3` | 3.1 GB | Slow | Best accuracy |

Models are stored in `~/.local/share/whisper-cpp/models/`.

## Project Structure

```
pen-pusher/
├── .claude-plugin/
│   └── plugin.json        # Plugin manifest
├── commands/
│   └── transcribe.md      # /transcribe slash command
├── scripts/
│   └── generate_pdf.py    # PDF generation (fpdf2)
├── tests/
│   └── test_generate_pdf.py
└── requirements.txt       # Python dependencies
```
