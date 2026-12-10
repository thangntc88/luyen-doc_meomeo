import asyncio
from concurrent.futures import ThreadPoolExecutor
import os
import re
import threading
import uuid
import webbrowser
from deep_translator import GoogleTranslator
import edge_tts
import eng_to_ipa as ipa
from flask import Flask, jsonify, request, send_file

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
    "has", "had", "did", "does", "am", "very", "more", "much", "many", "such", "may",
    "which", "where", "while", "should", "before", "into", "onto", "upon", "over"
}

VI_VOWELS = {
    "iː": "i", "i": "i", "ɪ": "i",
    "e": "ê", "ɛ": "é", "eɪ": "ây", "æ": "e",
    "ɑː": "a", "ɑ": "a", "ʌ": "a", "ɒ": "o",
    "ɔː": "o", "ɔ": "o", "ɔɪ": "oi",
    "oʊ": "ô", "əʊ": "ô", "ʊ": "u", "uː": "u", "u": "u",
    "aɪ": "ai", "aʊ": "ao",
    "ə": "ơ", "ɜː": "ơ", "ər": "ơ", "ɚ": "ơ", "ɝ": "ơ",
    "ɪə": "ia",
}

VI_CONS = {
    "kw": "qu",
    "p": "p", "b": "b", "t": "t", "d": "đ", "k": "c", "g": "g", "ɡ": "g",
    "f": "ph", "v": "v", "θ": "th", "ð": "đ", "s": "x", "z": "d",
    "ʃ": "s", "ʒ": "d", "tʃ": "ch", "dʒ": "gi", "ʧ": "ch", "ʤ": "gi",
    "h": "h", "l": "l", "m": "m", "n": "n", "ŋ": "ng",
    "r": "r", "ɹ": "r", "ɾ": "r", "w": "u", "j": "i",
}

VI_TOKENS = sorted(set(VI_VOWELS) | set(VI_CONS), key=len, reverse=True)
STOPS_AFTER_S = {"t", "tʃ", "p", "k"}

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Edge-TTS Reader & Phiên Âm</title>
  <style>
    :root {
      --font-size: 17px;
    }
    body {
      font-family: "Segoe UI", Arial, sans-serif;
      background: #f8fafc;
      color: #0f172a;
      margin: 0;
      padding: 18px;
      line-height: 1.65;
    }
    .wrap { max-width: 1100px; margin: 0 auto; }
    h1 { font-size: 21px; margin: 0 0 14px; }
    .card {
      background: #fff;
      border: 1px solid #e2e8f0;
      border-radius: 12px;
      padding: 16px;
      margin-bottom: 16px;
      box-shadow: 0 1px 2px rgba(0,0,0,0.04);
    }
    textarea {
      width: 100%;
      height: 160px;
      padding: 12px;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      font-size: var(--font-size);
      line-height: 1.7;
      box-sizing: border-box;
      resize: vertical;
    }
    .reader-box {
      display: none;
      margin-top: 12px;
      padding: 16px 18px;
      background: #ffffff;
      border: 1.5px solid #94a3b8;
      border-radius: 10px;
      font-size: var(--font-size);
      line-height: 1.9;
      user-select: text;
      -webkit-user-select: text;
    }
    .reader-line { margin: 0 0 12px 0; }
    .reader-line:last-child { margin-bottom: 0; }
    .reader-heading {
      font-weight: 900;
      color: #0f172a;
      font-size: calc(var(--font-size) + 3px);
      margin: 16px 0 8px 0;
      padding-bottom: 4px;
      border-bottom: 1px solid #e2e8f0;
    }
    .vocab-mark {
      font-weight: 900;
      font-size: 1.12em;
      color: inherit;
    }
    .vi-box {
      display: none;
      margin-top: 12px;
      padding: 14px 18px;
      background: #f0fdf4;
      border: 1.5px solid #86efac;
      border-radius: 10px;
      font-size: var(--font-size);
      line-height: 1.9;
      user-select: text;
      -webkit-user-select: text;
    }
    .vi-read {
      color: #047857;
      font-weight: 700;
      font-size: 0.85em;
    }
    .kara-box {
      display: none;
      margin-top: 12px;
      padding: 16px 18px;
      background: #fffbeb;
      border: 1.5px solid #fcd34d;
      border-radius: 10px;
      font-size: var(--font-size);
      line-height: 1.9;
      user-select: text;
      -webkit-user-select: text;
    }
    .kw {
      color: #94a3b8;
      transition: color 0.15s, font-size 0.15s;
    }
    .kw.done { color: #0f172a; }
    .kw.cur {
      color: #dc2626;
      font-weight: 900;
      font-size: 1.18em;
      text-shadow: 0 0 10px rgba(220, 38, 38, 0.35);
    }
    .meta-row {
      display: flex;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 8px;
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
    button, select, input[type="range"] {
      padding: 8px 12px;
      border-radius: 8px;
      font-size: 14px;
      font-weight: 600;
      border: 1px solid #cbd5e1;
      cursor: pointer;
    }
    select { background: #fff; color: #0f172a; }
    .btn-1 { background: #2563eb; color: #fff; border: none; }
    .btn-2 { background: #059669; color: #fff; border: none; }
    .btn-sub { background: #e2e8f0; color: #0f172a; border: none; }
    .btn-speaker {
      background: #ecfdf5;
      color: #047857;
      border: 1px solid #a7f3d0;
      padding: 5px 10px;
      font-size: 15px;
      line-height: 1;
      border-radius: 7px;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
    }
    .btn-speaker:hover { background: #d1fae5; }
    button:disabled { opacity: 0.6; cursor: not-allowed; }
    .status { font-size: 13px; color: #475569; margin-left: auto; }
    .audio-wrap {
      display: none;
      align-items: center;
      gap: 12px;
      margin-top: 12px;
      padding: 10px 12px;
      background: #f1f5f9;
      border-radius: 8px;
    }
    audio { flex: 1; }
    .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
    @media (max-width: 768px) { .grid { grid-template-columns: 1fr; } }
    table { width: 100%; border-collapse: collapse; font-size: var(--font-size); }
    th, td { padding: 8px 10px; border-bottom: 1px solid #e2e8f0; text-align: left; }
    th { background: #f1f5f9; font-size: 14px; }
    .ipa { color: #2563eb; font-weight: 600; }
    .trans { white-space: pre-wrap; font-size: var(--font-size); line-height: 1.75; }

    #selPopup {
      position: fixed;
      display: none;
      z-index: 99999;
      background: #0f172a;
      color: #fff;
      padding: 10px 12px;
      border-radius: 10px;
      box-shadow: 0 8px 24px rgba(15, 23, 42, 0.35);
      border: 1px solid #334155;
      max-width: 390px;
      min-width: 245px;
      font-size: 13.5px;
    }
    #selPopup .pop-actions {
      display: flex;
      gap: 6px;
      margin-bottom: 8px;
      align-items: center;
    }
    #selPopup button {
      padding: 5px 10px;
      font-size: 12.5px;
      border-radius: 6px;
      border: none;
      cursor: pointer;
    }
    .pop-sp { background: #10b981; color: #fff; }
    .pop-cl { background: #475569; color: #fff; margin-left: auto; }
    .pop-sel-label {
      font-size: 12px;
      color: #93c5fd;
      font-weight: 600;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      max-width: 210px;
    }
    #popResult { white-space: pre-wrap; line-height: 1.55; color: #f8fafc; }
  </style>
</head>
<body>
  <div class="wrap">
    <h1>Edge-TTS Reader: Luyện Đọc, Phiên Âm & Dịch</h1>

    <div class="card">
      <textarea id="inputText" placeholder="Dán văn bản tiếng Anh vào đây (không giới hạn ký tự, giữ xuống dòng và nhịp ngắt khi đọc)..."></textarea>
      <div id="formattedReader" class="reader-box" title="Bôi đen từ hoặc câu để xem IPA, nghĩa và nghe đọc"></div>
      <div id="viReading" class="vi-box"></div>
      <div id="karaBox" class="kara-box"></div>

      <div class="meta-row">
        <span id="charCount">0 ký tự</span>
        <label style="display:flex;align-items:center;gap:6px;cursor:pointer;">
          Cỡ chữ: <strong id="fontVal">17px</strong>
          <input id="fontRange" type="range" min="14" max="28" value="17" style="padding:0;width:95px;" />
        </label>
      </div>

      <div class="controls">
        <button id="btn1" class="btn-1" onclick="runAnalyze()">1. Phiên âm từ khó & Dịch</button>
        <button class="btn-sub" onclick="toggleReaderView()">Xem / Ẩn vùng bôi đen</button>
        <button class="btn-sub" onclick="toggleViReading()">3. Cách đọc tiếng Việt</button>

        <select id="voiceSelect">
          <option value="en-US-AriaNeural">US - Nữ (AriaNeural)</option>
          <option value="en-GB-SoniaNeural">UK - Nữ (SoniaNeural)</option>
        </select>

        <select id="rateSelect">
          <option value="+0%">Tốc độ: 1.0x (Chuẩn)</option>
          <option value="-10%" selected>Tốc độ: 0.9x</option>
          <option value="-20%">Tốc độ: 0.8x</option>
          <option value="-30%">Tốc độ: 0.7x</option>
          <option value="-40%">Tốc độ: 0.6x</option>
          <option value="-50%">Tốc độ: 0.5x</option>
        </select>

        <button id="btn2" class="btn-2" onclick="runTTS()">2. Đọc đoạn văn</button>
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
        <div style="max-height:460px;overflow-y:auto;">
          <table>
            <thead>
              <tr><th>Từ</th><th>IPA</th><th>Nghĩa</th><th style="text-align:center;">Loa</th></tr>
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

  <div id="selPopup">
    <div class="pop-actions">
      <button class="pop-sp" onmousedown="event.preventDefault()" onclick="speakSelection()">🔊 Đọc</button>
      <span id="popSelLabel" class="pop-sel-label"></span>
      <button class="pop-cl" onmousedown="event.preventDefault()" onclick="hidePopup()">×</button>
    </div>
    <div id="popResult">Đang tra IPA & nghĩa...</div>
  </div>

  <script>
    const ta = document.getElementById("inputText");
    const reader = document.getElementById("formattedReader");
    const popup = document.getElementById("selPopup");
    const cc = document.getElementById("charCount");
    const fontRange = document.getElementById("fontRange");
    const fontVal = document.getElementById("fontVal");
    const player = document.getElementById("player");
    let currentSelectedText = "";
    let lastLookedUpText = "";
    let activeAudio = null;
    let currentVocabWords = [];
    let popupTimer = null;
    let lookupReqId = 0;
    let karaTimings = [];
    let karaEls = [];

    const WORD_SPLIT = /([A-Za-z]+(?:'[A-Za-z]+)?)/;

    function escapeHtml(str) {
      return str
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    }

    function isHeadingLine(line) {
      const t = line.trim();
      if (!t) return false;
      if (/^(part|section|unit|chapter|question|topic|follow-up|task)\b/i.test(t)) return true;
      const wordCount = t.split(/\s+/).length;
      if (wordCount <= 12 && !/[.!?,:;]$/.test(t)) return true;
      return false;
    }

    function normalizeTextKeepBreaks(raw) {
      return raw
        .replace(/\r\n/g, "\n")
        .replace(/\r/g, "\n")
        .replace(/[ \t]+/g, " ")
        .replace(/\n{3,}/g, "\n\n")
        .trim();
    }

    function renderFormattedReader(rawText, vocabList = currentVocabWords) {
      const cleaned = normalizeTextKeepBreaks(rawText);
      if (!cleaned) {
        reader.innerHTML = "";
        return;
      }

      const vocabSet = new Set((vocabList || []).map(v => (v.word || "").toLowerCase()).filter(Boolean));
      const htmlLines = [];

      for (const line of cleaned.split("\n")) {
        if (!line.trim()) continue;

        if (isHeadingLine(line)) {
          htmlLines.push(`<div class="reader-heading">${escapeHtml(line)}</div>`);
        } else {
          const html = line.split(WORD_SPLIT).map((tok, i) => {
            const safe = escapeHtml(tok);
            if (i % 2 === 1 && tok.length >= 4 && vocabSet.has(tok.toLowerCase())) {
              return `<span class="vocab-mark">${safe}</span>`;
            }
            return safe;
          }).join("");
          htmlLines.push(`<p class="reader-line">${html}</p>`);
        }
      }

      reader.innerHTML = htmlLines.join("");
    }

    function renderViReading() {
      const box = document.getElementById("viReading");
      const cleaned = normalizeTextKeepBreaks(ta.value);
      if (!cleaned) {
        box.innerHTML = "Chưa có văn bản.";
        return;
      }
      if (!currentVocabWords.length) {
        box.innerHTML = "Hãy bấm nút 1 trước để tạo danh sách từ khó.";
        return;
      }
      const viMap = new Map(currentVocabWords.map(v => [v.word.toLowerCase(), v.vi]));
      const htmlLines = [];
      for (const line of cleaned.split("\n")) {
        if (!line.trim()) continue;
        const html = line.split(WORD_SPLIT).map((tok, i) => {
          const safe = escapeHtml(tok);
          if (i % 2 === 0) return safe;
          const vi = viMap.get(tok.toLowerCase());
          if (tok.length >= 4 && vi && vi !== "—") {
            return `${safe} <span class="vi-read">(${escapeHtml(vi)})</span>`;
          }
          return safe;
        }).join("");
        htmlLines.push(`<p class="reader-line">${html}</p>`);
      }
      box.innerHTML = htmlLines.join("");
    }

    function toggleViReading() {
      const box = document.getElementById("viReading");
      if (box.style.display === "block") {
        box.style.display = "none";
        return;
      }
      renderViReading();
      box.style.display = "block";
    }

    function renderKaraoke(rawText) {
      const box = document.getElementById("karaBox");
      const cleaned = normalizeTextKeepBreaks(rawText);
      let idx = 0;
      const htmlLines = [];
      for (const line of cleaned.split("\n")) {
        if (!line.trim()) continue;
        const parts = line.split(WORD_SPLIT).map((tok, i) => {
          if (i % 2 === 0) return escapeHtml(tok);
          const el = `<span class="kw" data-i="${idx}">${escapeHtml(tok)}</span>`;
          idx++;
          return el;
        }).join("");
        const cls = isHeadingLine(line) ? "reader-heading" : "reader-line";
        htmlLines.push(`<div class="${cls}">${parts}</div>`);
      }
      box.innerHTML = htmlLines.join("");
      box.style.display = "block";
      karaEls = Array.from(box.querySelectorAll(".kw"));
    }

    function updateKaraoke() {
      if (!karaEls.length) return;
      const t = player.currentTime * 1000;
      let cur = -1;
      while (cur + 1 < karaTimings.length && karaTimings[cur + 1][0] <= t) cur++;
      for (let j = 0; j < karaEls.length; j++) {
        karaEls[j].classList.toggle("done", j < cur);
        karaEls[j].classList.toggle("cur", j === cur);
      }
    }

    player.addEventListener("timeupdate", updateKaraoke);
    player.addEventListener("seeked", updateKaraoke);
    player.addEventListener("ended", () => {
      karaEls.forEach(el => {
        el.classList.add("done");
        el.classList.remove("cur");
      });
    });

    function playAudioUrl(url) {
      if (activeAudio) {
        try {
          activeAudio.pause();
          activeAudio.currentTime = 0;
        } catch (e) {}
      }
      activeAudio = new Audio(url);
      activeAudio.play();
    }

    ta.addEventListener("input", () => {
      cc.textContent = ta.value.length.toLocaleString() + " ký tự";
      if (reader.style.display === "block") {
        renderFormattedReader(ta.value);
      }
    });

    ta.addEventListener("paste", () => {
      setTimeout(() => {
        const cleaned = normalizeTextKeepBreaks(ta.value);
        ta.value = cleaned;
        renderFormattedReader(cleaned);
        reader.style.display = "block";
        cc.textContent = ta.value.length.toLocaleString() + " ký tự";
      }, 15);
    });

    fontRange.addEventListener("input", () => {
      const sz = fontRange.value + "px";
      document.documentElement.style.setProperty("--font-size", sz);
      fontVal.textContent = sz;
    });

    function toggleReaderView() {
      const cleaned = normalizeTextKeepBreaks(ta.value);
      if (reader.style.display === "block") {
        reader.style.display = "none";
      } else {
        renderFormattedReader(cleaned);
        reader.style.display = "block";
      }
    }

    async function autoLookupSelection(textToLookup) {
      const reqId = ++lookupReqId;
      const popRes = document.getElementById("popResult");
      popRes.textContent = "Đang tra IPA & nghĩa...";
      try {
        const r = await fetch("/lookup_selection", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text: textToLookup })
        });
        const d = await r.json();
        if (reqId !== lookupReqId) return;
        const ipaLine = d.ipa ? `IPA: ${d.ipa}\n` : "";
        popRes.textContent = `${ipaLine}Nghĩa: ${d.translation || "(Không có kết quả)"}`;
      } catch (e) {
        if (reqId !== lookupReqId) return;
        popRes.textContent = "Lỗi: " + e;
      }
    }

    function handleSelectionEnd(clientX, clientY) {
      const selObj = window.getSelection();
      const sel = selObj ? selObj.toString().trim() : "";
      if (!sel || sel.length === 0 || sel.length > 800) return;

      const isNewText = sel !== currentSelectedText || popup.style.display !== "block";
      currentSelectedText = sel;
      document.getElementById("popSelLabel").textContent = sel.length > 35 ? sel.slice(0, 35) + "..." : sel;
      popup.style.display = "block";

      let leftPos = 24;
      let topPos = 80;
      if (selObj && selObj.rangeCount > 0) {
        const rect = selObj.getRangeAt(0).getBoundingClientRect();
        if (rect && (rect.width > 0 || rect.height > 0)) {
          leftPos = Math.min(window.innerWidth - 405, Math.max(12, rect.left));
          topPos = Math.min(window.innerHeight - 170, Math.max(12, rect.bottom + 8));
          popup.style.left = leftPos + "px";
          popup.style.top = topPos + "px";
        }
      } else if (typeof clientX === "number" && typeof clientY === "number") {
        leftPos = Math.min(window.innerWidth - 405, Math.max(12, clientX));
        topPos = Math.min(window.innerHeight - 170, Math.max(12, clientY + 12));
        popup.style.left = leftPos + "px";
        popup.style.top = topPos + "px";
      }

      if (isNewText && sel !== lastLookedUpText) {
        lastLookedUpText = sel;
        autoLookupSelection(sel);
      }
    }

    document.addEventListener("mouseup", (e) => {
      if (popup.contains(e.target)) return;
      clearTimeout(popupTimer);
      popupTimer = setTimeout(() => handleSelectionEnd(e.clientX, e.clientY), 120);
    });

    document.addEventListener("touchend", (e) => {
      if (popup.contains(e.target)) return;
      const touch = e.changedTouches && e.changedTouches[0];
      clearTimeout(popupTimer);
      popupTimer = setTimeout(() => {
        handleSelectionEnd(touch ? touch.clientX : null, touch ? touch.clientY : null);
      }, 150);
    });

    function hidePopup() {
      popup.style.display = "none";
      lastLookedUpText = "";
    }

    async function speakSelection() {
      if (!currentSelectedText) return;
      const popRes = document.getElementById("popResult");
      const prevText = popRes.textContent;
      popRes.textContent = "Đang tạo giọng đọc...";
      try {
        const r = await fetch("/tts", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            text: currentSelectedText,
            voice: document.getElementById("voiceSelect").value,
            rate: document.getElementById("rateSelect").value
          })
        });
        const d = await r.json();
        if (d.error) throw new Error(d.error);
        playAudioUrl(d.url);
        popRes.textContent = prevText && !prevText.startsWith("Đang tạo") ? prevText : "Đang đọc phần bôi đen...";
      } catch (e) {
        popRes.textContent = "Lỗi đọc: " + e.message;
      }
    }

    async function speakWord(word, btn) {
      if (!word) return;
      const oldIcon = btn ? btn.innerHTML : "🔊";
      if (btn) {
        btn.disabled = true;
        btn.innerHTML = "⏳";
      }
      try {
        const r = await fetch("/tts", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            text: word,
            voice: document.getElementById("voiceSelect").value,
            rate: document.getElementById("rateSelect").value
          })
        });
        const d = await r.json();
        if (d.error) throw new Error(d.error);
        playAudioUrl(d.url);
      } catch (e) {
        alert("Lỗi đọc từ: " + e.message);
      } finally {
        if (btn) {
          btn.disabled = false;
          btn.innerHTML = oldIcon;
        }
      }
    }

    async function runAnalyze() {
      const text = normalizeTextKeepBreaks(ta.value);
      if (!text) return alert("Vui lòng nhập đoạn văn tiếng Anh.");
      ta.value = text;
      reader.style.display = "block";
      renderFormattedReader(text, []);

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
        if (data.error) throw new Error(data.error);

        currentVocabWords = data.vocab || [];
        renderFormattedReader(text, currentVocabWords);

        document.getElementById("transBox").textContent = data.translation || "";
        const tbody = document.getElementById("vocabBody");
        tbody.innerHTML = "";
        currentVocabWords.forEach(item => {
          const safeWord = item.word.replace(/'/g, "\\'");
          tbody.innerHTML += `
            <tr>
              <td><b>${item.word}</b></td>
              <td><span class="ipa">${item.ipa}</span></td>
              <td>${item.meaning}</td>
              <td style="text-align:center;">
                <button class="btn-speaker" title="Nghe phát âm ${item.word}" onclick="speakWord('${safeWord}', this)">🔊</button>
              </td>
            </tr>
          `;
        });
        document.getElementById("outGrid").style.display = "grid";
        if (document.getElementById("viReading").style.display === "block") {
          renderViReading();
        }
        st.textContent = `Hoàn tất (${currentVocabWords.length} từ).`;
      } catch (e) {
        st.textContent = "Lỗi: " + e.message;
      } finally {
        btn.disabled = false;
      }
    }

    async function runTTS() {
      const text = normalizeTextKeepBreaks(ta.value);
      if (!text) return alert("Vui lòng nhập đoạn văn tiếng Anh.");
      const btn = document.getElementById("btn2");
      const st = document.getElementById("status");
      btn.disabled = true;
      st.textContent = "Đang tạo giọng đọc (giữ nhịp ngắt nghỉ)...";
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

        karaTimings = data.timings || [];
        renderKaraoke(text);

        const wrap = document.getElementById("audioWrap");
        const dl = document.getElementById("dlLink");
        player.src = data.url;
        dl.href = data.url;
        wrap.style.display = "flex";
        player.play();
        st.textContent = karaTimings.length
          ? "Sẵn sàng nghe & tải MP3."
          : "Sẵn sàng nghe (không có dữ liệu thời gian từng từ nên không tô sáng).";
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


def add_pauses_for_tts(text: str) -> str:
    text = re.sub(r"\n+", "\n\n", text.strip())
    text = re.sub(r"([.!?])\s+", r"\1  ", text)
    text = re.sub(r"([,;:])\s+", r"\1 ", text)
    return text


def split_chunks(text: str, max_len: int = 2400):
    if len(text) <= max_len:
        return [text]
    chunks, cur = [], ""
    for line in text.splitlines(keepends=True):
        if len(cur) + len(line) > max_len and cur:
            chunks.append(cur)
            cur = line
        else:
            cur += line
    if cur:
        chunks.append(cur)
    out = []
    for c in chunks:
        while len(c) > max_len:
            cut = c.rfind(" ", 0, max_len)
            if cut == -1:
                cut = max_len
            out.append(c[:cut])
            c = c[cut:].lstrip()
        if c:
            out.append(c)
    return out


def get_fast_ipa(word: str) -> str:
    try:
        conv = ipa.convert(word)
        if conv and "*" not in conv:
            return f"/{conv}/"
    except Exception:
        pass
    return "/—/"


def tokenize_ipa(s: str):
    s = re.sub(r"[ˈˌ/.\s]", "", s)
    tokens, i = [], 0
    while i < len(s):
        for L in (3, 2, 1):
            piece = s[i:i + L]
            if piece in VI_TOKENS:
                tokens.append(piece)
                i += L
                break
        else:
            i += 1
    return tokens


def ipa_to_vi(ipa_str: str) -> str:
    tokens = tokenize_ipa(ipa_str)
    if not any(t in VI_VOWELS for t in tokens):
        return "—"

    groups, pending = [], []
    for t in tokens:
        if t in VI_VOWELS:
            groups.append((pending, t))
            pending = []
        else:
            pending.append(t)
    trailing = pending

    out = []
    for idx, (onset, v) in enumerate(groups):
        # s + stop (st, sp, sk, stʃ): bỏ âm bật sau s, giữ s (question -> quét-sừn)
        if len(onset) >= 2 and onset[0] == "s" and onset[1] in STOPS_AFTER_S:
            onset = ["s"] + onset[2:]
        coda = trailing if idx == len(groups) - 1 else []
        vi_v = VI_VOWELS[v]
        if v == "ə" and coda and coda[-1] == "n":
            vi_v = "ừ"
        syl = "".join(VI_CONS.get(c, "") for c in onset) + vi_v
        syl += "".join(VI_CONS.get(c, "") for c in coda)
        out.append(syl)
    return "-".join(out)


def get_vi_reading(word: str) -> str:
    try:
        conv = ipa.convert(word)
        if not conv or "*" in conv:
            return "—"
        return ipa_to_vi(conv)
    except Exception:
        return "—"


def translate_safe(text: str) -> str:
    translator = GoogleTranslator(source="en", target="vi")
    parts = []
    for chunk in split_chunks(text, 2000):
        try:
            parts.append(translator.translate(chunk) or "")
        except Exception:
            parts.append(chunk)
    return "\n".join(parts)


@app.route("/")
def index():
    return HTML_PAGE


@app.route("/lookup_selection", methods=["POST"])
def lookup_selection():
    snippet = (request.json or {}).get("text", "").strip()
    if not snippet:
        return jsonify({"ipa": "", "translation": ""})

    words = re.findall(r"[a-zA-Z]+(?:'[a-zA-Z]+)?", snippet)
    ipa_text = ""
    if len(words) == 1:
        ipa_text = get_fast_ipa(words[0].lower())
    elif 1 < len(words) <= 4:
        ipa_list = [get_fast_ipa(w.lower()) for w in words]
        if any(x != "/—/" for x in ipa_list):
            ipa_text = " ".join(ipa_list)

    return jsonify({
        "ipa": ipa_text,
        "translation": translate_safe(snippet)
    })


@app.route("/analyze", methods=["POST"])
def analyze():
    text = (request.json or {}).get("text", "")
    if not text.strip():
        return jsonify({"translation": "", "vocab": []})

    words, seen = [], set()
    for w in re.findall(r"\b[a-zA-Z]{4,}\b", text.lower()):
        if w not in COMMON_WORDS and w not in seen:
            seen.add(w)
            words.append(w)
    words = words[:50]

    with ThreadPoolExecutor(max_workers=2) as pool:
        fut_trans = pool.submit(translate_safe, text)
        fut_meanings = pool.submit(translate_safe, "\n".join(words)) if words else None
        translation = fut_trans.result()
        raw_meanings = fut_meanings.result().split("\n") if fut_meanings else []

    vocab = []
    for idx, w in enumerate(words):
        meaning = raw_meanings[idx].strip() if idx < len(raw_meanings) and raw_meanings[idx].strip() else "—"
        vocab.append({
            "word": w,
            "ipa": get_fast_ipa(w),
            "meaning": meaning,
            "vi": get_vi_reading(w)
        })

    return jsonify({"translation": translation, "vocab": vocab})


@app.route("/tts", methods=["POST"])
def tts():
    data = request.json or {}
    text = (data.get("text") or "").strip()
    voice = data.get("voice", "en-US-AriaNeural")
    rate = data.get("rate", "-10%")

    if not text:
        return jsonify({"error": "Nội dung trống"}), 400

    for f in os.listdir(AUDIO_DIR):
        try:
            os.remove(os.path.join(AUDIO_DIR, f))
        except Exception:
            pass

    filename = f"{uuid.uuid4().hex}.mp3"
    filepath = os.path.join(AUDIO_DIR, filename)
    paced_text = add_pauses_for_tts(text)
    chunks = split_chunks(paced_text, 2400)

    async def gen_all():
        timings = []
        base_ms = 0.0
        with open(filepath, "wb") as out_f:
            for c in chunks:
                comm = edge_tts.Communicate(c, voice, rate=rate, boundary="WordBoundary")
                chunk_end_ms = 0.0
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        out_f.write(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        word_text = chunk.get("text", "")
                        if not re.match(r"[A-Za-z]", word_text):
                            continue
                        start = base_ms + chunk["offset"] / 10000
                        end = start + chunk["duration"] / 10000
                        timings.append([start, end])
                        chunk_end_ms = max(chunk_end_ms, chunk["offset"] / 10000 + chunk["duration"] / 10000)
                base_ms += chunk_end_ms + 250
        return timings

    try:
        timings = asyncio.run(gen_all())
        return jsonify({"url": f"/audio/{filename}", "timings": timings})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/audio/<filename>")
def audio(filename):
    safe_name = os.path.basename(filename)
    return send_file(os.path.join(AUDIO_DIR, safe_name), mimetype="audio/mpeg")


if __name__ == "__main__":
    print("Dang chay tai http://127.0.0.1:5050")
    threading.Timer(1.0, lambda: webbrowser.open("http://127.0.0.1:5050")).start()
    app.run(host="127.0.0.1", port=5050, debug=False, threaded=True)
