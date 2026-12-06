import asyncio
import os
import re
import threading
import uuid
import webbrowser
from deep_translator import GoogleTranslator
import edge_tts
import eng_to_ipa as ipa
from flask import Flask, jsonify, render_template_string, request, send_file
import requests

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
AUDIO_DIR = os.path.join(BASE_DIR, "audio_cache")
os.makedirs(AUDIO_DIR, exist_ok=True)

COMMON_WORDS = {
    "the", "be", "to", "of", "and", "a", "in", "that", "have", "i", "it", "for",
    "not", "on", "with", "he", "as", "you", "do", "at", "this", "but", "his",
    "by", "from", "they", "we", "say", "her", "she", "or", "an", "will", "my",
    "one", "all", "would", "there", "their", "what", "so", "up", "out", "if",
    "about", "who", "get", "which", "go", "me", "when", "make", "can", "like",
    "time", "no", "just", "him", "know", "take", "people", "into", "year", "your",
    "good", "some", "could", "them", "see", "other", "than", "then", "now", "look",
    "only", "come", "its", "over", "think", "also", "back", "after", "use", "two",
    "how", "our", "work", "first", "well", "way", "even", "new", "want", "because",
    "any", "these", "give", "day", "most", "us", "is", "are", "was", "were", "been",
    "has", "had", "did", "does", "am", "very", "more", "much", "many", "such", "may"
}

HTML_PAGE = """<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Edge-TTS Reader & Phiên Âm</title>
  <style>
    body {
      font-family: "Segoe UI", Arial, sans-serif;
      background: #f8fafc;
      color: #0f172a;
      margin: 0;
      padding: 20px;
      line-height: 1.6;
    }
    .wrap { max-width: 1020px; margin: 0 auto; }
    h1 { font-size: 22px; margin: 0 0 14px; }
    .card {
      background: #fff;
      border: 1px solid #e2e8f0;
      border-radius: 12px;
      padding: 18px;
      margin-bottom: 18px;
      box-shadow: 0 1px 3px rgba(0,0,0,0.05);
    }
    textarea {
      width: 100%;
      height: 220px;
      padding: 12px;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      font-size: 15px;
      box-sizing: border-box;
      resize: vertical;
    }
    .meta-row {
      display: flex;
      justify-content: space-between;
      font-size: 13px;
      color: #64748b;
      margin-top: 6px;
    }
    .controls {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin-top: 12px;
      align-items: center;
    }
    button, select {
      padding: 9px 14px;
      border-radius: 8px;
      font-size: 14px;
      font-weight: 600;
      border: 1px solid #cbd5e1;
      cursor: pointer;
    }
    select { background: #fff; color: #0f172a; }
    .btn-1 { background: #2563eb; color: #fff; border: none; }
    .btn-2 { background: #059669; color: #fff; border: none; }
    button:disabled { opacity: 0.6; cursor: not-allowed; }
    .status { font-size: 13px; color: #475569; margin-left: auto; }
    .audio-wrap {
      display: none;
      align-items: center;
      gap: 12px;
      margin-top: 14px;
      padding: 12px;
      background: #f1f5f9;
      border-radius: 8px;
    }
    audio { flex: 1; }
    .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }
    @media (max-width: 768px) { .grid { grid-template-columns: 1fr; } }
    table { width: 100%; border-collapse: collapse; }
    th, td { padding: 8px 10px; border-bottom: 1px solid #e2e8f0; text-align: left; font-size: 14px; }
    th { background: #f1f5f9; }
    .ipa { color: #2563eb; font-weight: 600; }
    .trans { white-space: pre-line; font-size: 15px; }
  </style>
</head>
<body>
  <div class="wrap">
    <h1>Edge-TTS Reader: Đọc Giọng Nữ US/UK, Phiên Âm & Dịch</h1>

    <div class="card">
      <textarea id="inputText" placeholder="Nhập hoặc dán đoạn văn tiếng Anh không giới hạn độ dài..."></textarea>
      <div class="meta-row">
        <span>Không giới hạn ký tự (tự chia đoạn khi dịch/đọc dài)</span>
        <span id="charCount">0 ký tự</span>
      </div>

      <div class="controls">
        <button id="btn1" class="btn-1" onclick="runAnalyze()">1. Phiên âm từ khó & Dịch</button>

        <select id="voiceSelect">
          <option value="en-US-AriaNeural">US - Nữ (AriaNeural)</option>
          <option value="en-GB-SoniaNeural">UK - Nữ (SoniaNeural)</option>
        </select>

        <select id="rateSelect">
          <option value="-25%">Tốc độ: 0.75x</option>
          <option value="-10%" selected>Tốc độ: 0.9x (-10%)</option>
          <option value="+0%">Tốc độ: 1.0x (Chuẩn)</option>
          <option value="+15%">Tốc độ: 1.15x</option>
        </select>

        <button id="btn2" class="btn-2" onclick="runTTS()">2. Đọc đoạn văn (Edge-TTS)</button>
        <span id="status" class="status"></span>
      </div>

      <div id="audioWrap" class="audio-wrap">
        <audio id="player" controls></audio>
        <a id="dlLink" href="#" download="edge_tts_audio.mp3" style="font-weight:600;color:#2563eb;text-decoration:none;">Tải MP3</a>
      </div>
    </div>

    <div id="outGrid" class="grid" style="display:none;">
      <div class="card">
        <h3 style="margin-top:0;">Từ mới / Từ khó & Phiên âm</h3>
        <div style="max-height:440px;overflow-y:auto;">
          <table>
            <thead>
              <tr><th>Từ</th><th>IPA</th><th>Nghĩa</th></tr>
            </thead>
            <tbody id="vocabBody"></tbody>
          </table>
        </div>
      </div>
      <div class="card">
        <h3 style="margin-top:0;">Bản dịch tiếng Việt</h3>
        <div id="transBox" class="trans"></div>
      </div>
    </div>
  </div>

  <script>
    const ta = document.getElementById("inputText");
    const cc = document.getElementById("charCount");
    ta.addEventListener("input", () => {
      cc.textContent = ta.value.length.toLocaleString() + " ký tự";
    });

    async function runAnalyze() {
      const text = ta.value.trim();
      if (!text) return alert("Vui lòng nhập đoạn văn tiếng Anh.");
      const btn = document.getElementById("btn1");
      const st = document.getElementById("status");
      btn.disabled = true;
      st.textContent = "Đang dịch & tra phiên âm...";
      try {
        const res = await fetch("/analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text })
        });
        const data = await res.json();
        document.getElementById("transBox").textContent = data.translation;
        const tbody = document.getElementById("vocabBody");
        tbody.innerHTML = "";
        data.vocab.forEach(item => {
          tbody.innerHTML += `<tr><td><b>${item.word}</b></td><td><span class="ipa">${item.ipa}</span></td><td>${item.meaning}</td></tr>`;
        });
        document.getElementById("outGrid").style.display = "grid";
        st.textContent = `Hoàn tất (${data.vocab.length} từ).`;
      } catch (e) {
        st.textContent = "Lỗi: " + e;
      } finally {
        btn.disabled = false;
      }
    }

    async function runTTS() {
      const text = ta.value.trim();
      if (!text) return alert("Vui lòng nhập đoạn văn tiếng Anh.");
      const btn = document.getElementById("btn2");
      const st = document.getElementById("status");
      btn.disabled = true;
      st.textContent = "Đang tạo file MP3 bằng Edge-TTS...";
      try {
        const res = await fetch("/tts", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            text,
            voice: document.getElementById("voiceSelect").value,
            rate: document.getElementById("rateSelect").value
          })
        });
        const data = await res.json();
        if (data.error) throw new Error(data.error);
        const wrap = document.getElementById("audioWrap");
        const player = document.getElementById("player");
        const dl = document.getElementById("dlLink");
        player.src = data.url;
        dl.href = data.url;
        wrap.style.display = "flex";
        player.play();
        st.textContent = "Sẵn sàng nghe & tải MP3.";
      } catch (e) {
        st.textContent = "Lỗi TTS: " + e.message;
      } finally {
        btn.disabled = false;
      }
    }
  </script>
</body>
</html>
"""


def split_chunks(text, max_len=2500):
    if len(text) <= max_len:
        return [text]
    chunks = []
    cur = ""
    for line in text.splitlines(keepends=True):
        if len(cur) + len(line) > max_len and cur:
            chunks.append(cur)
            cur = line
        else:
            cur += line
    if cur:
        chunks.append(cur)
    final_chunks = []
    for c in chunks:
        while len(c) > max_len:
            cut = c.rfind(" ", 0, max_len)
            if cut == -1:
                cut = max_len
            final_chunks.append(c[:cut])
            c = c[cut:].lstrip()
        if c:
            final_chunks.append(c)
    return final_chunks


def get_word_ipa(word):
    try:
        r = requests.get(f"https://api.dictionaryapi.dev/api/v2/entries/en/{word}", timeout=2)
        if r.status_code == 200:
            for p in r.json()[0].get("phonetics", []):
                if p.get("text"):
                    return p["text"]
    except Exception:
        pass
    c = ipa.convert(word)
    return f"/{c}/" if c and "*" not in c else "/—/"


@app.route("/")
def index():
    return render_template_string(HTML_PAGE)


@app.route("/analyze", methods=["POST"])
def analyze():
    text = (request.json or {}).get("text", "")
    gt = GoogleTranslator(source="en", target="vi")
    try:
        parts = [gt.translate(c) for c in split_chunks(text, 2200)]
        translation = "\n".join(parts)
    except Exception as e:
        translation = f"Lỗi dịch: {e}"

    words = []
    seen = set()
    for w in re.findall(r"\b[a-zA-Z]{5,}\b", text.lower()):
        if w not in COMMON_WORDS and w not in seen:
            seen.add(w)
            words.append(w)

    vocab = []
    if words:
        try:
            meanings = []
            for i in range(0, len(words), 40):
                batch = words[i:i+40]
                t_block = gt.translate("\n".join(batch))
                meanings.extend(t_block.split("\n"))
        except Exception:
            meanings = ["—"] * len(words)

        for idx, w in enumerate(words):
            m = meanings[idx].strip() if idx < len(meanings) else "—"
            vocab.append({"word": w, "ipa": get_word_ipa(w), "meaning": m})

    return jsonify({"translation": translation, "vocab": vocab})


@app.route("/tts", methods=["POST"])
def tts():
    data = request.json or {}
    text = data.get("text", "")
    voice = data.get("voice", "en-US-AriaNeural")
    rate = data.get("rate", "-10%")

    for f in os.listdir(AUDIO_DIR):
        try:
            os.remove(os.path.join(AUDIO_DIR, f))
        except Exception:
            pass

    filename = f"{uuid.uuid4().hex}.mp3"
    filepath = os.path.join(AUDIO_DIR, filename)
    chunks = split_chunks(text, 2500)

    async def gen_all():
        with open(filepath, "wb") as out_f:
            for c in chunks:
                comm = edge_tts.Communicate(c, voice, rate=rate)
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        out_f.write(chunk["data"])

    try:
        asyncio.run(gen_all())
        return jsonify({"url": f"/audio/{filename}"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/audio/<filename>")
def audio(filename):
    return send_file(os.path.join(AUDIO_DIR, filename), mimetype="audio/mpeg")


if __name__ == "__main__":
    print("Dang chay Edge-TTS App tai http://127.0.0.1:5050")
    threading.Timer(1.2, lambda: webbrowser.open("http://127.0.0.1:5050")).start()
    app.run(host="0.0.0.0", port=5050, debug=False)
