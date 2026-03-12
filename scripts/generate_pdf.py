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


UNICODE_FONT_PATHS = [
    "/Library/Fonts/Arial Unicode.ttf",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
]


def setup_fonts(pdf):
    """Register a Unicode font if available, otherwise fall back to Helvetica."""
    for path in UNICODE_FONT_PATHS:
        if os.path.exists(path):
            pdf.add_font("UniFont", "", path, uni=True)
            pdf.add_font("UniFont", "B", path, uni=True)
            return "UniFont"
    return "Helvetica"


def build_pdf(title, date, summary_text, transcript_text, output_path):
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()

    font = setup_fonts(pdf)

    # Title
    pdf.set_font(font, "B", 16)
    pdf.cell(0, 10, title, new_x="LMARGIN", new_y="NEXT")

    # Date
    pdf.set_font(font, "", 11)
    pdf.cell(0, 8, date, new_x="LMARGIN", new_y="NEXT")

    # Separator
    pdf.ln(4)
    pdf.set_draw_color(180, 180, 180)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(6)

    # Summary section
    if summary_text:
        pdf.set_font(font, "B", 14)
        pdf.cell(0, 10, "SUMMARY", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)
        pdf.set_font(font, "", 11)
        pdf.multi_cell(0, 6, summary_text)
        pdf.ln(6)

        if transcript_text:
            pdf.set_draw_color(180, 180, 180)
            pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
            pdf.ln(6)

    # Transcript section
    if transcript_text:
        pdf.set_font(font, "B", 14)
        pdf.cell(0, 10, "FULL TRANSCRIPT", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)
        pdf.set_font(font, "", 11)
        for line in transcript_text.split("\n"):
            if line.startswith("["):
                bracket_end = line.find("]")
                if bracket_end != -1:
                    timestamp = line[: bracket_end + 1]
                    rest = line[bracket_end + 1 :]
                    pdf.set_font(font, "B", 11)
                    pdf.write(6, timestamp)
                    pdf.set_font(font, "", 11)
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
