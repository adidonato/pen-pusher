---
description: Transcribe and summarize audio/video files (or URLs) to PDF
argument-hint: <file-or-url> [--summary-only] [--transcript-only] [--model <size>] [--output <path>]
allowed-tools: [Bash, Read, Write]
---

# Transcribe Audio/Video to PDF

You are orchestrating a transcription pipeline. Follow these steps exactly.

## Arguments

The user provided: $ARGUMENTS

Parse the following from the arguments:
- **source** (required): first positional argument — a local file path OR a URL (http/https)
- **--summary-only**: if present, PDF contains only the summary
- **--transcript-only**: if present, PDF contains only the transcript
- **--model <size>**: whisper model size (default: `medium`). Options: tiny, base, small, medium, large-v3
- **--output <path>**: output PDF path. If a directory, derive filename from input. If omitted, ask the user where to save.

## Step 1: Determine Source Type

Check if the source starts with `http://` or `https://`. If so, it's a URL. Otherwise, it's a local file.

**If URL — download with yt-dlp:**
```bash
yt-dlp -f "bestaudio" -o "/tmp/claude-transcribe-download.%(ext)s" --no-playlist "<url>" 2>&1
```

If that fails (no audio-only format), fall back to best combined format:
```bash
yt-dlp -f "best" -o "/tmp/claude-transcribe-download.%(ext)s" --no-playlist "<url>" 2>&1
```

After download, find the downloaded file:
```bash
ls -t /tmp/claude-transcribe-download.* 2>/dev/null | head -1
```

Use the downloaded file as the input for the rest of the pipeline. Extract the original title for the PDF:
```bash
yt-dlp --get-title --no-playlist "<url>" 2>/dev/null
```

If yt-dlp fails entirely, report the error and stop.

**If local file — validate it exists:**
```bash
test -f "<file>" && echo "EXISTS" || echo "NOT_FOUND"
```
If NOT_FOUND, tell the user and stop.

## Step 2: Check Prerequisites

Run these checks:
```bash
which ffmpeg && echo "ffmpeg: OK" || echo "ffmpeg: MISSING - install with: brew install ffmpeg"
which whisper-cli && echo "whisper-cli: OK" || echo "whisper-cli: MISSING - install with: brew install whisper-cpp"
python3 -c "import fpdf; print('fpdf2: OK')" 2>/dev/null || echo "fpdf2: MISSING - install with: pip3 install fpdf2"
```

If source is a URL, also check:
```bash
which yt-dlp && echo "yt-dlp: OK" || echo "yt-dlp: MISSING - install with: brew install yt-dlp"
```

If anything is MISSING, report all missing dependencies with install commands and stop.

## Step 3: Determine Whisper Model Path

Find the model file. Check these locations in order:
```bash
for dir in "$HOME/.local/share/whisper-cpp/models" "/opt/homebrew/share/whisper-cpp/models" "/usr/local/share/whisper-cpp/models"; do
    if [ -d "$dir" ]; then
        echo "Found model dir: $dir"
        ls "$dir"/ggml-*.bin 2>/dev/null
    fi
done
```

Use the first directory that contains `ggml-{model}.bin`. If not found, tell the user:
```
Model "ggml-{model}.bin" not found. Download it with:
  curl -L -o ~/.local/share/whisper-cpp/models/ggml-{model}.bin \
    https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-{model}.bin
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

Run whisper-cli:
```bash
whisper-cli -m "<model_path>/ggml-{model}.bin" /tmp/claude-transcribe-audio.wav -oj -of /tmp/claude-transcribe-result
```

This produces `/tmp/claude-transcribe-result.json`. Read the JSON:
```bash
cat /tmp/claude-transcribe-result.json
```

Format it into a clean transcript with timestamps:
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

Determine the title:
- If source was a URL: use the title retrieved from yt-dlp
- If source was a local file: use the filename

Build the command based on flags:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/generate_pdf.py" \
  --title "Transcript: <title>" \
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
rm -f /tmp/claude-transcribe-audio.wav /tmp/claude-transcribe-transcript.txt /tmp/claude-transcribe-summary.txt /tmp/claude-transcribe-result.json /tmp/claude-transcribe-download.*
```

## Step 10: Report

Tell the user:
- PDF saved to: `<output_path>`
- What it contains (summary, transcript, or both)
- If URL source: the original title of the video/audio
