import streamlit as st
import tempfile
import os
from pathlib import Path
from datetime import datetime

st.set_page_config(
    page_title="מכונת תמלול וסיכום",
    page_icon="🎙️",
    layout="centered"
)

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Heebo:wght@300;400;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Heebo', sans-serif;
        direction: rtl;
    }

    .hero {
        text-align: center;
        padding: 40px 20px 24px 20px;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        border-radius: 20px;
        color: white;
        margin-bottom: 32px;
    }
    .hero h1 {
        font-size: 2.4rem;
        font-weight: 700;
        margin-bottom: 8px;
        letter-spacing: -0.5px;
    }
    .hero p {
        font-size: 1.05rem;
        opacity: 0.88;
        margin: 0;
    }

    .card {
        background: white;
        border-radius: 16px;
        padding: 28px;
        border: 1px solid #ececec;
        box-shadow: 0 2px 12px rgba(0,0,0,0.06);
        margin-bottom: 20px;
    }

    .summary-box {
        background: #f7f9ff;
        border-radius: 14px;
        padding: 28px;
        border: 1.5px solid #d0d9ff;
        margin-top: 12px;
        line-height: 1.8;
        direction: rtl;
        text-align: right;
    }
    .transcript-box {
        background: #fffbf0;
        border-radius: 14px;
        padding: 20px;
        border: 1.5px solid #ffe58f;
        font-family: 'Courier New', monospace;
        font-size: 13px;
        line-height: 1.7;
        margin-top: 12px;
        white-space: pre-wrap;
        direction: ltr;
        text-align: left;
    }

    .section-title {
        text-align: center;
        font-size: 1.3rem;
        font-weight: 600;
        color: #333;
        margin: 28px 0 12px 0;
    }

    .stButton > button {
        border-radius: 12px !important;
        font-size: 1.05rem !important;
        font-weight: 600 !important;
        padding: 0.6rem 1.2rem !important;
        transition: transform 0.1s ease !important;
    }
    .stButton > button:hover {
        transform: translateY(-1px) !important;
    }

    .stSelectbox label, .stFileUploader label {
        font-weight: 600;
        color: #444;
    }

    footer { text-align: center; color: #aaa; margin-top: 40px; }
</style>
""", unsafe_allow_html=True)

# Hero header
st.markdown("""
<div class="hero">
    <h1>🎙️ מכונת תמלול וסיכום</h1>
    <p>העלה קובץ אודיו — האפליקציה תתמלל ותסכם עבורך את השיחה באופן אוטומטי</p>
</div>
""", unsafe_allow_html=True)

# Upload + settings card
with st.container():
    uploaded_file = st.file_uploader(
        "בחר קובץ אודיו",
        type=["mp3", "mp4", "wav", "m4a", "ogg", "flac", "webm", "aac"],
        help="פורמטים נתמכים: mp3, mp4, wav, m4a, ogg, flac, webm, aac"
    )

    col1, col2 = st.columns(2)
    with col1:
        model_size = st.selectbox(
            "דיוק התמלול",
            options=["tiny", "base", "small", "medium"],
            index=1,
            format_func=lambda x: {
                "tiny": "⚡ מהיר (פחות מדויק)",
                "base": "✅ רגיל (מומלץ)",
                "small": "🔍 מדויק (איטי יותר)",
                "medium": "🎯 מדויק מאוד (איטי)"
            }[x]
        )
    with col2:
        language = st.selectbox(
            "שפה",
            options=["אוטומטי", "עברית", "אנגלית", "ערבית", "רוסית"],
            index=0
        )

lang_map = {"אוטומטי": None, "עברית": "he", "אנגלית": "en", "ערבית": "ar", "רוסית": "ru"}
selected_lang = lang_map[language]

st.markdown("<br>", unsafe_allow_html=True)

if uploaded_file and st.button("▶️ התחל תמלול וסיכום", type="primary", use_container_width=True):

    with tempfile.NamedTemporaryFile(delete=False, suffix=Path(uploaded_file.name).suffix) as tmp:
        tmp.write(uploaded_file.read())
        tmp_path = tmp.name

    try:
        with st.spinner("🎧 מתמלל את הקובץ... (זה עשוי לקחת כמה דקות)"):
            import whisper
            model = whisper.load_model(model_size)
            options = {}
            if selected_lang:
                options["language"] = selected_lang
            result = model.transcribe(tmp_path, **options, verbose=False)
            transcript = result["text"].strip()
            detected_lang = result.get("language", "")
            segments = result.get("segments", [])

        st.success(f"✅ תמלול הושלם! שפה שזוהתה: **{detected_lang}**")

        timed_lines = []
        for seg in segments:
            start = int(seg["start"])
            m, s = divmod(start, 60)
            timed_lines.append(f"[{m:02d}:{s:02d}] {seg['text'].strip()}")
        timed_transcript = "\n".join(timed_lines)

        with st.expander("📝 תמלול מלא עם חותמות זמן", expanded=False):
            st.markdown(f'<div class="transcript-box">{timed_transcript}</div>', unsafe_allow_html=True)

        with st.spinner("🤖 Claude מסכם את השיחה..."):
            import anthropic
            api_key = os.environ.get("ANTHROPIC_API_KEY")
            if not api_key:
                st.error("מפתח ANTHROPIC_API_KEY לא מוגדר. הפעל מחדש את האפליקציה לאחר הגדרתו.")
                st.stop()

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
                model="claude-sonnet-4-6",
                max_tokens=2048,
                messages=[{"role": "user", "content": prompt}]
            )
            summary = message.content[0].text

        st.markdown('<div class="section-title">📊 סיכום השיחה</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="summary-box">{summary}</div>', unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M")
        output = f"# תמלול וסיכום — {uploaded_file.name}\n\n"
        output += f"**תאריך:** {datetime.now().strftime('%d/%m/%Y %H:%M')}\n\n"
        output += "---\n\n"
        output += summary
        output += "\n\n---\n\n## תמלול מלא\n\n"
        output += timed_transcript

        st.download_button(
            label="💾 הורד סיכום (Markdown)",
            data=output.encode("utf-8"),
            file_name=f"summary_{timestamp}.md",
            mime="text/markdown",
            use_container_width=True
        )

    except Exception as e:
        st.error(f"שגיאה: {e}")
    finally:
        os.unlink(tmp_path)

st.markdown('<footer>מכונת תמלול וסיכום &nbsp;|&nbsp; Whisper + Claude</footer>', unsafe_allow_html=True)
