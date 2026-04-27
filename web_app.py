from flask import Flask, request, jsonify, render_template
import threading
import uuid
import os
import tempfile
from pathlib import Path

app = Flask(__name__)
jobs = {}


def process_audio(job_id, audio_path, model_size, language):
    try:
        jobs[job_id]['status'] = 'transcribing'

        import whisper
        model = whisper.load_model(model_size)
        options = {}
        if language:
            options['language'] = language
        result = model.transcribe(audio_path, **options, verbose=False)
        transcript = result['text'].strip()
        detected_lang = result.get('language', '')
        segments = result.get('segments', [])

        timed_lines = []
        for seg in segments:
            start = int(seg['start'])
            m, s = divmod(start, 60)
            timed_lines.append(f"[{m:02d}:{s:02d}] {seg['text'].strip()}")
        timed_transcript = '\n'.join(timed_lines)

        jobs[job_id]['status'] = 'summarizing'

        import anthropic
        api_key = os.environ.get('ANTHROPIC_API_KEY')
        if not api_key:
            raise Exception('מפתח ANTHROPIC_API_KEY לא מוגדר')

        client = anthropic.Anthropic(api_key=api_key)
        prompt = f"""להלן תמלול של שיחה (שפה שזוהתה: {detected_lang}).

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
        }
    except Exception as e:
        jobs[job_id]['status'] = 'error'
        jobs[job_id]['error'] = str(e)
    finally:
        try:
            os.unlink(audio_path)
        except Exception:
            pass


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload():
    file = request.files.get('audio')
    model_size = request.form.get('model', 'base')
    language = request.form.get('language') or None

    if not file:
        return jsonify({'error': 'לא נבחר קובץ'}), 400

    suffix = Path(file.filename).suffix
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        file.save(tmp.name)
        tmp_path = tmp.name

    job_id = str(uuid.uuid4())
    jobs[job_id] = {'status': 'starting'}

    thread = threading.Thread(target=process_audio, args=(job_id, tmp_path, model_size, language))
    thread.daemon = True
    thread.start()

    return jsonify({'job_id': job_id})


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
