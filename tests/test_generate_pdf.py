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
    assert output.stat().st_size > 1000
