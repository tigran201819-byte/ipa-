const KEY_PROJS = 'ipa_projs_v6';
const KEY_DRAFT = 'ipa_draft_v6';
const KEY_THEME = 'ipa_theme_v6';

let savedProjects = JSON.parse(localStorage.getItem(KEY_PROJS) || '[]');
let currentProject = null;
let lineErrors = {};
let cloudAutoEnabled = false;
let cloudConnected = false;
let collapsedFolders = {};
let renameTarget = null;

let historyMap = {};
let historyTimer = null;
let searchMatches = [];
let currentMatchIdx = -1;
let lastSmartEnter = 0;

const QUICK_KEYS = [
  { label: 'Tab', val: '    ' },
  { label: ':', val: ':' },
  { label: '(', val: '(' },
  { label: ')', val: ')' },
  { label: '{', val: '{' },
  { label: '}', val: '}' },
  { label: '[', val: '[' },
  { label: ']', val: ']' },
  { label: '<', val: '<' },
  { label: '>', val: '>' },
  { label: '"', val: '"' },
  { label: "'", val: "'" },
  { label: '=', val: '=' },
  { label: '/', val: '/' },
  { label: ';', val: ';' },
  { label: '_', val: '_' },
  { label: '-', val: '-' },
  { label: '#', val: '#' },
  { label: '$', val: '$' }
];

function hasNative() {
  return !!(window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.nativeBuilder);
}

function sendNative(obj) {
  if (hasNative()) window.webkit.messageHandlers.nativeBuilder.postMessage(obj);
}

function decodeB64Json(b64) {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return JSON.parse(new TextDecoder('utf-8').decode(bytes));
}

const TURNIKI_HTML = `<!DOCTYPE html>
<html lang="ru"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no">
<style>*{user-select:none}body{margin:0;background:#000;overflow:hidden;color:#fff;font-family:-apple-system,sans-serif}canvas{display:block;width:100vw;height:100vh}#hud{position:fixed;top:16px;left:16px;right:16px;display:flex;justify-content:space-between;font-weight:700}.pill{background:rgba(28,28,30,0.85);border:1px solid rgba(255,255,255,0.16);padding:8px 14px;border-radius:999px}</style></head>
<body><div id="hud"><div class="pill">Турники: <span id="sc">0</span></div><div class="pill">Рекорд: <span id="bs">0</span></div></div><canvas id="c"></canvas>
<script>
const c=document.getElementById('c'),ctx=c.getContext('2d');let W,H;function rs(){W=c.width=innerWidth;H=c.height=innerHeight}addEventListener('resize',rs);rs();
let sc=0,bs=+localStorage.getItem('t_bs')||0;document.getElementById('bs').innerText=bs;
let bars=[],cam=0,R=76,G=0.42,p={x:120,y:200,vx:0,vy:0,b:null,a:0,av:0.065};
function addB(x){bars.push({x,y:H*0.25+Math.random()*H*0.3,ok:false})}
function init(){sc=0;document.getElementById('sc').innerText=0;bars=[];for(let i=0;i<8;i++)addB(130+i*190);p.b=bars[0];p.a=-0.8;p.av=0.068;p.vx=p.vy=cam=0}
function jump(){if(p.b){let s=p.av*R*1.38;p.vx=Math.cos(p.a)*s+2.2;p.vy=-Math.abs(Math.sin(p.a)*s)-6.8;p.b=null;if(window.iOS)window.iOS.vibrate()}}
addEventListener('touchstart',e=>{e.preventDefault();jump()},{passive:false});addEventListener('mousedown',jump);init();
function loop(){
  if(p.b){p.av+=-0.0038*Math.sin(p.a);if(Math.abs(p.av)<0.055&&Math.abs(p.a)<0.2)p.av=p.av>=0?0.065:-0.065;p.a+=p.av;p.x=p.b.x+Math.sin(p.a)*R;p.y=p.b.y+Math.cos(p.a)*R}
  else{p.vy+=G;p.x+=p.vx;p.y+=p.vy;for(let b of bars){let dx=p.x-b.x,dy=p.y-b.y;if(Math.hypot(dx,dy)<=R+10&&p.vy>-3&&!b.ok){bars.forEach(x=>{if(x.x<b.x)x.ok=true});p.b=b;p.a=Math.atan2(dx,dy);p.av=(p.vx*Math.cos(p.a))/R;if(Math.abs(p.av)<0.05)p.av=0.06;sc++;document.getElementById('sc').innerText=sc;if(sc>bs){bs=sc;localStorage.setItem('t_bs',bs);document.getElementById('bs').innerText=bs}break}}if(p.y>H+60)init()}
  if(bars[bars.length-1].x-cam<W+250)addB(bars[bars.length-1].x+175+Math.random()*60);
  cam+=(p.x-W*0.28-cam)*0.1;
  ctx.fillStyle='#000';ctx.fillRect(0,0,W,H);ctx.save();ctx.translate(-cam,0);
  for(let b of bars){ctx.beginPath();ctx.arc(b.x,b.y,R,0,7);ctx.strokeStyle='rgba(255,255,255,0.14)';ctx.stroke();ctx.beginPath();ctx.arc(b.x,b.y,9,0,7);ctx.fillStyle=b===p.b?'#30D158':'#fff';ctx.fill()}
  if(p.b){ctx.beginPath();ctx.moveTo(p.b.x,p.b.y);ctx.lineTo(p.x,p.y);ctx.strokeStyle='#8E8E93';ctx.lineWidth=4;ctx.stroke()}
  ctx.beginPath();ctx.arc(p.x,p.y,13,0,7);ctx.fillStyle='#fff';ctx.fill();
  ctx.restore();requestAnimationFrame(loop)
}loop();
<\/script></body></html>`;

const BLANK_HTML = `<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <style>
    body { margin: 0; background: #000; color: #fff; font-family: -apple-system, sans-serif; display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100vh; gap: 16px; }
    img { width: 88px; height: 88px; border-radius: 20px; border: 1px solid rgba(255,255,255,0.15); }
    button { background: #fff; color: #000; border: none; padding: 12px 24px; border-radius: 12px; font-size: 15px; font-weight: 600; cursor: pointer; }
    button:active { transform: scale(0.96); }
  </style>
</head>
<body>
  <img src="icon/AppIcon.png" alt="Icon">
  <h2 style="margin:0">Моё приложение</h2>
  <button id="tapBtn">Нажми: 0</button>
  <script>
    let n = 0;
    document.getElementById('tapBtn').onclick = () => {
      n++;
      if (window.iOS) window.iOS.vibrate();
      document.getElementById('tapBtn').innerText = 'Нажми: ' + n;
      console.log('Клик #' + n);
    };
  <\/script>
</body>
</html>`;

const PY_SAMPLE = `def skin_67():
    print("Активирован skin_67")
    return True

# Пример цикла с авто-табом
while True:
    skin_67()
    break
`;

const TOOL_HTML = `<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <style>
    body { margin: 0; padding: 24px 16px; background: #000; color: #fff; font-family: -apple-system, sans-serif; }
    input { width: 100%; box-sizing: border-box; padding: 12px; border-radius: 12px; border: 1px solid #333; background: #121214; color: #fff; margin-bottom: 12px; font-size: 15px; }
    button { width: 100%; padding: 12px; border-radius: 12px; border: none; background: #fff; color: #000; font-weight: 700; font-size: 15px; }
    li { background: #121214; padding: 12px; border-radius: 12px; margin-top: 8px; list-style: none; border: 1px solid #222; }
  </style>
</head>
<body>
  <h2>Заметки</h2>
  <input id="inp" placeholder="Новая запись...">
  <button onclick="add()">Добавить</button>
  <ul id="list" style="padding:0"></ul>
  <script>
    function add() {
      const inp = document.getElementById('inp');
      if (!inp.value.trim()) return;
      const li = document.createElement('li');
      li.innerText = inp.value;
      document.getElementById('list').appendChild(li);
      if (window.iOS) window.iOS.vibrate();
      console.log('Добавлено: ' + inp.value);
      inp.value = '';
    }
  <\/script>
</body>
</html>`;

const TEMPLATES = {
  turniki: { appName: 'Turniki2D', bundleId: 'com.tigran.turniki.', pip: [], folders: ['icon'], files: [{ path: 'index.html', lang: 'html', content: TURNIKI_HTML }] },
  blank: { appName: 'MonoApp', bundleId: 'com.tigran.app.', pip: [], folders: ['icon'], files: [{ path: 'index.html', lang: 'html', content: BLANK_HTML }] },
  python: { appName: 'PyApp', bundleId: 'com.tigran.py.', pip: ['micropip'], folders: ['icon', 'src'], files: [{ path: 'src/main.py', lang: 'py', content: PY_SAMPLE }, { path: 'index.html', lang: 'html', content: BLANK_HTML }] },
  tool: { appName: 'NotesIPA', bundleId: 'com.tigran.notes.', pip: [], folders: ['icon'], files: [{ path: 'index.html', lang: 'html', content: TOOL_HTML }] }
};

// === ПАНЕЛЬ БЫСТРЫХ КЛАВИШ БЕЗ ЛОЖНЫХ НАЖАТИЙ ПРИ СКРОЛЛЕ ===
function initQuickKeys() {
  const bar = document.getElementById('quickKeysBar');
  if (!bar) return;
  bar.innerHTML = '';
  QUICK_KEYS.forEach(k => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'qkey';
    btn.textContent = k.label;

    let sx = 0, sy = 0, moved = false, touched = false;

    btn.addEventListener('touchstart', (e) => {
      if (!e.touches.length) return;
      touched = true;
      moved = false;
      sx = e.touches[0].clientX;
      sy = e.touches[0].clientY;
    }, { passive: true });

    btn.addEventListener('touchmove', (e) => {
      if (!e.touches.length) return;
      if (Math.abs(e.touches[0].clientX - sx) > 8 || Math.abs(e.touches[0].clientY - sy) > 8) {
        moved = true;
      }
    }, { passive: true });

    btn.addEventListener('touchend', (e) => {
      if (!moved) {
        e.preventDefault();
        insertKey(k.val);
      }
      setTimeout(() => { touched = false; }, 320);
    });

    btn.addEventListener('mousedown', (e) => {
      if (touched) return;
      e.preventDefault();
      insertKey(k.val);
    });

    bar.appendChild(btn);
  });
}

function insertKey(val) {
  const area = document.getElementById('codeArea');
  if (!area) return;
  const start = area.selectionStart ?? area.value.length;
  const end = area.selectionEnd ?? area.value.length;
  area.value = area.value.slice(0, start) + val + area.value.slice(end);
  const pos = start + val.length;
  area.focus();
  area.setSelectionRange(pos, pos);
  pushHistoryNow();
  autoSave();
  updateEditorVisuals();
  if (document.getElementById('searchBox').classList.contains('open')) findMatches();
}

// === АВТО-ТАБ КАК В PYCHARM ===
function getIndentUnit() {
  const path = getCurrentFilePath() || '';
  return path.endsWith('.py') ? '    ' : '  ';
}

function handleSmartEnter() {
  const now = Date.now();
  if (now - lastSmartEnter < 60) return;
  lastSmartEnter = now;

  const area = document.getElementById('codeArea');
  const start = area.selectionStart ?? area.value.length;
  const end = area.selectionEnd ?? area.value.length;
  const before = area.value.slice(0, start);
  const after = area.value.slice(end);
  const lineStart = before.lastIndexOf('\n') + 1;
  const currentLine = before.slice(lineStart);
  const baseIndent = (currentLine.match(/^[ \t]*/) || [''])[0];
  const trimmed = currentLine.trim();
  const unit = getIndentUnit();

  let extra = '';
  if (trimmed.endsWith(':')) {
    extra = '    ';
  } else if (trimmed.endsWith('{') || trimmed.endsWith('[') || trimmed.endsWith('(')) {
    extra = unit;
  } else if (/^<[a-zA-Z][^/>]*>$/.test(trimmed) && !/^<(br|hr|img|input|meta|link)\b/i.test(trimmed)) {
    extra = unit;
  }

  if (trimmed.endsWith('{') && after.startsWith('}')) {
    const ins = '\n' + baseIndent + extra + '\n' + baseIndent;
    area.value = before + ins + after;
    const pos = start + 1 + baseIndent.length + extra.length;
    area.setSelectionRange(pos, pos);
  } else {
    const ins = '\n' + baseIndent + extra;
    area.value = before + ins + after;
    const pos = start + ins.length;
    area.setSelectionRange(pos, pos);
  }

  pushHistoryNow();
  autoSave();
  updateEditorVisuals();
}

function bindSmartEditorEvents() {
  const area = document.getElementById('codeArea');
  if (!area) return;

  area.addEventListener('keydown', (e) => {
    if (e.key === 'Tab') {
      e.preventDefault();
      insertKey(getIndentUnit());
      return;
    }
    if (e.key === 'Enter') {
      e.preventDefault();
      handleSmartEnter();
    }
  });

  area.addEventListener('beforeinput', (e) => {
    if (e.inputType === 'insertLineBreak') {
      e.preventDefault();
      handleSmartEnter();
    }
  });
}

// === ПОДСВЕТКА СИНТАКСИСА PYCHARM ===
function escapeHtml(s) {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function highlightCode(text, lang) {
  if (text.startsWith('/*IPABIN-')) {
    return `<span class="tok-com">${escapeHtml(text)}</span>`;
  }

  const isPyStyle = ['py', 'sh', 'yml', 'yaml'].includes(lang);
  const tokenRe = isPyStyle
    ? /(#[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\b(?:def|class|async|lambda|return|yield)\b|\b(?:while|for|break|continue)\b|\b(?:if|elif|else|try|except|finally|raise|import|from|as|with|pass|in|is|not|and|or|self|True|False|None)\b|\b[a-zA-Z_]\w*(?=\s*\()|\b\d+(?:\.\d+)?\b)/g
    : /(\/\*[\s\S]*?\*\/|\/\/[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`|<\/?[a-zA-Z][\w-]*|\/?>|\b(?:def|function|class|async|lambda|return|yield)\b|\b(?:while|for|do|break|continue)\b|\b(?:if|elif|else|try|catch|except|finally|import|from|export|default|const|let|var|new|await|switch|case|typeof|this|self|True|False|None|true|false|null|undefined)\b|\b[a-zA-Z_]\w*(?=\s*\()|\b\d+(?:\.\d+)?\b)/g;

  const fnSet = new Set(['def', 'function', 'class', 'async', 'lambda', 'return', 'yield']);
  const loopSet = new Set(['while', 'for', 'do', 'break', 'continue']);
  const kwSet = new Set(['if', 'elif', 'else', 'try', 'catch', 'except', 'finally', 'raise', 'import', 'from', 'as', 'with', 'pass', 'in', 'is', 'not', 'and', 'or', 'export', 'default', 'const', 'let', 'var', 'new', 'await', 'switch', 'case', 'typeof', 'this', 'self', 'True', 'False', 'None', 'true', 'false', 'null', 'undefined']);

  let out = '';
  let last = 0;
  let m;
  while ((m = tokenRe.exec(text)) !== null) {
    if (m.index > last) out += escapeHtml(text.slice(last, m.index));
    const tok = m[0];
    const esc = escapeHtml(tok);

    if (tok.startsWith('#') || tok.startsWith('//') || tok.startsWith('/*')) {
      out += `<span class="tok-com">${esc}</span>`;
    } else if (tok.startsWith('"') || tok.startsWith("'") || tok.startsWith('`')) {
      out += `<span class="tok-str">${esc}</span>`;
    } else if (tok.startsWith('<') || tok === '>' || tok === '/>') {
      out += `<span class="tok-tag">${esc}</span>`;
    } else if (fnSet.has(tok)) {
      out += `<span class="tok-fn">${esc}</span>`;
    } else if (loopSet.has(tok)) {
      out += `<span class="tok-loop">${esc}</span>`;
    } else if (kwSet.has(tok)) {
      out += `<span class="tok-kw">${esc}</span>`;
    } else if (/^\d/.test(tok)) {
      out += `<span class="tok-num">${esc}</span>`;
    } else {
      out += `<span class="tok-call">${esc}</span>`;
    }
    last = tokenRe.lastIndex;
  }
  if (last < text.length) out += escapeHtml(text.slice(last));
  return out + '\n ';
}

function updateEditorVisuals() {
  const area = document.getElementById('codeArea');
  const hl = document.getElementById('codeHighlight');
  if (!area || !hl) return;
  const path = getCurrentFilePath() || '';
  const lang = (path.split('.').pop() || 'js').toLowerCase();
  hl.innerHTML = highlightCode(area.value, lang);
  checkErrors();
  syncScroll();
}

function syncScroll() {
  const area = document.getElementById('codeArea');
  const hl = document.getElementById('codeHighlight');
  const gut = document.getElementById('lineGutter');
  if (gut) gut.scrollTop = area.scrollTop;
  if (hl) {
    hl.scrollTop = area.scrollTop;
    hl.scrollLeft = area.scrollLeft;
  }
}

// === UNDO / REDO И ПОИСК ===
function getCurrentFilePath() {
  if (!currentProject) return null;
  const sel = document.getElementById('editorFileSelect');
  const f = currentProject.files[sel.value];
  return (f && !isImageFile(f)) ? f.path : null;
}

function ensureHistory(path, content) {
  if (!historyMap[path]) historyMap[path] = { stack: [content], idx: 0 };
  return historyMap[path];
}

function pushHistoryNow() {
  const path = getCurrentFilePath();
  if (!path) return;
  const val = document.getElementById('codeArea').value;
  const h = ensureHistory(path, val);
  if (h.stack[h.idx] === val) { updateUndoRedoUI(); return; }
  h.stack = h.stack.slice(0, h.idx + 1);
  h.stack.push(val);
  if (h.stack.length > 80) h.stack.shift();
  h.idx = h.stack.length - 1;
  updateUndoRedoUI();
}

function scheduleHistoryPush() {
  clearTimeout(historyTimer);
  historyTimer = setTimeout(pushHistoryNow, 380);
}

function updateUndoRedoUI() {
  const path = getCurrentFilePath();
  const uBtn = document.getElementById('undoBtn');
  const rBtn = document.getElementById('redoBtn');
  if (!uBtn || !rBtn) return;
  if (!path || !historyMap[path]) { uBtn.disabled = true; rBtn.disabled = true; return; }
  const h = historyMap[path];
  uBtn.disabled = h.idx <= 0;
  rBtn.disabled = h.idx >= h.stack.length - 1;
}

function undoCode() {
  const path = getCurrentFilePath();
  if (!path || !historyMap[path]) return;
  clearTimeout(historyTimer);
  const h = historyMap[path];
  if (h.idx <= 0) return;
  h.idx--;
  document.getElementById('codeArea').value = h.stack[h.idx];
  autoSave();
  updateEditorVisuals();
  updateUndoRedoUI();
}

function redoCode() {
  const path = getCurrentFilePath();
  if (!path || !historyMap[path]) return;
  clearTimeout(historyTimer);
  const h = historyMap[path];
  if (h.idx >= h.stack.length - 1) return;
  h.idx++;
  document.getElementById('codeArea').value = h.stack[h.idx];
  autoSave();
  updateEditorVisuals();
  updateUndoRedoUI();
}

function toggleSearchBar() {
  const box = document.getElementById('searchBox');
  if (box.classList.toggle('open')) {
    document.getElementById('findInput').focus();
    findMatches();
  }
}

function findMatches() {
  const q = document.getElementById('findInput').value;
  const text = document.getElementById('codeArea').value;
  searchMatches = [];
  currentMatchIdx = -1;
  if (q) {
    const lowText = text.toLowerCase();
    const lowQ = q.toLowerCase();
    let pos = 0;
    while (true) {
      const found = lowText.indexOf(lowQ, pos);
      if (found === -1) break;
      searchMatches.push({ start: found, end: found + q.length });
      pos = found + Math.max(1, q.length);
    }
  }
  if (searchMatches.length) {
    currentMatchIdx = 0;
    document.getElementById('findCount').innerText = `1/${searchMatches.length}`;
  } else {
    document.getElementById('findCount').innerText = '0/0';
  }
}

function jumpMatch(dir) {
  if (!searchMatches.length) findMatches();
  if (!searchMatches.length) return;
  currentMatchIdx = (currentMatchIdx + dir + searchMatches.length) % searchMatches.length;
  const m = searchMatches[currentMatchIdx];
  const area = document.getElementById('codeArea');
  area.focus();
  area.setSelectionRange(m.start, m.end);
  const lineIdx = area.value.slice(0, m.start).split('\n').length - 1;
  area.scrollTop = Math.max(0, lineIdx * 20 - 80);
  syncScroll();
  document.getElementById('findCount').innerText = `${currentMatchIdx + 1}/${searchMatches.length}`;
}

function replaceCurrent() {
  const q = document.getElementById('findInput').value;
  if (!q) return;
  const rep = document.getElementById('replaceInput').value;
  if (!searchMatches.length) findMatches();
  if (!searchMatches.length) return;
  if (currentMatchIdx < 0 || currentMatchIdx >= searchMatches.length) currentMatchIdx = 0;
  const m = searchMatches[currentMatchIdx];
  const area = document.getElementById('codeArea');
  area.value = area.value.slice(0, m.start) + rep + area.value.slice(m.end);
  pushHistoryNow();
  autoSave();
  updateEditorVisuals();
  findMatches();
  if (searchMatches.length) jumpMatch(0);
}

function replaceAllMatches() {
  const q = document.getElementById('findInput').value;
  if (!q) return;
  const rep = document.getElementById('replaceInput').value;
  const area = document.getElementById('codeArea');
  const escaped = q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const re = new RegExp(escaped, 'gi');
  const count = (area.value.match(re) || []).length;
  if (!count) return;
  area.value = area.value.replace(re, () => rep);
  pushHistoryNow();
  autoSave();
  updateEditorVisuals();
  findMatches();
  const s = document.getElementById('saveStatus');
  s.style.display = 'block';
  s.innerText = `Заменено: ${count}`;
  setTimeout(() => { s.style.display = 'none'; }, 1400);
}

// === БАЗОВАЯ ЛОГИКА ===
function makeDefaultIconDataUrl(name) {
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 512;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#121214';
  ctx.fillRect(0, 0, 512, 512);
  ctx.fillStyle = '#FFFFFF';
  ctx.font = 'bold 240px -apple-system, sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText((name || 'A').charAt(0).toUpperCase(), 256, 268);
  return c.toDataURL('image/png');
}

function ensureProjectStructure(proj) {
  if (!proj.folders) proj.folders = [];
  if (!proj.iconPath) proj.iconPath = 'icon/AppIcon.png';
  if (!proj.updatedAt) proj.updatedAt = Date.now();

  let iconFile = proj.files.find(f => f.path === proj.iconPath || f.isIcon);
  if (!iconFile) {
    const iconDataUrl = proj.iconBase64 ? ('data:image/png;base64,' + proj.iconBase64) : makeDefaultIconDataUrl(proj.appName);
    proj.iconBase64 = iconDataUrl.split(',')[1];
    proj.files.push({ path: proj.iconPath, lang: 'png', isIcon: true, content: iconDataUrl });
  } else {
    proj.iconPath = iconFile.path;
    iconFile.isIcon = true;
    if (iconFile.content.startsWith('data:image/')) proj.iconBase64 = iconFile.content.split(',')[1];
  }

  proj.files.forEach(f => {
    const parts = f.path.split('/');
    if (parts.length > 1) {
      let acc = '';
      for (let i = 0; i < parts.length - 1; i++) {
        acc = acc ? acc + '/' + parts[i] : parts[i];
        if (!proj.folders.includes(acc)) proj.folders.push(acc);
      }
    }
  });
}

function applyTheme(theme) {
  const isLight = theme === 'light';
  document.body.classList.toggle('light', isLight);
  document.getElementById('themeBtn').innerText = isLight ? 'Чёрная' : 'Белая';
  try { localStorage.setItem(KEY_THEME, theme); } catch (e) {}
  sendNative({ action: 'setTheme', theme });
}

function toggleTheme() {
  applyTheme(document.body.classList.contains('light') ? 'dark' : 'light');
}

function showAlert(title, msg) {
  document.getElementById('lcAlertTitle').innerText = title;
  document.getElementById('lcAlertMsg').innerHTML = msg;
  document.getElementById('lcAlertOverlay').style.display = 'flex';
}
function closeAlert() { document.getElementById('lcAlertOverlay').style.display = 'none'; }

function openSettings() {
  document.getElementById('cloudAutoToggle').checked = cloudAutoEnabled;
  document.getElementById('cloudStatusText').innerText = cloudConnected
    ? 'iCloud подключён. Проекты синхронизируются напрямую.'
    : 'Подключи папку iCloud Drive один раз — дальше проекты синхронизируются автоматически.';
  document.getElementById('settingsModal').style.display = 'flex';
}
function closeSettings() { document.getElementById('settingsModal').style.display = 'none'; }

function onNativeInitState(b64) {
  try {
    const st = decodeB64Json(b64);
    if (st.theme) applyTheme(st.theme);
    cloudAutoEnabled = !!st.autoSync;
    cloudConnected = !!st.cloudConnected;
    if (cloudAutoEnabled && cloudConnected) syncCloudNow(false, true);
  } catch (e) {}
}

window.addEventListener('DOMContentLoaded', () => {
  initQuickKeys();
  bindSmartEditorEvents();
  const savedTheme = localStorage.getItem(KEY_THEME);
  if (savedTheme === 'light') {
    document.body.classList.add('light');
    document.getElementById('themeBtn').innerText = 'Чёрная';
  }
  sendNative({ action: 'getInitState' });
  renderSavedProjects();

  const draft = localStorage.getItem(KEY_DRAFT);
  if (draft) {
    try {
      const d = JSON.parse(draft);
      document.getElementById('recoveryDesc').innerText = `У вас есть запись «${d.appName}». Что сделать?`;
      document.getElementById('recoveryModal').style.display = 'flex';
    } catch (e) {
      localStorage.removeItem(KEY_DRAFT);
    }
  }
});

window.addEventListener('message', (e) => {
  if (!e.data || e.data.type !== 'previewLog') return;
  const box = document.getElementById('previewConsole');
  const div = document.createElement('div');
  div.className = e.data.level === 'error' ? 'log-line log-err' : 'log-line';
  div.innerText = '> ' + e.data.text;
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
});

function handleRecovery(choice) {
  const modal = document.getElementById('recoveryModal');
  const d = JSON.parse(localStorage.getItem(KEY_DRAFT) || 'null');
  modal.style.display = 'none';
  if (!d) return;
  if (choice === 1) {
    upsertProject(d);
    localStorage.removeItem(KEY_DRAFT);
    renderSavedProjects();
  } else if (choice === 2) {
    openWorkspace(d);
  } else {
    localStorage.removeItem(KEY_DRAFT);
  }
}

function autoSave() {
  if (!currentProject) return;
  currentProject.updatedAt = Date.now();
  const sel = document.getElementById('editorFileSelect');
  const f = currentProject.files[sel.value];
  if (f && !isImageFile(f)) f.content = document.getElementById('codeArea').value;
  try { localStorage.setItem(KEY_DRAFT, JSON.stringify(currentProject)); } catch (e) {}
}

function isImageFile(f) {
  return !!(f.isIcon || (f.content && f.content.startsWith('data:image/')) || /\.(png|jpg|jpeg|webp|gif)$/i.test(f.path));
}

function renderSavedProjects() {
  const el = document.getElementById('savedProjectsList');
  if (!savedProjects.length) {
    el.innerHTML = '<div style="font-size:13px;color:var(--muted);text-align:center;padding:8px;">Нет проектов. Выбери заготовку или импортируй ZIP.</div>';
    return;
  }
  el.innerHTML = savedProjects.map((p, i) => `
    <div class="row-item">
      <div class="row-left" onclick="openSaved(${i})">
        <div class="icon-box sm">${p.iconBase64 ? `<img src="data:image/png;base64,${p.iconBase64}">` : '◻️'}</div>
        <div style="min-width:0">
          <div style="font-size:14px;font-weight:700">${p.appName}</div>
          <div class="row-sub">${p.bundleId}</div>
        </div>
      </div>
      <button type="button" class="btn-del" onclick="deleteProj(${i})">Удалить</button>
    </div>`).join('');
}

function openSaved(i) { openWorkspace(JSON.parse(JSON.stringify(savedProjects[i]))); }

function deleteProj(i) {
  savedProjects.splice(i, 1);
  try { localStorage.setItem(KEY_PROJS, JSON.stringify(savedProjects)); } catch (e) {}
  renderSavedProjects();
  if (cloudAutoEnabled && cloudConnected) syncCloudNow(true, true);
}

function upsertProject(p) {
  if (!p.id) p.id = 'p_' + Date.now();
  p.updatedAt = Date.now();
  const idx = savedProjects.findIndex(x => x.id === p.id);
  if (idx >= 0) savedProjects[idx] = p;
  else savedProjects.unshift(p);
  try {
    localStorage.setItem(KEY_PROJS, JSON.stringify(savedProjects));
  } catch (e) {
    showAlert('Память заполнена', 'Лимит кэша 5 МБ заполнен. Используй ZIP-бэкап или iCloud в Настройках.');
  }
  if (cloudAutoEnabled && cloudConnected) syncCloudNow(true, true);
}

function saveProjectToLibrary() {
  if (!currentProject) return;
  upsertProject(currentProject);
  localStorage.removeItem(KEY_DRAFT);
  renderSavedProjects();
  showAlert('Сохранено', `Проект «${currentProject.appName}» сохранён.`);
}

function useTemplate(k) {
  const p = JSON.parse(JSON.stringify(TEMPLATES[k]));
  p.id = 'p_' + Date.now();
  p.bundleId += Math.floor(Math.random() * 900 + 100);
  p.iconBase64 = null;
  p.iconPath = 'icon/AppIcon.png';
  ensureProjectStructure(p);
  openWorkspace(p);
  autoSave();
}

function openWorkspace(p) {
  currentProject = p;
  historyMap = {};
  ensureProjectStructure(currentProject);
  document.getElementById('previewFrame').src = 'about:blank';
  document.getElementById('home-screen').classList.remove('active');
  document.getElementById('workspace-screen').style.display = 'block';
  document.getElementById('backHomeBtn').style.display = 'inline-block';
  document.getElementById('settingsBtn').style.display = 'none';
  document.getElementById('headerTitle').innerText = p.appName;
  document.getElementById('appName').value = p.appName;
  document.getElementById('bundleId').value = p.bundleId;
  updateIconUI();
  document.querySelectorAll('.tab').forEach((t, i) => t.classList.toggle('active', i === 0));
  document.querySelectorAll('#workspace-screen .section').forEach((s, i) => s.classList.toggle('active', i === 0));
  renderFiles();
  updateEditorSelect();
  renderPip();
}

function updateIconUI() {
  if (!currentProject) return;
  document.getElementById('iconPathLabel').innerText = currentProject.iconPath || 'icon/AppIcon.png';
  document.getElementById('iconPreview').innerHTML = currentProject.iconBase64
    ? `<img src="data:image/png;base64,${currentProject.iconBase64}">`
    : '◻️';
}

function goHome() {
  autoSave();
  document.getElementById('previewFrame').src = 'about:blank';
  document.getElementById('previewCard').classList.remove('preview-fullscreen');
  document.getElementById('workspace-screen').style.display = 'none';
  document.getElementById('home-screen').classList.add('active');
  document.getElementById('backHomeBtn').style.display = 'none';
  document.getElementById('settingsBtn').style.display = 'inline-block';
  document.getElementById('headerTitle').innerText = 'IPA Студия';
  renderSavedProjects();
}

function updateMeta() {
  if (!currentProject) return;
  currentProject.appName = document.getElementById('appName').value.trim() || 'App';
  currentProject.bundleId = document.getElementById('bundleId').value.trim() || 'com.app';
  document.getElementById('headerTitle').innerText = currentProject.appName;
  autoSave();
}

function switchTab(name, el) {
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('#workspace-screen .section').forEach(s => s.classList.remove('active'));
  el.classList.add('active');
  document.getElementById('tab-' + name).classList.add('active');
  if (name === 'files') renderFiles();
  if (name === 'editor') updateEditorSelect();
  if (name === 'preview') renderLivePreview();
}

function makeUniquePath(desiredPath) {
  if (!currentProject.files.some(x => x.path === desiredPath)) return desiredPath;
  const slash = desiredPath.lastIndexOf('/');
  const dir = slash >= 0 ? desiredPath.slice(0, slash + 1) : '';
  const name = slash >= 0 ? desiredPath.slice(slash + 1) : desiredPath;
  const dot = name.lastIndexOf('.');
  const base = dot > 0 ? name.slice(0, dot) : name;
  const ext = dot > 0 ? name.slice(dot) : '';
  let n = 2;
  while (currentProject.files.some(x => x.path === `${dir}${base}_${n}${ext}`)) n++;
  return `${dir}${base}_${n}${ext}`;
}

function loadIcon(e) {
  const f = e.target.files[0];
  if (!f || !currentProject) return;
  resizeImageToPng(f, (url) => {
    const iconPath = currentProject.iconPath || 'icon/AppIcon.png';
    currentProject.iconBase64 = url.split(',')[1];
    let existing = currentProject.files.find(x => x.path === iconPath);
    if (existing) { existing.content = url; existing.isIcon = true; }
    else currentProject.files.push({ path: iconPath, lang: 'png', isIcon: true, content: url });
    ensureProjectStructure(currentProject);
    updateIconUI();
    renderFiles();
    autoSave();
  });
  e.target.value = '';
}

function uploadFilesToFolder(e) {
  const list = Array.from(e.target.files || []);
  if (!list.length || !currentProject) return;
  const folder = document.getElementById('targetFolderSelect').value;

  list.forEach(file => {
    const ext = (file.name.split('.').pop() || 'txt').toLowerCase();
    const isImg = /^image\//.test(file.type) || ['png', 'jpg', 'jpeg', 'webp', 'gif'].includes(ext);
    const rawPath = folder ? `${folder}/${file.name}` : file.name;
    const finalPath = makeUniquePath(rawPath);

    if (isImg) {
      resizeImageToPng(file, (url) => {
        currentProject.files.push({ path: finalPath, lang: 'png', isIcon: false, content: url });
        ensureProjectStructure(currentProject);
        renderFiles();
        autoSave();
      });
    } else {
      const r = new FileReader();
      r.onload = ev => {
        currentProject.files.push({ path: finalPath, lang: ext, content: String(ev.target.result || '') });
        ensureProjectStructure(currentProject);
        renderFiles();
        updateEditorSelect();
        autoSave();
      };
      r.readAsText(file);
    }
  });
  e.target.value = '';
}

function resizeImageToPng(file, cb) {
  const r = new FileReader();
  r.onload = ev => {
    const img = new Image();
    img.onload = () => {
      const c = document.createElement('canvas');
      c.width = 512;
      c.height = 512;
      const ctx = c.getContext('2d');
      ctx.fillStyle = '#000000';
      ctx.fillRect(0, 0, 512, 512);
      ctx.drawImage(img, 0, 0, 512, 512);
      cb(c.toDataURL('image/png'));
    };
    img.src = ev.target.result;
  };
  r.readAsDataURL(file);
}

function setAsAppIcon(fileIdx) {
  const f = currentProject.files[fileIdx];
  if (!f || !isImageFile(f)) return;
  currentProject.files.forEach(x => { x.isIcon = false; });
  f.isIcon = true;
  currentProject.iconPath = f.path;
  currentProject.iconBase64 = f.content.split(',')[1];
  updateIconUI();
  renderFiles();
  autoSave();
  showAlert('Иконка обновлена', `Теперь иконка: <b>${f.path}</b>.`);
}

// === ПАПКИ И ФАЙЛЫ ===
function renderFolderSelector() {
  const sel = document.getElementById('targetFolderSelect');
  const prev = sel.value;
  const folders = [...new Set(currentProject.folders || [])].sort();
  sel.innerHTML = `<option value="">Корень проекта (/)</option>` +
    folders.map(f => `<option value="${f}">📁 ${f}/</option>`).join('');
  if (folders.includes(prev)) sel.value = prev;
}

function createFolder() {
  const raw = document.getElementById('newItemName').value.trim().replace(/^\/+|\/+$/g, '');
  if (!raw || !currentProject) return;
  const base = document.getElementById('targetFolderSelect').value;
  const full = base ? `${base}/${raw}` : raw;
  if (!currentProject.folders.includes(full)) currentProject.folders.push(full);
  document.getElementById('newItemName').value = '';
  renderFiles();
  autoSave();
}

function createFile() {
  const raw = document.getElementById('newItemName').value.trim().replace(/^\/+/, '');
  if (!raw || !currentProject) return;
  const base = document.getElementById('targetFolderSelect').value;
  const fullPath = makeUniquePath(base ? `${base}/${raw}` : raw);
  const ext = (fullPath.split('.').pop() || 'txt').toLowerCase();
  currentProject.files.push({ path: fullPath, lang: ext, content: '' });
  ensureProjectStructure(currentProject);
  document.getElementById('newItemName').value = '';
  renderFiles();
  updateEditorSelect();
  autoSave();
}

function toggleFolder(folder) {
  collapsedFolders[folder] = !collapsedFolders[folder];
  renderFiles();
}

function renderFiles() {
  if (!currentProject) return;
  ensureProjectStructure(currentProject);
  renderFolderSelector();
  document.getElementById('fileCount').innerText = `${currentProject.folders.length} пап. · ${currentProject.files.length} ф.`;

  const folders = [...new Set(currentProject.folders)].sort();
  let html = '';

  currentProject.files.forEach((f, i) => {
    if (!f.path.includes('/')) html += renderFileRow(f, i, false);
  });

  folders.forEach(folder => {
    const isClosed = !!collapsedFolders[folder];
    const inside = currentProject.files
      .map((f, i) => ({ f, i }))
      .filter(({ f }) => f.path.startsWith(folder + '/') && !f.path.slice(folder.length + 1).includes('/'));

    html += `
      <div class="row-item">
        <div class="row-left" onclick="toggleFolder('${folder.replace(/'/g, "\\'")}')">
          <span style="font-size:16px">${isClosed ? '📁' : '📂'}</span>
          <div style="min-width:0">
            <div style="font-size:14px;font-weight:700">${folder}/</div>
            <div class="row-sub">${inside.length} файл.</div>
          </div>
        </div>
        <div class="row-actions">
          <button type="button" class="btn-mini" onclick="openRename('folder','${folder.replace(/'/g, "\\'")}')">✎</button>
          <button type="button" class="btn-del" onclick="deleteFolder('${folder.replace(/'/g, "\\'")}')">×</button>
        </div>
      </div>`;

    if (!isClosed) inside.forEach(({ f, i }) => { html += renderFileRow(f, i, true); });
  });

  document.getElementById('fileList').innerHTML = html;
}

function renderFileRow(f, i, nested) {
  const shortName = f.path.split('/').pop();
  const img = isImageFile(f);
  const left = img
    ? `<div class="row-left" onclick="${f.isIcon ? "document.getElementById('iconInput').click()" : `setAsAppIcon(${i})`}">
         <div class="icon-box sm"><img src="${f.content}"></div>
         <div style="min-width:0">
           <div style="font-size:13px;font-weight:600;overflow:hidden;text-overflow:ellipsis">${shortName}</div>
           <div class="row-sub">${f.isIcon ? 'Иконка приложения' : 'Нажми, чтобы сделать иконкой'}</div>
         </div>
       </div>`
    : `<div class="row-left" onclick="jumpEdit(${i})">
         <span class="tag">${f.lang}</span>
         <span style="font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${shortName}</span>
       </div>`;

  const starBtn = img && !f.isIcon ? `<button type="button" class="btn-mini" onclick="setAsAppIcon(${i})">★</button>` : '';
  const iconBadge = f.isIcon ? `<span class="tag icon-tag">ICON</span>` : '';
  const delBtn = f.path === 'index.html' ? '' : `<button type="button" class="btn-del" onclick="delFile(${i})">×</button>`;

  return `
    <div class="row-item ${nested ? 'nested' : ''}">
      ${left}
      <div class="row-actions">
        ${iconBadge}
        ${starBtn}
        <button type="button" class="btn-mini" onclick="openRename('file', ${i})">✎</button>
        ${delBtn}
      </div>
    </div>`;
}

function openRename(type, target) {
  renameTarget = { type, target };
  document.getElementById('renameTitle').innerText = type === 'folder' ? 'Переименовать папку' : 'Переименовать / переместить файл';
  document.getElementById('renameInput').value = type === 'folder' ? target : currentProject.files[target].path;
  document.getElementById('renameModal').style.display = 'flex';
}
function closeRename() { document.getElementById('renameModal').style.display = 'none'; }

function confirmRename() {
  if (!renameTarget || !currentProject) return;
  const val = document.getElementById('renameInput').value.trim().replace(/^\/+|\/+$/g, '');
  if (!val) return;

  if (renameTarget.type === 'folder') {
    const oldF = renameTarget.target;
    if (oldF !== val) {
      currentProject.folders = currentProject.folders.map(f =>
        f === oldF ? val : (f.startsWith(oldF + '/') ? val + f.slice(oldF.length) : f)
      );
      currentProject.files.forEach(f => {
        if (f.path.startsWith(oldF + '/')) {
          const newP = val + f.path.slice(oldF.length);
          if (currentProject.iconPath === f.path) currentProject.iconPath = newP;
          f.path = newP;
        }
      });
    }
  } else {
    const f = currentProject.files[renameTarget.target];
    if (f) {
      if (currentProject.iconPath === f.path) currentProject.iconPath = val;
      f.path = val;
      f.lang = (val.split('.').pop() || 'txt').toLowerCase();
    }
  }
  closeRename();
  ensureProjectStructure(currentProject);
  updateIconUI();
  renderFiles();
  updateEditorSelect();
  autoSave();
}

function deleteFolder(folder) {
  currentProject.folders = currentProject.folders.filter(f => f !== folder && !f.startsWith(folder + '/'));
  currentProject.files = currentProject.files.filter(f => f.path === 'index.html' ? true : !f.path.startsWith(folder + '/'));
  ensureProjectStructure(currentProject);
  renderFiles();
  updateEditorSelect();
  autoSave();
}

function delFile(i) {
  if (currentProject.files[i].path === 'index.html') return;
  currentProject.files.splice(i, 1);
  ensureProjectStructure(currentProject);
  renderFiles();
  updateEditorSelect();
  autoSave();
}

// === РЕДАКТОР ===
function jumpEdit(i) {
  switchTab('editor', document.querySelectorAll('.tab')[2]);
  document.getElementById('editorFileSelect').value = i;
  openFileInEditor();
}

function updateEditorSelect() {
  if (!currentProject) return;
  const sel = document.getElementById('editorFileSelect');
  const prev = sel.value;
  sel.innerHTML = currentProject.files.map((f, i) => isImageFile(f) ? '' : `<option value="${i}">${f.path}</option>`).join('');
  if (prev && currentProject.files[prev] && !isImageFile(currentProject.files[prev])) sel.value = prev;
  openFileInEditor();
}

function openFileInEditor() {
  const idx = document.getElementById('editorFileSelect').value;
  const f = currentProject && currentProject.files[idx];
  if (f && !isImageFile(f)) {
    document.getElementById('codeArea').value = f.content;
    document.getElementById('errPopup').style.display = 'none';
    ensureHistory(f.path, f.content);
    updateUndoRedoUI();
    updateEditorVisuals();
    if (document.getElementById('searchBox').classList.contains('open')) findMatches();
  }
}

function onCodeInput() {
  autoSave();
  scheduleHistoryPush();
  updateEditorVisuals();
  if (document.getElementById('searchBox').classList.contains('open')) findMatches();
}

function checkErrors() {
  const text = document.getElementById('codeArea').value;
  const lines = text.split('\n');
  lineErrors = {};
  if (!text.startsWith('/*IPABIN-')) {
    const stack = [];
    const pairs = { '(': ')', '{': '}', '[': ']' };
    const close = { ')': '(', '}': '{', ']': '[' };
    lines.forEach((txt, idx) => {
      const ln = idx + 1;
      let inStr = null;
      for (let i = 0; i < txt.length; i++) {
        const ch = txt[i];
        if (ch === '\\') { i++; continue; }
        if (inStr) { if (ch === inStr) inStr = null; continue; }
        if (ch === '"' || ch === "'") { inStr = ch; continue; }
        if (pairs[ch]) stack.push({ ch, ln });
        else if (close[ch]) {
          const last = stack.pop();
          if (!last || last.ch !== close[ch]) lineErrors[ln] = `Строка ${ln}: Непарная скобка «${ch}»`;
        }
      }
    });
    stack.forEach(u => { if (!lineErrors[u.ln]) lineErrors[u.ln] = `Строка ${u.ln}: Незакрытая скобка «${u.ch}»`; });
  }
  const cnt = Object.keys(lineErrors).length;
  const badge = document.getElementById('errBadge');
  badge.innerText = cnt ? `Ошибок: ${cnt}` : 'Редактор';
  badge.style.color = cnt ? 'var(--danger)' : 'var(--text)';
  document.getElementById('lineGutter').innerHTML = lines.map((_, i) => {
    const ln = i + 1;
    return lineErrors[ln]
      ? `<div class="l-num"><span class="err-dot" onclick="showErr(${ln})"></span>${ln}</div>`
      : `<div class="l-num">${ln}</div>`;
  }).join('');
}

function showErr(ln) {
  const p = document.getElementById('errPopup');
  p.style.display = 'block';
  p.innerHTML = `<b>Ошибка:</b> ${lineErrors[ln]}`;
}

function saveCurrentCode() {
  pushHistoryNow();
  autoSave();
  const s = document.getElementById('saveStatus');
  s.style.display = 'block';
  s.innerText = 'Код применён';
  setTimeout(() => { s.style.display = 'none'; }, 1200);
}

function runEncrypt() {
  const text = document.getElementById('codeArea').value;
  if (!text) return;
  if (text.trim().startsWith('/*IPABIN-')) return showAlert('Уже зашифровано', 'Этот файл уже зашифрован.');
  const password = document.getElementById('cryptoPass').value;
  const mode = document.getElementById('cryptoMode').value;
  if (hasNative()) sendNative({ action: 'encryptCode', text, password, mode });
  else showAlert('CryptoKit', 'Шифрование AES-256 работает внутри iOS приложения.');
}

function runDecrypt() {
  const text = document.getElementById('codeArea').value;
  if (!text.trim().startsWith('/*IPABIN-')) return showAlert('Не зашифровано', 'Этот файл не содержит шифрования IPABIN.');
  const password = document.getElementById('cryptoPass').value;
  if (hasNative()) sendNative({ action: 'decryptCode', text, password });
  else showAlert('CryptoKit', 'Расшифровка работает внутри iOS приложения.');
}

function onCryptoResult(b64) {
  const res = decodeB64Json(b64);
  if (!res.ok) return showAlert('Ошибка', res.error);
  document.getElementById('codeArea').value = res.text;
  pushHistoryNow();
  autoSave();
  updateEditorVisuals();
  showAlert('Готово', res.mode === 'encrypt' ? 'Код зашифрован (AES-256).' : 'Код успешно разбинарен.');
}

// === PIP ===
function addPip() {
  const v = document.getElementById('pipInput').value.trim();
  if (!v || !currentProject) return;
  if (!currentProject.pip) currentProject.pip = [];
  if (!currentProject.pip.includes(v)) currentProject.pip.push(v);
  document.getElementById('pipInput').value = '';
  renderPip();
  autoSave();
}
function remPip(i) { currentProject.pip.splice(i, 1); renderPip(); autoSave(); }
function renderPip() {
  const b = document.getElementById('pipList');
  if (!currentProject || !currentProject.pip || !currentProject.pip.length) {
    b.innerText = 'Пакеты не добавлены';
    return;
  }
  b.innerHTML = currentProject.pip.map((p, i) =>
    `<span class="tag" style="display:inline-block;margin:0 6px 6px 0">${p} <b onclick="remPip(${i})" style="cursor:pointer;margin-left:4px">×</b></span>`
  ).join('');
}

// === БЫСТРЫЙ RAM-ПРЕДПРОСМОТР + НАТИВНЫЙ ПОЛНЫЙ ЭКРАН + БРАУЗЕР ===
function renderLivePreview() {
  if (!currentProject) return;
  autoSave();
  document.getElementById('previewConsole').innerHTML = 'Запуск...';
  if (hasNative()) {
    sendNative({ action: 'startPreview', files: currentProject.files, mode: 'inline' });
  } else {
    const idxFile = currentProject.files.find(x => x.path === 'index.html') || currentProject.files[0];
    document.getElementById('previewFrame').srcdoc = idxFile ? idxFile.content : '';
  }
}

function onPreviewReady(b64) {
  const res = decodeB64Json(b64);
  if (res.url) document.getElementById('previewFrame').src = res.url;
  const wifiBox = document.getElementById('wifiLiveBox');
  if (res.wifiUrl) {
    wifiBox.style.display = 'block';
    wifiBox.innerText = 'Wi-Fi Live (открой с другого устройства): ' + res.wifiUrl;
  } else {
    wifiBox.style.display = 'none';
  }
}

function openNativeFullscreen() {
  if (!currentProject) return;
  autoSave();
  if (hasNative()) {
    sendNative({ action: 'startPreview', files: currentProject.files, mode: 'native' });
  } else {
    const card = document.getElementById('previewCard');
    const isFs = card.classList.toggle('preview-fullscreen');
    document.getElementById('fsBtn').innerText = isFs ? 'Свернуть' : 'На весь экран';
  }
}

function openInSystemBrowser() {
  if (!currentProject) return;
  autoSave();
  if (hasNative()) {
    sendNative({ action: 'startPreview', files: currentProject.files, mode: 'browser' });
  } else {
    showAlert('Браузер', 'Открытие локального сервера в браузере работает внутри iOS приложения.');
  }
}

// === iCLOUD + ZIP БЭКАП ===
function connectICloud() {
  if (!hasNative()) return showAlert('iCloud', 'Доступно внутри iOS приложения.');
  sendNative({ action: 'connectICloudFolder' });
}

function onCloudConnected(b64) {
  const res = decodeB64Json(b64);
  if (!res.ok) return showAlert('iCloud', res.error || 'Не удалось подключить.');
  cloudConnected = true;
  cloudAutoEnabled = true;
  document.getElementById('cloudAutoToggle').checked = true;
  document.getElementById('cloudStatusText').innerText = `Подключено к папке «${res.folder}».`;
  syncCloudNow(false, false);
}

function toggleCloudAuto(val) {
  cloudAutoEnabled = val;
  sendNative({ action: 'setICloudAuto', enabled: val });
  if (val && !cloudConnected) connectICloud();
}

function syncCloudNow(pushOnly, silent) {
  if (!hasNative()) return;
  window._cloudSilent = !!silent;
  sendNative({ action: 'cloudSyncNow', data: JSON.stringify(savedProjects), pushOnly: !!pushOnly });
}

function onCloudSyncResult(b64) {
  const res = decodeB64Json(b64);
  if (!res.ok) { if (!window._cloudSilent) showAlert('iCloud', res.error); return; }
  try {
    savedProjects = JSON.parse(res.data);
    try { localStorage.setItem(KEY_PROJS, JSON.stringify(savedProjects)); } catch (e) {}
    renderSavedProjects();
    if (!window._cloudSilent) showAlert('iCloud синхронизирован', `Проектов: ${res.count}`);
  } catch (e) {}
}

function exportAllProjectsZip() {
  if (!savedProjects.length) return showAlert('Пусто', 'Сначала сохрани хотя бы один проект.');
  if (!hasNative()) return showAlert('ZIP', 'Доступно внутри iOS приложения.');
  sendNative({ action: 'exportAllZip', data: JSON.stringify(savedProjects) });
}

function onBackupExportDone(b64) {
  const res = decodeB64Json(b64);
  if (res.error) showAlert('Ошибка ZIP', res.error);
  else showAlert('ZIP создан', `Архив <b>${res.filename}</b> готов.`);
}

function importAllProjectsZip() {
  if (!hasNative()) return showAlert('ZIP', 'Доступно внутри iOS приложения.');
  sendNative({ action: 'importAllZip' });
}

function onBackupImportDone(b64) {
  const res = decodeB64Json(b64);
  if (res.error) return showAlert('Ошибка ZIP', res.error);
  try {
    const imported = JSON.parse(res.data);
    let added = 0;
    imported.forEach(p => {
      ensureProjectStructure(p);
      const idx = savedProjects.findIndex(x => x.id === p.id);
      if (idx >= 0) savedProjects[idx] = p;
      else { savedProjects.unshift(p); added++; }
    });
    try { localStorage.setItem(KEY_PROJS, JSON.stringify(savedProjects)); } catch (e) {}
    renderSavedProjects();
    closeSettings();
    showAlert('Импорт завершён', `Загружено проектов: ${imported.length} (новых: ${added}).`);
  } catch (e) {
    showAlert('Ошибка', 'Повреждённый архив.');
  }
}

// === ИМПОРТ САЙТА ИЗ ZIP + IPA ===
function openSiteZipPicker() {
  if (hasNative()) sendNative({ action: 'pickSiteZip' });
  else showAlert('ZIP', 'Импорт сайта из .ZIP работает внутри iOS приложения.');
}

function onSiteZipExtractedB64(b64) {
  try {
    const res = decodeB64Json(b64);
    if (res.error) return showAlert('Ошибка ZIP', res.error);
    const p = {
      id: 'p_' + Date.now(),
      appName: res.appName || 'ZipProject',
      bundleId: res.bundleId || ('com.tigran.zip.' + Math.floor(Math.random() * 900 + 100)),
      iconBase64: res.iconBase64 || null,
      iconPath: res.iconPath || 'icon/AppIcon.png',
      folders: res.folders || ['icon'],
      pip: [],
      files: res.files || []
    };
    ensureProjectStructure(p);
    upsertProject(p);
    renderSavedProjects();
    openWorkspace(p);
    showAlert('Сайт загружен', `Проект <b>${p.appName}</b> создан (${p.files.length} файлов).`);
  } catch (e) {
    showAlert('Ошибка', 'Сбой импорта ZIP: ' + e.message);
  }
}

function openNativeIPAPicker() {
  if (hasNative()) sendNative({ action: 'pickIPA' });
  else document.getElementById('ipaExtractInput').click();
}

function handleIPAFileUpload(e) {
  showAlert('LiveContainer', 'Распаковка .IPA работает внутри iOS приложения.');
  e.target.value = '';
}

function onIPAExtractedB64(b64) {
  try {
    const res = decodeB64Json(b64);
    if (res.error) return showAlert('IPA', res.error);
    const p = {
      id: 'p_' + Date.now(),
      appName: res.appName || 'ImportedIPA',
      bundleId: res.bundleId || 'com.imported.app',
      iconBase64: res.iconBase64 || null,
      iconPath: 'icon/AppIcon.png',
      folders: ['icon'],
      pip: [],
      files: res.files || []
    };
    ensureProjectStructure(p);
    upsertProject(p);
    renderSavedProjects();
    openWorkspace(p);
    if (res.warnings && res.warnings.length) {
      showAlert('IPA импортирован', res.warnings.map(w => `• ${w}`).join('<br><br>'));
    }
  } catch (e) {
    showAlert('Ошибка', 'Сбой разбора IPA: ' + e.message);
  }
}

function buildOfflineIPA() {
  if (!currentProject) return;
  ensureProjectStructure(currentProject);
  const btn = document.getElementById('buildBtn');
  const out = document.getElementById('buildOutput');
  const files = [...currentProject.files];
  if (currentProject.pip && currentProject.pip.length) {
    files.push({ path: 'requirements.txt', lang: 'txt', content: currentProject.pip.join('\n') });
  }
  btn.innerText = 'Сборка...';
  out.style.display = 'block';
  out.innerText = 'Упаковываем проект в .ipa...';

  if (hasNative()) {
    sendNative({
      action: 'buildIPA',
      appName: currentProject.appName,
      bundleId: currentProject.bundleId,
      files,
      iconBase64: currentProject.iconBase64,
      iconPath: currentProject.iconPath || 'icon/AppIcon.png'
    });
  } else {
    btn.innerText = 'Собрать 1 IPA на телефон';
    out.innerText = 'Сборка .ipa работает внутри iOS / LiveContainer.';
  }
}

function onNativeBuildSuccess(name) {
  document.getElementById('buildBtn').innerText = 'Собрать 1 IPA на телефон';
  document.getElementById('buildOutput').innerHTML = `Готово: <b>${name}</b>. Выбери <b>Install as new</b> в LiveContainer.`;
}

function onNativeBuildError(err) {
  document.getElementById('buildBtn').innerText = 'Собрать 1 IPA на телефон';
  document.getElementById('buildOutput').innerText = 'Ошибка: ' + err;
}
