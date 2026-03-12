# Claude Transcribe Plugin Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Claude Code plugin providing `/transcribe` slash command that converts video/audio → PDF transcript with optional summarization, using whisper.cpp + fpdf2.

**Architecture:** Slash command (markdown prompt) orchestrates Bash calls: ffmpeg extracts audio, whisper-cpp transcribes via Metal GPU, Claude summarizes in-context, Python script generates PDF. Plugin loaded via `--plugin-dir` or marketplace install.

**Tech Stack:** whisper.cpp, ffmpeg, Python 3 + fpdf2, Claude Code plugin system

---

## File Structure

```
~/git_tree/pen-pusher/
├── .claude-plugin/
│   └── plugin.json              # Plugin manifest
├── commands/
│   └── transcribe.md            # Slash command prompt
├── scripts/
│   └── generate_pdf.py          # PDF generation script
├── tests/
│   └── test_generate_pdf.py     # PDF generation tests
├── requirements.txt             # Python deps (fpdf2)
└── docs/
    └── superpowers/
        ├── specs/
        │   └── 2026-03-12-transcribe-plugin-design.md
        └── plans/
            └── 2026-03-12-transcribe-plugin.md
```

- **plugin.json** — minimal manifest: name, description, author
- **transcribe.md** — the slash command prompt; this IS the orchestration logic (Claude follows it)
- **generate_pdf.py** — standalone script: takes `--title`, `--date`, `--transcript`, `--summary`, `--output` → produces PDF
- **test_generate_pdf.py** — tests for the PDF script (the only testable code; the slash command is a prompt, not code)
- **requirements.txt** — `fpdf2`

---

## Chunk 1: Scaffold + PDF Generator

### Task 1: Initialize git repo and plugin scaffold

**Files:**
- Create: `.claude-plugin/plugin.json`
- Create: `requirements.txt`

- [ ] **Step 1: Init git repo**

```bash
cd ~/git_tree/pen-pusher
git init
```

- [ ] **Step 2: Create plugin manifest**

Create `.claude-plugin/plugin.json`:

```json
{
  "name": "pen-pusher",
  "description": "Transcribe and summarize audio/video files to PDF using whisper.cpp and Claude",
  "version": "1.0.0",
  "author": {
    "name": "adidonato"
  }
}
```

- [ ] **Step 3: Create requirements.txt**

```
fpdf2>=2.8.0
```

- [ ] **Step 4: Create .gitignore**

```
__pycache__/
*.pyc
.pytest_cache/
*.pdf
venv/
```

- [ ] **Step 5: Commit scaffold**

```bash
git add .claude-plugin/plugin.json requirements.txt .gitignore
git commit -m "chore: scaffold pen-pusher plugin with manifest and deps"
```

---

### Task 2: Write failing tests for generate_pdf.py

**Files:**
- Create: `tests/test_generate_pdf.py`

The PDF generator is the only real code in this plugin. We test it thoroughly before implementing.

- [ ] **Step 1: Write tests**

Create `tests/test_generate_pdf.py`:

```python
import subprocess
import sys
import os
import tempfile

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "scripts", "generate_pdf.py")


def run_script(*args):
    """Helper to invoke generate_pdf.py as a subprocess."""
    result = subprocess.run(
        [sys.executable, SCRIPT, *args],
        capture_output=True,
        text=True,
    )
    return result


def test_both_sections(tmp_path):
    """PDF with both summary and transcript includes both sections."""
    transcript = tmp_path / "transcript.txt"
    transcript.write_text("[00:00] Hello world\n[00:05] Testing one two three")

    summary = tmp_path / "summary.txt"
    summary.write_text("Key Points:\n- Greeting\n- Counting test")

    output = tmp_path / "output.pdf"

    result = run_script(
        "--title", "Test Recording",
        "--date", "2026-03-12",
        "--transcript", str(transcript),
        "--summary", str(summary),
        "--output", str(output),
    )

    assert result.returncode == 0, f"Script failed: {result.stderr}"
    assert output.exists()
    assert output.stat().st_size > 0


def test_transcript_only(tmp_path):
    """PDF with only transcript, no summary."""
    transcript = tmp_path / "transcript.txt"
    transcript.write_text("[00:00] Solo transcript line")

    output = tmp_path / "output.pdf"

    result = run_script(
        "--title", "Transcript Only",
        "--date", "2026-03-12",
        "--transcript", str(transcript),
        "--output", str(output),
    )

    assert result.returncode == 0, f"Script failed: {result.stderr}"
    assert output.exists()
    assert output.stat().st_size > 0


def test_summary_only(tmp_path):
    """PDF with only summary, no transcript."""
    summary = tmp_path / "summary.txt"
    summary.write_text("Key Points:\n- Just a summary")

    output = tmp_path / "output.pdf"

    result = run_script(
        "--title", "Summary Only",
        "--date", "2026-03-12",
        "--summary", str(summary),
        "--output", str(output),
    )

    assert result.returncode == 0, f"Script failed: {result.stderr}"
    assert output.exists()
    assert output.stat().st_size > 0


def test_missing_both_fails():
    """Script fails if neither --transcript nor --summary is provided."""
    with tempfile.TemporaryDirectory() as tmp:
        output = os.path.join(tmp, "output.pdf")
        result = run_script(
            "--title", "No Content",
            "--date", "2026-03-12",
            "--output", output,
        )
        assert result.returncode != 0


def test_nonexistent_transcript_fails():
    """Script fails if transcript file doesn't exist."""
    with tempfile.TemporaryDirectory() as tmp:
        output = os.path.join(tmp, "output.pdf")
        result = run_script(
            "--title", "Bad Path",
            "--date", "2026-03-12",
            "--transcript", "/nonexistent/path.txt",
            "--output", output,
        )
        assert result.returncode != 0


def test_creates_output_directory(tmp_path):
    """Script creates parent directories for output if they don't exist."""
    transcript = tmp_path / "transcript.txt"
    transcript.write_text("[00:00] Test")

    output = tmp_path / "subdir" / "nested" / "output.pdf"

    result = run_script(
        "--title", "Nested Output",
        "--date", "2026-03-12",
        "--transcript", str(transcript),
        "--output", str(output),
    )

    assert result.returncode == 0, f"Script failed: {result.stderr}"
    assert output.exists()


def test_utf8_content(tmp_path):
    """PDF handles non-ASCII/UTF-8 content."""
    transcript = tmp_path / "transcript.txt"
    transcript.write_text("[00:00] Bonjour le monde\n[00:05] Hola mundo\n[00:10] こんにちは")

    output = tmp_path / "output.pdf"

    result = run_script(
        "--title", "Multilingual Test",
        "--date", "2026-03-12",
        "--transcript", str(transcript),
        "--output", str(output),
    )

    assert result.returncode == 0, f"Script failed: {result.stderr}"
    assert output.exists()
    assert output.stat().st_size > 0


def test_long_transcript(tmp_path):
    """PDF handles a long transcript that spans multiple pages."""
    transcript = tmp_path / "transcript.txt"
    lines = [f"[{i // 60:02d}:{i % 60:02d}] Line number {i} with some filler text to make it longer." for i in range(200)]
    transcript.write_text("\n".join(lines))

    output = tmp_path / "output.pdf"

    result = run_script(
        "--title", "Long Transcript",
        "--date", "2026-03-12",
        "--transcript", str(transcript),
        "--output", str(output),
    )

    assert result.returncode == 0, f"Script failed: {result.stderr}"
    assert output.exists()
    # Multi-page PDF should be larger
    assert output.stat().st_size > 1000
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd ~/git_tree/pen-pusher
python3 -m pytest tests/test_generate_pdf.py -v
```

Expected: all tests FAIL (script doesn't exist yet)

- [ ] **Step 3: Commit failing tests**

```bash
git add tests/test_generate_pdf.py
git commit -m "test: add tests for PDF generation script"
```

---

### Task 3: Implement generate_pdf.py

**Files:**
- Create: `scripts/generate_pdf.py`

- [ ] **Step 1: Implement the script**

Create `scripts/generate_pdf.py`:

```python
#!/usr/bin/env python3
"""Generate a PDF from transcript and/or summary text files."""

import argparse
import os
import sys

from fpdf import FPDF


def parse_args():
    parser = argparse.ArgumentParser(description="Generate PDF from transcript/summary")
    parser.add_argument("--title", required=True, help="Document title")
    parser.add_argument("--date", required=True, help="Date string for subtitle")
    parser.add_argument("--output", required=True, help="Output PDF path")
    parser.add_argument("--transcript", help="Path to transcript text file")
    parser.add_argument("--summary", help="Path to summary text file")
    return parser.parse_args()


def read_file(path):
    if not os.path.exists(path):
        print(f"Error: file not found: {path}", file=sys.stderr)
        sys.exit(1)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def build_pdf(title, date, summary_text, transcript_text, output_path):
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()

    # Title
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, title, new_x="LMARGIN", new_y="NEXT")

    # Date
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 8, date, new_x="LMARGIN", new_y="NEXT")

    # Separator
    pdf.ln(4)
    pdf.set_draw_color(180, 180, 180)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(6)

    # Summary section
    if summary_text:
        pdf.set_font("Helvetica", "B", 14)
        pdf.cell(0, 10, "SUMMARY", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(0, 6, summary_text)
        pdf.ln(6)

        if transcript_text:
            pdf.set_draw_color(180, 180, 180)
            pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
            pdf.ln(6)

    # Transcript section
    if transcript_text:
        pdf.set_font("Helvetica", "B", 14)
        pdf.cell(0, 10, "FULL TRANSCRIPT", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)
        pdf.set_font("Helvetica", "", 11)
        for line in transcript_text.split("\n"):
            # Bold the timestamp portion if present
            if line.startswith("["):
                bracket_end = line.find("]")
                if bracket_end != -1:
                    timestamp = line[: bracket_end + 1]
                    rest = line[bracket_end + 1 :]
                    pdf.set_font("Helvetica", "B", 11)
                    pdf.write(6, timestamp)
                    pdf.set_font("Helvetica", "", 11)
                    pdf.write(6, rest)
                    pdf.ln(6)
                    continue
            pdf.multi_cell(0, 6, line)

    # Write output
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    pdf.output(output_path)


def main():
    args = parse_args()

    if not args.transcript and not args.summary:
        print("Error: at least one of --transcript or --summary is required", file=sys.stderr)
        sys.exit(1)

    summary_text = read_file(args.summary) if args.summary else None
    transcript_text = read_file(args.transcript) if args.transcript else None

    build_pdf(args.title, args.date, summary_text, transcript_text, args.output)
    print(f"PDF saved to: {args.output}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Run tests to verify they pass**

```bash
cd ~/git_tree/pen-pusher
pip3 install fpdf2
python3 -m pytest tests/test_generate_pdf.py -v
```

Expected: all 8 tests PASS

- [ ] **Step 3: Commit implementation**

```bash
git add scripts/generate_pdf.py
git commit -m "feat: implement PDF generation script with fpdf2"
```

---

## Chunk 2: Slash Command

### Task 4: Write the /transcribe slash command

**Files:**
- Create: `commands/transcribe.md`

This is the core of the plugin — a prompt that Claude follows to orchestrate the transcription pipeline.

- [ ] **Step 1: Create the slash command**

Create `commands/transcribe.md`:

````markdown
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

Determine the plugin root directory (where this command file lives, one level up):
```bash
PLUGIN_ROOT="$(dirname "$(dirname "$0")")"
```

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
- If `--summary-only`: omit `--transcript`
- If `--transcript-only`: omit `--summary`

## Step 9: Cleanup

```bash
rm -f /tmp/claude-transcribe-audio.wav /tmp/claude-transcribe-transcript.txt /tmp/claude-transcribe-summary.txt /tmp/claude-transcribe-result.json
```

## Step 10: Report

Tell the user:
- PDF saved to: `<output_path>`
- File size
- What it contains (summary, transcript, or both)
````

- [ ] **Step 2: Commit the slash command**

```bash
git add commands/transcribe.md
git commit -m "feat: add /transcribe slash command"
```

---

### Task 5: Move design spec into repo

**Files:**
- Move: design spec from Downloads into repo

- [ ] **Step 1: Copy spec to repo**

```bash
cp /Users/adidonato/Downloads/claude-transcribe/docs/superpowers/specs/2026-03-12-transcribe-plugin-design.md \
   ~/git_tree/pen-pusher/docs/superpowers/specs/
```

- [ ] **Step 2: Commit docs**

```bash
cd ~/git_tree/pen-pusher
git add docs/
git commit -m "docs: add design spec and implementation plan"
```

---

## Chunk 3: Smoke Test + Install

### Task 6: Manual smoke test

No automated test possible for the full pipeline (requires whisper-cpp + audio file). Verify manually.

- [ ] **Step 1: Install dependencies**

```bash
brew install ffmpeg whisper-cpp
whisper-cpp --download-model medium
pip3 install fpdf2
```

- [ ] **Step 2: Test PDF script standalone**

```bash
cd ~/git_tree/pen-pusher

echo "[00:00] Hello this is a test
[00:05] Testing the PDF generation
[00:10] Everything looks good" > /tmp/test-transcript.txt

echo "Key Points:
- This is a test recording
- PDF generation works" > /tmp/test-summary.txt

python3 scripts/generate_pdf.py \
  --title "Smoke Test" \
  --date "2026-03-12" \
  --transcript /tmp/test-transcript.txt \
  --summary /tmp/test-summary.txt \
  --output /tmp/smoke-test.pdf

open /tmp/smoke-test.pdf
```

Verify: PDF opens, has title, date, summary section, transcript section with bold timestamps.

- [ ] **Step 3: Test plugin loading**

```bash
claude --plugin-dir ~/git_tree/pen-pusher
```

Inside the session, type `/help` and verify `/transcribe` appears.

- [ ] **Step 4: Test full pipeline**

Inside the Claude session with the plugin loaded:
```
/transcribe /path/to/any/audio-or-video-file.mp4
```

Verify: PDF is generated with correct content.

---

### Task 7: Final commit and tag

- [ ] **Step 1: Final commit if any changes from smoke test**

```bash
cd ~/git_tree/pen-pusher
git add -A
git status
# Only commit if there are changes
git commit -m "fix: adjustments from smoke testing"
```

- [ ] **Step 2: Tag v1.0.0**

```bash
git tag v1.0.0
```
