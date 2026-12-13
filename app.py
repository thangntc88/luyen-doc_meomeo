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
from flask import Flask, jsonify, render_template_string, request, send_file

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

SPECIAL_VI_PHONETICS = {
    "i": "ai",
    "want": "goăn",
    "to": "tu",
    "go": "gâu",
    "school": "sờ cun",
    "the": "đờ",
    "a": "ây",
    "an": "ân",
    "am": "em",
    "is": "ít",
    "are": "a",
    "was": "uót",
    "were": "uơ",
    "you": "diu",
    "your": "do",
    "my": "mai",
    "we": "uy",
    "they": "đây",
    "he": "hi",
    "she": "si",
    "it": "ít",
    "do": "đu",
    "does": "đơ",
    "have": "hép",
    "has": "hét",
    "had": "hét",
    "can": "ken",
    "will": "uill",
    "would": "uút",
    "could": "cút",
    "should": "sút",
    "love": "lớp",
    "like": "lai",
    "home": "hôm",
    "book": "búc",
    "read": "rít",
    "write": "rai",
    "speak": "spíc",
    "listen": "lít sừn",
    "english": "ing lịt"
}

HTML_PAGE = """<!DOCTYPE html>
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
    .wrap { max-width: 1120px; margin: 0 auto; }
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
    .reader-line {
      margin: 0 0 12px 0;
    }
    .reader-line:last-child {
      margin-bottom: 0;
    }
    .reader-heading {
      font-weight: 900;
      color: #0f172a;
      font-size: calc(var(--font-size) + 3px);
      margin: 16px 0 8px 0;
      padding-bottom: 4px;
      border-bottom: 1px solid #e2e8f0;
    }
    .vocab-mark {
      font-weight: 800;
      color: #1e3a8a;
      background: #fef08a;
      padding: 1px 5px;
      border-radius: 4px;
      border-bottom: 2px solid #2563eb;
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
    .btn-vi { background: #7c3aed; color: #fff; border: none; }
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
    .grid { display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 16px; }
    @media (max-width: 820px) { .grid { grid-template-columns: 1fr; } }
    .card-header-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      margin-bottom: 10px;
      flex-wrap: wrap;
    }
    table { width: 100%; border-collapse: collapse; font-size: var(--font-size); }
    th, td { padding: 8px 10px; border-bottom: 1px solid #e2e8f0; text-align: left; }
    th { background: #f1f5f9; font-size: 14px; }
    .ipa { color: #2563eb; font-weight: 600; }
    .vi-phon { color: #0f766e; font-weight: 700; font-style: italic; }
    .vi-full-box {
      white-space: pre-wrap;
      font-size: var(--font-size);
      line-height: 1.85;
      color: #0f766e;
      background: #f0fdfa;
      border: 1px solid #99f6e4;
      border-radius: 8px;
      padding: 12px 14px;
    }
    .trans { white-space: pre-wrap; font-size: var(--font-size); line-height: 1.75; }

    /* Popup từ điển khi bôi đen */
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
      max-width: 400px;
      min-width: 250px;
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
      max-width: 215px;
    }
    #popResult { white-space: pre-wrap; line-height: 1.55; color: #f8fafc; }
  </style>
</head>
<body>
  <div class="wrap">
    <h1>Edge-TTS Reader: Luyện Đọc, Phiên Âm & Dịch</h1>

    <div class="card">
      <textarea id="inputText" placeholder="Dán toàn bộ bài đọc tiếng Anh vào đây (không giới hạn ký tự, giữ xuống dòng và nhịp ngắt khi đọc)..."></textarea>
      <div id="formattedReader" class="reader-box" title="Bôi đen từ hoặc đoạn văn để tự động xem IPA, đọc chữ Việt và nghĩa"></div>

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

        <button id="btn2" class="btn-2" onclick="runTTS()">2. Đọc cả bài (EN)</button>
        <span id="status" class="status"></span>
      </div>

      <div id="audioWrap" class="audio-wrap">
        <audio id="player" controls></audio>
        <a id="dlLink" href="#" download="edge_tts_full_article.mp3" style="font-weight:600;color:#2563eb;text-decoration:none;">Tải MP3 cả bài</a>
      </div>
    </div>

    <div id="viFullCard" class="card" style="display:none;">
      <h3 style="margin-top:0;">Cách đọc cả bài theo chữ tiếng Việt</h3>
      <div id="viFullBox" class="vi-full-box"></div>
    </div>

    <div id="outGrid" class="grid" style="display:none;">
      <div class="card">
        <h3 style="margin-top:0;">Từ mới / Từ khó & Phiên âm</h3>
        <div style="max-height:480px;overflow-y:auto;">
          <table>
            <thead>
              <tr><th>Từ</th><th>IPA</th><th>Đọc chữ Việt</th><th>Nghĩa</th><th style="text-align:center;">Loa</th></tr>
            </thead>
            <tbody id="vocabBody"></tbody>
          </table>
        </div>
      </div>
      <div class="card">
        <div class="card-header-row">
          <h3 style="margin:0;">Bản dịch tiếng Việt</h3>
          <button id="btnViTTS" class="btn-vi" onclick="runVietnameseTTS()">🔊 Đọc tiếng Việt</button>
        </div>
        <div id="transBox" class="trans"></div>
        <div id="viAudioWrap" class="audio-wrap">
          <audio id="viPlayer" controls></audio>
          <a id="viDlLink" href="#" download="edge_tts_vietnamese.mp3" style="font-weight:600;color:#7c3aed;text-decoration:none;">Tải MP3 VN</a>
        </div>
      </div>
    </div>
  </div>

  <div id="selPopup">
    <div class="pop-actions">
      <button class="pop-sp" onmousedown="event.preventDefault()" onclick="speakSelection()">🔊 Đọc</button>
      <span id="popSelLabel" class="pop-sel-label"></span>
      <button class="pop-cl" onmousedown="event.preventDefault()" onclick="hidePopup()">×</button>
    </div>
    <div id="popResult">Đang tra IPA, đọc chữ Việt & nghĩa...</div>
  </div>

  <script>
    const ta = document.getElementById("inputText");
    const reader = document.getElementById("formattedReader");
    const popup = document.getElementById("selPopup");
    const cc = document.getElementById("charCount");
    const fontRange = document.getElementById("fontRange");
    const fontVal = document.getElementById("fontVal");
    let currentSelectedText = "";
    let lastLookedUpText = "";
    let activeAudio = null;
    let currentVocabWords = [];
    let popupTimer = null;
    let lookupReqId = 0;

    function escapeHtml(str) {
      return str
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    }

    function escapeRegExp(str) {
      return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    }

    function isHeadingLine(line) {
      const t = line.trim();
      if (!t) return false;
      if (/^(part|section|unit|chapter|question|topic|follow-up|task)\b/i.test(t)) return true;
      const wordCount = t.split(/\\s+/).length;
      if (wordCount <= 12 && !/[.!?,:;]$/.test(t)) return true;
      return false;
    }

    function renderFormattedReader(rawText, vocabList = currentVocabWords) {
      const cleaned = normalizeTextKeepBreaks(rawText);
      if (!cleaned) {
        reader.innerHTML = "";
        return;
      }

      const vocabSet = new Set((vocabList || []).map(v => (v.word || "").toLowerCase()).filter(Boolean));
      const vocabPattern = vocabSet.size > 0
        ? new RegExp(`\\b(${Array.from(vocabSet).map(escapeRegExp).join("|")})[a-z]*\\b`, "gi")
        : null;

      const lines = cleaned.split("\\n");
      const htmlLines = [];

      for (const line of lines) {
        if (!line.trim()) continue;
        const heading = isHeadingLine(line);
        let safe = escapeHtml(line);

        if (heading) {
          htmlLines.push(`<div class="reader-heading">${safe}</div>`);
        } else {
          if (vocabPattern) {
            safe = safe.replace(vocabPattern, match => `<span class="vocab-mark">${match}</span>`);
          }
          htmlLines.push(`<p class="reader-line">${safe}</p>`);
        }
      }

      reader.innerHTML = htmlLines.join("");
    }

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

    function normalizeTextKeepBreaks(raw) {
      return raw
        .replace(/\\r\\n/g, "\\n")
        .replace(/\\r/g, "\\n")
        .replace(/[ \\t]+/g, " ")
        .replace(/\\n{3,}/g, "\\n\\n")
        .trim();
    }

    function getFullArticleText() {
      const fromTa = normalizeTextKeepBreaks(ta.value);
      if (fromTa) return fromTa;
      const fromReader = normalizeTextKeepBreaks(reader.innerText || "");
      return fromReader;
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
      popRes.textContent = "Đang tra IPA, đọc chữ Việt & nghĩa...";
      try {
        const r = await fetch("/lookup_selection", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text: textToLookup })
        });
        const d = await r.json();
        if (reqId !== lookupReqId) return;
        const lines = [];
        if (d.ipa) lines.push(`IPA: ${d.ipa}`);
        if (d.vi_phonetic) lines.push(`Đọc chữ Việt: ${d.vi_phonetic}`);
        lines.push(`Nghĩa: ${d.translation || "(Không có kết quả)"}`);
        popRes.textContent = lines.join("\\n");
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
          leftPos = Math.min(window.innerWidth - 415, Math.max(12, rect.left));
          topPos = Math.min(window.innerHeight - 190, Math.max(12, rect.bottom + 8));
          popup.style.left = leftPos + "px";
          popup.style.top = topPos + "px";
        }
      } else if (typeof clientX === "number" && typeof clientY === "number") {
        leftPos = Math.min(window.innerWidth - 415, Math.max(12, clientX));
        topPos = Math.min(window.innerHeight - 190, Math.max(12, clientY + 12));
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
      renderFormattedReader(text);

      const btn = document.getElementById("btn1");
      const st = document.getElementById("status");
      btn.disabled = true;
      st.textContent = "Đang dịch, phiên âm IPA & tạo chữ đọc tiếng Việt...";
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

        const viFullBox = document.getElementById("viFullBox");
        const viFullCard = document.getElementById("viFullCard");
        viFullBox.textContent = data.full_vi_phonetic || "";
        viFullCard.style.display = data.full_vi_phonetic ? "block" : "none";

        document.getElementById("transBox").textContent = data.translation || "";
        const tbody = document.getElementById("vocabBody");
        tbody.innerHTML = "";
        currentVocabWords.forEach(item => {
          const safeWord = item.word.replace(/'/g, "\\'");
          tbody.innerHTML += `
            <tr>
              <td><b>${item.word}</b></td>
              <td><span class="ipa">${item.ipa}</span></td>
              <td><span class="vi-phon">${item.vi_phonetic || "—"}</span></td>
              <td>${item.meaning}</td>
              <td style="text-align:center;">
                <button class="btn-speaker" title="Nghe phát âm ${item.word}" onclick="speakWord('${safeWord}', this)">🔊</button>
              </td>
            </tr>
          `;
        });
        document.getElementById("outGrid").style.display = "grid";
        st.textContent = `Hoàn tất (${currentVocabWords.length} từ).`;
      } catch (e) {
        st.textContent = "Lỗi: " + e.message;
      } finally {
        btn.disabled = false;
      }
    }

    async function runTTS() {
      const text = getFullArticleText();
      if (!text) return alert("Vui lòng nhập toàn bộ bài đọc tiếng Anh trước khi nghe.");
      const btn = document.getElementById("btn2");
      const st = document.getElementById("status");
      btn.disabled = true;
      st.textContent = "Đang tạo file nghe trọn cả bài...";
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
        st.textContent = "Đang phát trọn cả bài (có thanh tua & tải MP3).";
      } catch (e) {
        st.textContent = "Lỗi TTS: " + e.message;
      } finally {
        btn.disabled = false;
      }
    }

    async function runVietnameseTTS() {
      const viText = (document.getElementById("transBox").textContent || "").trim();
      if (!viText) return alert("Chưa có bản dịch tiếng Việt để đọc.");
      const btn = document.getElementById("btnViTTS");
      const st = document.getElementById("status");
      btn.disabled = true;
      st.textContent = "Đang tạo giọng đọc tiếng Việt...";
      try {
        const res = await fetch("/tts", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            text: viText,
            voice: "vi-VN-HoaiMyNeural",
            rate: document.getElementById("rateSelect").value
          })
        });
        const data = await res.json();
        if (data.error) throw new Error(data.error);
        const wrap = document.getElementById("viAudioWrap");
        const player = document.getElementById("viPlayer");
        const dl = document.getElementById("viDlLink");
        player.src = data.url;
        dl.href = data.url;
        wrap.style.display = "flex";
        player.play();
        st.textContent = "Sẵn sàng nghe & tải MP3 tiếng Việt.";
      } catch (e) {
        st.textContent = "Lỗi đọc tiếng Việt: " + e.message;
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


def ipa_to_vietnamese_phonetic(ipa_str: str, raw_word: str = "") -> str:
    lw = (raw_word or "").lower().strip()
    if lw in SPECIAL_VI_PHONETICS:
        return SPECIAL_VI_PHONETICS[lw]
    if not ipa_str or ipa_str == "/—/":
        return raw_word or "—"

    s = ipa_str.strip("/").lower()
    s = s.replace("ˈ", "").replace("ˌ", "").replace("ː", "").replace(".", " ")

    replacements = [
        ("eɪ", "ây"),
        ("aɪ", "ai"),
        ("ɔɪ", "oi"),
        ("aʊ", "ao"),
        ("oʊ", "âu"),
        ("əʊ", "âu"),
        ("ɪə", "ia"),
        ("eə", "e-a"),
        ("ʊə", "ua"),
        ("tʃ", "ch"),
        ("dʒ", "dờ"),
        ("ʃ", "sờ"),
        ("ʒ", "dờ"),
        ("θ", "thờ"),
        ("ð", "đờ"),
        ("ŋ", "ng"),
        ("æ", "e"),
        ("ɑ", "a"),
        ("ɒ", "o"),
        ("ɔ", "o"),
        ("ə", "ơ"),
        ("ɜ", "ơ"),
        ("ʌ", "ă"),
        ("ɪ", "i"),
        ("i", "i"),
        ("ʊ", "u"),
        ("u", "u"),
        ("ɛ", "e"),
        ("e", "ê"),
        ("j", "di"),
        ("w", "u"),
        ("r", "r"),
        ("l", "l"),
        ("m", "m"),
        ("n", "n"),
        ("p", "p"),
        ("b", "b"),
        ("t", "t"),
        ("d", "đ"),
        ("k", "c"),
        ("g", "g"),
        ("f", "ph"),
        ("v", "v"),
        ("s", "x"),
        ("z", "d"),
        ("h", "h"),
    ]
    for k, v in replacements:
        s = s.replace(k, v)

    s = re.sub(r"[^a-zàáạảãâấầậẩẫăắằặẳẵèéẹẻẽêếềệểễìíịỉĩòóọỏõôốồộổỗơớờợởỡùúụủũưứừựửữỳýỵỷỹđ\-\s]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s or (raw_word or "—")


def convert_full_text_to_vi_phonetic(text: str) -> str:
    def repl_word(match):
        w = match.group(0)
        ipa_val = get_fast_ipa(w.lower())
        return ipa_to_vietnamese_phonetic(ipa_val, w)

    return re.sub(r"\b[a-zA-Z]+(?:'[a-zA-Z]+)?\b", repl_word, text)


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
    return render_template_string(HTML_PAGE)


@app.route("/lookup_selection", methods=["POST"])
def lookup_selection():
    snippet = (request.json or {}).get("text", "").strip()
    if not snippet:
        return jsonify({"ipa": "", "vi_phonetic": "", "translation": ""})

    words = re.findall(r"[a-zA-Z]+(?:'[a-zA-Z]+)?", snippet)
    ipa_text = ""
    vi_phonetic = ""
    if len(words) == 1:
        ipa_text = get_fast_ipa(words[0].lower())
        vi_phonetic = ipa_to_vietnamese_phonetic(ipa_text, words[0])
    elif 1 < len(words) <= 5:
        ipa_list = [get_fast_ipa(w.lower()) for w in words]
        vi_list = [ipa_to_vietnamese_phonetic(x, w) for x, w in zip(ipa_list, words)]
        if any(x != "/—/" for x in ipa_list):
            ipa_text = " ".join(ipa_list)
        if any(y != "—" for y in vi_list):
            vi_phonetic = " · ".join(vi_list)

    return jsonify({
        "ipa": ipa_text,
        "vi_phonetic": vi_phonetic,
        "translation": translate_safe(snippet)
    })


@app.route("/analyze", methods=["POST"])
def analyze():
    text = (request.json or {}).get("text", "")
    if not text.strip():
        return jsonify({"translation": "", "full_vi_phonetic": "", "vocab": []})

    words, seen = [], set()
    for w in re.findall(r"\b[a-zA-Z]{4,}\b", text.lower()):
        if w not in COMMON_WORDS and w not in seen:
            seen.add(w)
            words.append(w)
    words = words[:50]

    with ThreadPoolExecutor(max_workers=3) as pool:
        fut_trans = pool.submit(translate_safe, text)
        fut_meanings = pool.submit(translate_safe, "\n".join(words)) if words else None
        fut_full_vi = pool.submit(convert_full_text_to_vi_phonetic, text)
        translation = fut_trans.result()
        raw_meanings = fut_meanings.result().split("\n") if fut_meanings else []
        full_vi_phonetic = fut_full_vi.result()

    vocab = []
    for idx, w in enumerate(words):
        meaning = raw_meanings[idx].strip() if idx < len(raw_meanings) and raw_meanings[idx].strip() else "—"
        ipa_val = get_fast_ipa(w)
        vocab.append({
            "word": w,
            "ipa": ipa_val,
            "vi_phonetic": ipa_to_vietnamese_phonetic(ipa_val, w),
            "meaning": meaning
        })

    return jsonify({
        "translation": translation,
        "full_vi_phonetic": full_vi_phonetic,
        "vocab": vocab
    })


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
    safe_name = os.path.basename(filename)
    return send_file(os.path.join(AUDIO_DIR, safe_name), mimetype="audio/mpeg")


if __name__ == "__main__":
    print("Dang chay tai http://127.0.0.1:5050")
    threading.Timer(1.0, lambda: webbrowser.open("http://127.0.0.1:5050")).start()
    app.run(host="127.0.0.1", port=5050, debug=False, threaded=True)
