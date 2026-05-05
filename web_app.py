from flask import Flask, request, jsonify, render_template
import threading
import uuid
import os
import tempfile
from pathlib import Path

app = Flask(__name__)
jobs = {}


def process_job(job_id, audio_paths, model_size, language, metadata):
    try:
        jobs[job_id]['status'] = 'transcribing'

        import whisper
        model = whisper.load_model(model_size)

        all_timed_lines = []
        all_plain_texts = []
        detected_lang = ''
        time_offset = 0
        total = len(audio_paths)

        for i, audio_path in enumerate(audio_paths):
            jobs[job_id]['progress_detail'] = f'מתמלל קובץ {i + 1} מתוך {total}'
            options = {}
            if language:
                options['language'] = language
            result = model.transcribe(audio_path, **options, verbose=False)

            if not detected_lang:
                detected_lang = result.get('language', '')

            all_plain_texts.append(result['text'].strip())
            segments = result.get('segments', [])

            for seg in segments:
                start = int(seg['start']) + time_offset
                m, s = divmod(start, 60)
                all_timed_lines.append(f"[{m:02d}:{s:02d}] {seg['text'].strip()}")

            if segments:
                time_offset += int(segments[-1]['end']) + 1

        timed_transcript = '\n'.join(all_timed_lines)
        combined_text = '\n'.join(all_plain_texts)

        jobs[job_id]['status'] = 'summarizing'

        import anthropic
        api_key = os.environ.get('ANTHROPIC_API_KEY')
        if not api_key:
            raise Exception('מפתח ANTHROPIC_API_KEY לא מוגדר')

        client = anthropic.Anthropic(api_key=api_key)

        meta_lines = []
        if metadata.get('speaker1'):
            meta_lines.append(f"דובר 1: {metadata['speaker1']}")
        if metadata.get('speaker2'):
            meta_lines.append(f"דובר 2: {metadata['speaker2']}")
        if metadata.get('topic'):
            meta_lines.append(f"נושא השיחה: {metadata['topic']}")
        meta_block = ('\n\nמידע על המשתתפים:\n' + '\n'.join(meta_lines)) if meta_lines else ''

        prompt = f"""להלן תמלול של שיחה (שפה שזוהתה: {detected_lang}).{meta_block}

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
{combined_text}
---

כתוב את הסיכום בעברית."""

        message = client.messages.create(
            model='claude-sonnet-4-6',
            max_tokens=2048,
            messages=[{'role': 'user', 'content': prompt}]
        )
        summary = message.content[0].text

        jobs[job_id]['status'] = 'done'
        jobs[job_id]['result'] = {
            'summary': summary,
            'transcript': timed_transcript,
            'detected_lang': detected_lang,
            'metadata': metadata,
        }
    except Exception as e:
        jobs[job_id]['status'] = 'error'
        jobs[job_id]['error'] = str(e)
    finally:
        for audio_path in audio_paths:
            try:
                os.unlink(audio_path)
            except Exception:
                pass


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload():
    files = request.files.getlist('audio')
    model_size = request.form.get('model', 'base')
    language = request.form.get('language') or None
    metadata = {
        'speaker1': request.form.get('speaker1', '').strip(),
        'speaker2': request.form.get('speaker2', '').strip(),
        'topic': request.form.get('topic', '').strip(),
    }

    valid_files = [f for f in files if f and f.filename]
    if not valid_files:
        return jsonify({'error': 'לא נבחר קובץ'}), 400

    tmp_paths = []
    for file in valid_files:
        suffix = Path(file.filename).suffix
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
        tmp_path = tmp.name
        tmp.close()  # close before saving — required on Windows (exclusive file lock)
        file.save(tmp_path)
        tmp_paths.append(tmp_path)

    job_id = str(uuid.uuid4())
    jobs[job_id] = {'status': 'starting', 'file_count': len(tmp_paths)}

    thread = threading.Thread(target=process_job, args=(job_id, tmp_paths, model_size, language, metadata))
    thread.daemon = True
    thread.start()

    return jsonify({'job_id': job_id, 'file_count': len(tmp_paths)})


@app.route('/status/<job_id>')
def status(job_id):
    job = jobs.get(job_id)
    if not job:
        return jsonify({'error': 'משימה לא נמצאה'}), 404
    return jsonify(job)


if __name__ == '__main__':
    import webbrowser
    print("\n🎙️  מכונת תמלול וסיכום")
    print("─" * 35)
    print("פותח דפדפן בכתובת:  http://localhost:5000")
    print("לעצירה: לחץ Ctrl+C")
    print("─" * 35 + "\n")
    threading.Timer(1.5, lambda: webbrowser.open("http://localhost:5000")).start()
    app.run(debug=False, port=5000)
