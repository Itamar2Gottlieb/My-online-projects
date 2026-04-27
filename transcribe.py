#!/usr/bin/env python3
"""
מכונת תמלול וסיכום שיחות
Audio transcription + conversation summary using Whisper + Claude
"""

import sys
import os
import argparse
import textwrap
from datetime import datetime
from pathlib import Path


SUPPORTED_FORMATS = {".mp3", ".mp4", ".wav", ".m4a", ".ogg", ".flac", ".webm", ".aac", ".wma"}


def check_dependencies():
    missing = []
    try:
        import whisper
    except ImportError:
        missing.append("openai-whisper")
    try:
        import anthropic
    except ImportError:
        missing.append("anthropic")
    if missing:
        print("חסרות ספריות נדרשות. מריץ התקנה...")
        for pkg in missing:
            os.system(f"pip install {pkg}")
        print("ההתקנה הושלמה. אנא הפעל מחדש.\n")
        if "openai-whisper" in missing:
            print("הערה: openai-whisper ידרוש הורדת מודל בהפעלה הראשונה (~150MB)")
        sys.exit(0)


def transcribe_audio(audio_path: str, model_size: str = "base", language: str = None) -> dict:
    import whisper

    print(f"טוען מודל Whisper ({model_size})...")
    model = whisper.load_model(model_size)

    options = {}
    if language:
        options["language"] = language

    print(f"מתמלל: {Path(audio_path).name}")
    result = model.transcribe(audio_path, **options, verbose=False)

    return {
        "text": result["text"].strip(),
        "language": result.get("language", "unknown"),
        "segments": result.get("segments", []),
    }


def format_transcript_with_timestamps(segments: list) -> str:
    lines = []
    for seg in segments:
        start = int(seg["start"])
        minutes, seconds = divmod(start, 60)
        timestamp = f"[{minutes:02d}:{seconds:02d}]"
        lines.append(f"{timestamp} {seg['text'].strip()}")
    return "\n".join(lines)


def summarize_transcript(transcript: str, language_hint: str = "") -> str:
    import anthropic

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("שגיאה: משתנה הסביבה ANTHROPIC_API_KEY לא מוגדר.")
        print("הגדר אותו עם: set ANTHROPIC_API_KEY=your_key_here")
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)

    lang_note = f"(שפת התמלול שזוהתה: {language_hint})" if language_hint else ""

    prompt = f"""להלן תמלול של שיחה {lang_note}.

אנא ספק סיכום מסודר הכולל:

## 📋 סיכום כללי
תיאור קצר (2–4 משפטים) של מה השיחה עסקה בה.

## 🔑 נקודות מפתח
רשימת הנושאים והנקודות החשובות שעלו בשיחה.

## ✅ החלטות ופעולות
החלטות שהתקבלו ומשימות שסוכמו (אם היו). אם לא היו — ציין זאת.

## 👥 משתתפים
שמות או תפקידים של המשתתפים, אם ניתן לזהות מהתמלול.

## 🗒️ הערות נוספות
כל מידע חשוב שלא נכנס לקטגוריות הקודמות.

---
תמלול השיחה:
{transcript}
---

כתוב את הסיכום בעברית בצורה ברורה ותמציתית."""

    print("מסכם שיחה עם Claude...")
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        messages=[{"role": "user", "content": prompt}],
    )

    return message.content[0].text


def save_output(audio_path: str, transcript_data: dict, summary: str, output_path: str):
    timestamp = datetime.now().strftime("%d/%m/%Y %H:%M")
    audio_name = Path(audio_path).name
    lang = transcript_data.get("language", "")
    transcript_text = transcript_data["text"]
    timed_transcript = format_transcript_with_timestamps(transcript_data.get("segments", []))

    content = f"""# תמלול וסיכום שיחה

**קובץ:** {audio_name}
**תאריך עיבוד:** {timestamp}
**שפה שזוהתה:** {lang}

---

{summary}

---

## 📝 תמלול מלא

{timed_transcript if timed_transcript else transcript_text}
"""

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(content)

    print(f"\nהפלט נשמר ל: {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description="מכונת תמלול וסיכום שיחות",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""
        דוגמאות שימוש:
          python transcribe.py recording.mp3
          python transcribe.py meeting.wav --model medium --output summary.md
          python transcribe.py interview.m4a --lang he --transcript-only

        גדלי מודל Whisper (מהיר→מדויק):
          tiny | base | small | medium | large
        """),
    )
    parser.add_argument("audio_file", help="נתיב לקובץ האודיו")
    parser.add_argument(
        "--model", "-m",
        default="base",
        choices=["tiny", "base", "small", "medium", "large"],
        help="גודל מודל Whisper (ברירת מחדל: base)",
    )
    parser.add_argument("--lang", "-l", default=None, help="קוד שפה (he, en, ar...) — אוטומטי אם לא צוין")
    parser.add_argument("--output", "-o", help="שמור פלט לקובץ .md (ברירת מחדל: שם הקובץ + _summary.md)")
    parser.add_argument("--transcript-only", action="store_true", help="תמלול בלבד, ללא סיכום")
    parser.add_argument("--no-timestamps", action="store_true", help="הצג תמלול ללא חותמות זמן")

    args = parser.parse_args()

    # Validate audio file
    audio_path = Path(args.audio_file)
    if not audio_path.exists():
        print(f"שגיאה: הקובץ '{args.audio_file}' לא נמצא.")
        sys.exit(1)
    if audio_path.suffix.lower() not in SUPPORTED_FORMATS:
        print(f"אזהרה: הפורמט '{audio_path.suffix}' אינו מוכר. מנסה בכל זאת...")

    check_dependencies()

    # Transcribe
    transcript_data = transcribe_audio(str(audio_path), model_size=args.model, language=args.lang)
    transcript_text = transcript_data["text"]
    detected_lang = transcript_data.get("language", "")

    print(f"\nשפה שזוהתה: {detected_lang}")
    print(f"\n{'─'*50}")
    print("תמלול:")
    print('─'*50)
    if args.no_timestamps:
        print(transcript_text)
    else:
        timed = format_transcript_with_timestamps(transcript_data.get("segments", []))
        print(timed if timed else transcript_text)
    print('─'*50)

    if args.transcript_only:
        output = args.output or str(audio_path.with_suffix("")) + "_transcript.md"
        timed = format_transcript_with_timestamps(transcript_data.get("segments", []))
        with open(output, "w", encoding="utf-8") as f:
            f.write(f"# תמלול: {audio_path.name}\n\n")
            f.write(timed if (timed and not args.no_timestamps) else transcript_text)
        print(f"\nתמלול נשמר ל: {output}")
        return

    # Summarize
    summary = summarize_transcript(transcript_text, language_hint=detected_lang)

    print(f"\n{'─'*50}")
    print("סיכום:")
    print('─'*50)
    print(summary)

    # Save output
    output_path = args.output or str(audio_path.with_suffix("")) + "_summary.md"
    save_output(str(audio_path), transcript_data, summary, output_path)


if __name__ == "__main__":
    main()
