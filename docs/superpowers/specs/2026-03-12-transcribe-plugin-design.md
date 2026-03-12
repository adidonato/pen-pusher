# Claude Transcribe Plugin — Design Spec

## Overview

A Claude Code plugin providing a `/transcribe` slash command that converts video/audio files into summarized PDF transcripts. Uses a hybrid approach: `whisper.cpp` (Metal-accelerated on Apple Silicon) for transcription, Claude CLI's own context for summarization, and a Python script (`fpdf2`) for PDF generation.

## Plugin Structure

```
claude-transcribe/
├── .claude-plugin/
│   └── plugin.json              # Plugin metadata
├── commands/
│   └── transcribe.md            # Slash command definition
├── scripts/
│   └── generate_pdf.py          # PDF generation script
└── requirements.txt             # Python dependencies (fpdf2)
```

## Command Interface

```
/transcribe <file> [flags]
```

### Arguments

| Argument | Required | Description |
|----------|----------|-------------|
| `<file>` | Yes | Path to video or audio file |

### Flags

| Flag | Default | Description |
|------|---------|-------------|
| `--summary-only` | off | PDF contains only the summary |
| `--transcript-only` | off | PDF contains only the full transcript |
| `--model <size>` | `medium` | Whisper model: tiny, base, small, medium, large-v3 |
| `--output <path>` | ask user | Output directory or file path for the PDF |

If neither `--summary-only` nor `--transcript-only` is specified, the PDF includes both.

If `--output` is not specified, Claude asks the user where to save before generating.

### Examples

```
/transcribe meeting.mp4
/transcribe lecture.wav --summary-only --model large-v3
/transcribe podcast.mp3 --transcript-only --output ~/transcripts/
/transcribe interview.mkv --model small --output ./notes/interview.pdf
```

## Prerequisites

| Dependency | Purpose | Install |
|------------|---------|---------|
| `ffmpeg` | Extract audio from video, format conversion | `brew install ffmpeg` |
| `whisper-cpp` | Local speech-to-text (Metal GPU on Mac) | `brew install whisper-cpp` |
| Whisper model file | Model weights for transcription | `whisper-cpp --download-model medium` |
| `python3` | Run PDF generation script | Pre-installed on macOS |
| `fpdf2` | PDF generation library | `pip3 install fpdf2` |

The slash command checks for all prerequisites before running and reports what's missing with install instructions.

## Execution Flow

### Step 1: Parse Arguments

The slash command receives `$ARGUMENTS` and extracts:
- File path (required, first positional argument)
- Flags: `--summary-only`, `--transcript-only`, `--model`, `--output`

Validation:
- File must exist and be readable
- If `--output` is a directory, derive filename from input (e.g., `video.mp4` → `video.pdf`)
- If `--output` is omitted, ask the user for output path

### Step 2: Check Prerequisites

Run quick checks via Bash:
```bash
which ffmpeg
which whisper-cpp
python3 -c "import fpdf"
```

If anything is missing, report it with install command and stop.

### Step 3: Extract Audio

Probe the file to determine if it's video or audio:
```bash
ffmpeg -i input_file 2>&1 | grep "Video:"
```

If video stream detected, extract audio:
```bash
ffmpeg -i input_file -vn -acodec pcm_s16le -ar 16000 -ac 1 /tmp/claude-transcribe-audio.wav
```

If already audio, convert to wav for whisper-cpp compatibility:
```bash
ffmpeg -i input_file -acodec pcm_s16le -ar 16000 -ac 1 /tmp/claude-transcribe-audio.wav
```

The `-ar 16000 -ac 1` flags downsample to 16kHz mono, which is what Whisper expects and processes fastest.

### Step 4: Transcribe with whisper-cpp

```bash
whisper-cpp -m /path/to/ggml-{model}.bin -f /tmp/claude-transcribe-audio.wav -oj
```

The `-oj` flag outputs JSON with timestamps. Parse the JSON to extract segments:

```json
{
  "transcription": [
    {"timestamps": {"from": "00:00:00", "to": "00:00:05"}, "text": "Hello everyone..."},
    ...
  ]
}
```

Format into readable transcript with timestamps:
```
[00:00] Hello everyone...
[00:05] Today we're going to discuss...
```

Write to `/tmp/claude-transcribe-transcript.txt`.

### Step 5: Summarize (Claude in-context)

Unless `--transcript-only` is set, Claude reads the transcript text and generates a structured summary containing:
- **Key Points:** 5-10 bullet points capturing main ideas
- **Action Items:** Any tasks or follow-ups mentioned (if applicable)
- **Topics Covered:** Brief list of subjects discussed

Claude writes the summary to `/tmp/claude-transcribe-summary.txt`.

This step happens naturally — the slash command prompt instructs Claude to read the transcript file and produce the summary. No external API call needed.

### Step 6: Generate PDF

```bash
python3 /path/to/plugin/scripts/generate_pdf.py \
  --title "Transcript: filename" \
  --date "2026-03-12" \
  --transcript /tmp/claude-transcribe-transcript.txt \
  --summary /tmp/claude-transcribe-summary.txt \
  --output /path/to/output.pdf
```

Flags `--transcript` and `--summary` are conditionally included based on user flags:
- `--summary-only` → only pass `--summary`
- `--transcript-only` → only pass `--transcript`
- Default → pass both

### Step 7: Cleanup

Remove temp files:
```bash
rm -f /tmp/claude-transcribe-audio.wav
rm -f /tmp/claude-transcribe-transcript.txt
rm -f /tmp/claude-transcribe-summary.txt
```

Report success with the output PDF path.

## PDF Layout

```
┌─────────────────────────────────────┐
│  TRANSCRIPT: filename.mp4           │  Title (bold, large)
│  March 12, 2026                     │  Date
│─────────────────────────────────────│
│                                     │
│  SUMMARY                            │  Section header (if included)
│  Key Points:                        │
│  • Key point 1                      │
│  • Key point 2                      │
│                                     │
│  Action Items:                      │
│  • Action item 1                    │
│                                     │
│  Topics Covered:                    │
│  • Topic 1, Topic 2                 │
│                                     │
│─────────────────────────────────────│
│                                     │
│  FULL TRANSCRIPT                    │  Section header (if included)
│  [00:00] Speaker text here...       │
│  [00:15] More text continues...     │
│  [01:22] And so on...              │
│                                     │
└─────────────────────────────────────┘
```

- Font: Helvetica (built into fpdf2, no external fonts needed)
- Title: 16pt bold
- Section headers: 14pt bold
- Body text: 11pt regular
- Timestamps: 11pt bold
- UTF-8 support enabled for non-English transcriptions
- Automatic page breaks

## generate_pdf.py Interface

```
usage: generate_pdf.py [-h] --title TITLE --date DATE --output OUTPUT
                       [--transcript FILE] [--summary FILE]

Arguments:
  --title       Document title
  --date        Date string for subtitle
  --output      Output PDF path
  --transcript  Path to transcript text file
  --summary     Path to summary text file

At least one of --transcript or --summary is required.
```

The script reads the text files, formats them into sections, and writes the PDF. It is a standalone script with no knowledge of whisper-cpp or Claude — it just takes text files and produces a PDF.

## Whisper Model Location

whisper-cpp models are typically stored at:
- Homebrew default: `/usr/local/share/whisper-cpp/models/` or `/opt/homebrew/share/whisper-cpp/models/`
- The command detects the location by checking both paths

Model file naming: `ggml-{size}.bin` (e.g., `ggml-medium.bin`)

If the requested model isn't downloaded, report it and suggest:
```
whisper-cpp --download-model {size}
```

## Error Handling

| Error | Behavior |
|-------|----------|
| File not found | Report error, stop |
| Missing dependency | List what's missing with install commands, stop |
| FFmpeg extraction fails | Report ffmpeg error output, stop |
| Whisper model not found | Suggest download command, stop |
| Whisper transcription fails | Report whisper-cpp error output, stop |
| PDF generation fails | Report Python error, stop |
| Empty transcript | Warn user, ask if they want to proceed with empty PDF |

All errors are reported clearly with actionable next steps. No silent failures.

## Slash Command Frontmatter

```yaml
---
description: Transcribe and summarize audio/video files to PDF
argument-hint: <file> [--summary-only] [--transcript-only] [--model <size>] [--output <path>]
allowed-tools: [Bash, Read, Write]
---
```

## Installation

```bash
/install-plugin /path/to/claude-transcribe
```

Then restart Claude Code session. `/transcribe` will appear in `/help`.

## Scope & Non-Goals

**In scope:**
- Single file transcription per invocation
- English and multilingual (Whisper handles this natively)
- Local processing only (no cloud APIs)

**Not in scope:**
- Batch processing of multiple files
- Speaker diarization (who said what)
- Real-time/streaming transcription
- Subtitle file generation (srt/vtt)
- GUI or web interface
