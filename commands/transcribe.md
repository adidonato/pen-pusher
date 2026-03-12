---
description: Transcribe and summarize audio/video files to PDF
argument-hint: <file> [--summary-only] [--transcript-only] [--model <size>] [--output <path>]
allowed-tools: [Bash, Read, Write]
---

# Transcribe Audio/Video to PDF

You are orchestrating a transcription pipeline. Follow these steps exactly.

## Arguments

The user provided: $ARGUMENTS

Parse the following from the arguments:
- **file** (required): first positional argument — path to audio/video file
- **--summary-only**: if present, PDF contains only the summary
- **--transcript-only**: if present, PDF contains only the transcript
- **--model <size>**: whisper model size (default: `medium`). Options: tiny, base, small, medium, large-v3
- **--output <path>**: output PDF path. If a directory, derive filename from input file. If omitted, ask the user where to save.

## Step 1: Validate

1. Check the input file exists:
   ```bash
   test -f "<file>" && echo "EXISTS" || echo "NOT_FOUND"
   ```
2. If NOT_FOUND, tell the user and stop.

## Step 2: Check Prerequisites

Run these checks:
```bash
which ffmpeg && echo "ffmpeg: OK" || echo "ffmpeg: MISSING - install with: brew install ffmpeg"
which whisper-cpp && echo "whisper-cpp: OK" || echo "whisper-cpp: MISSING - install with: brew install whisper-cpp"
python3 -c "import fpdf; print('fpdf2: OK')" 2>/dev/null || echo "fpdf2: MISSING - install with: pip3 install fpdf2"
```

If anything is MISSING, report all missing dependencies with install commands and stop.

## Step 3: Determine Whisper Model Path

Find the model file:
```bash
WHISPER_MODEL_DIR=""
if [ -d "/opt/homebrew/share/whisper-cpp/models" ]; then
    WHISPER_MODEL_DIR="/opt/homebrew/share/whisper-cpp/models"
elif [ -d "/usr/local/share/whisper-cpp/models" ]; then
    WHISPER_MODEL_DIR="/usr/local/share/whisper-cpp/models"
fi
echo "Model dir: $WHISPER_MODEL_DIR"
ls "$WHISPER_MODEL_DIR"/ggml-*.bin 2>/dev/null
```

Check if `ggml-{model}.bin` exists. If not, tell the user:
```
Model not found. Download it with: whisper-cpp --download-model {model}
```

## Step 4: Extract Audio

Probe the input file:
```bash
ffmpeg -i "<file>" 2>&1 | grep -E "Video:|Audio:"
```

Extract/convert audio to 16kHz mono WAV:
```bash
ffmpeg -y -i "<file>" -vn -acodec pcm_s16le -ar 16000 -ac 1 /tmp/claude-transcribe-audio.wav
```

If ffmpeg fails, report the error and stop.

## Step 5: Transcribe

Run whisper-cpp:
```bash
whisper-cpp -m "$WHISPER_MODEL_DIR/ggml-{model}.bin" -f /tmp/claude-transcribe-audio.wav -oj -of /tmp/claude-transcribe-result
```

This produces `/tmp/claude-transcribe-result.json`. Parse the JSON to extract segments:
```bash
cat /tmp/claude-transcribe-result.json
```

Read the JSON output. Format it into a clean transcript with timestamps:
```
[MM:SS] text of segment
[MM:SS] text of next segment
```

Write the formatted transcript to `/tmp/claude-transcribe-transcript.txt` using the Write tool.

## Step 6: Summarize (if needed)

If `--transcript-only` was NOT set:

Read `/tmp/claude-transcribe-transcript.txt` and generate a structured summary with:

**Key Points:**
- 5-10 bullet points capturing the main ideas

**Action Items:** (if any tasks or follow-ups were mentioned)
- List them

**Topics Covered:**
- Brief list of subjects discussed

Write the summary to `/tmp/claude-transcribe-summary.txt` using the Write tool.

## Step 7: Determine Output Path

If `--output` was provided:
- If it's a directory, use `<directory>/<input_filename_without_ext>.pdf`
- If it's a file path, use it directly

If `--output` was NOT provided:
- Ask the user: "Where should I save the PDF? (provide a file path or directory)"
- Wait for their response before continuing.

## Step 8: Generate PDF

Build the command based on flags:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/generate_pdf.py" \
  --title "Transcript: <original_filename>" \
  --date "<today's date>" \
  --transcript /tmp/claude-transcribe-transcript.txt \
  --summary /tmp/claude-transcribe-summary.txt \
  --output "<output_path>"
```

Adjust the command:
- If `--summary-only`: omit the `--transcript` flag
- If `--transcript-only`: omit the `--summary` flag

## Step 9: Cleanup

```bash
rm -f /tmp/claude-transcribe-audio.wav /tmp/claude-transcribe-transcript.txt /tmp/claude-transcribe-summary.txt /tmp/claude-transcribe-result.json
```

## Step 10: Report

Tell the user:
- PDF saved to: `<output_path>`
- What it contains (summary, transcript, or both)
