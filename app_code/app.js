const KEY_PROJS = 'ipa_projs_v6';
const KEY_DRAFT = 'ipa_draft_v6';
const KEY_THEME = 'ipa_theme_v6';

let savedProjects = JSON.parse(localStorage.getItem(KEY_PROJS) || '[]');
let currentProject = null;
let lineErrors = {};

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
function jump(){if(p.b){let s=p.av*R*1.38;p.vx=Math.cos(p.a)*s+2.2;p.vy=-Math.abs(Math.sin(p.a)*s)-6.8;p.b=null}}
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
      document.getElementById('tapBtn').innerText = 'Нажми: ' + n;
      console.log('Клик #' + n);
    };
  <\/script>
</body>
</html>`;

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
      console.log('Добавлено: ' + inp.value);
      inp.value = '';
    }
  <\/script>
</body>
</html>`;

const TEMPLATES = {
  turniki: { appName: 'Turniki2D', bundleId: 'com.tigran.turniki.', pip: [], files: [{ path: 'index.html', lang: 'html', content: TURNIKI_HTML }] },
  blank: { appName: 'MonoApp', bundleId: 'com.tigran.app.', pip: [], files: [{ path: 'index.html', lang: 'html', content: BLANK_HTML }] },
  python: { appName: 'PyApp', bundleId: 'com.tigran.py.', pip: ['micropip'], files: [{ path: 'index.html', lang: 'html', content: BLANK_HTML }, { path: 'main.py', lang: 'py', content: 'print("Hello iOS")\n' }] },
  tool: { appName: 'NotesIPA', bundleId: 'com.tigran.notes.', pip: [], files: [{ path: 'index.html', lang: 'html', content: TOOL_HTML }] }
};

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

function ensureIconFile(proj) {
  const iconDataUrl = proj.iconBase64 ? ('data:image/png;base64,' + proj.iconBase64) : makeDefaultIconDataUrl(proj.appName);
  proj.iconBase64 = iconDataUrl.split(',')[1];
  const idx = proj.files.findIndex(f => f.path === 'icon/AppIcon.png');
  const fileObj = { path: 'icon/AppIcon.png', lang: 'png', isIcon: true, content: iconDataUrl };
  if (idx >= 0) proj.files[idx] = fileObj;
  else proj.files.push(fileObj);
}

function toggleTheme() {
  const isLight = document.body.classList.toggle('light');
  document.getElementById('themeBtn').innerText = isLight ? 'Чёрная' : 'Белая';
  try { localStorage.setItem(KEY_THEME, isLight ? 'light' : 'dark'); } catch (e) {}
}

function showAlert(title, msg) {
  document.getElementById('lcAlertTitle').innerText = title;
  document.getElementById('lcAlertMsg').innerHTML = msg;
  document.getElementById('lcAlertOverlay').style.display = 'flex';
}

function closeAlert() {
  document.getElementById('lcAlertOverlay').style.display = 'none';
}

window.addEventListener('DOMContentLoaded', () => {
  if (localStorage.getItem(KEY_THEME) === 'light') {
    document.body.classList.add('light');
    document.getElementById('themeBtn').innerText = 'Чёрная';
  }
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
  const sel = document.getElementById('editorFileSelect');
  const f = currentProject.files[sel.value];
  if (f && !f.isIcon) {
    f.content = document.getElementById('codeArea').value;
  }
  try {
    localStorage.setItem(KEY_DRAFT, JSON.stringify(currentProject));
  } catch (e) {}
}

function renderSavedProjects() {
  const el = document.getElementById('savedProjectsList');
  if (!savedProjects.length) {
    el.innerHTML = '<div style="font-size:13px;color:var(--muted);text-align:center;padding:8px;">Нет проектов. Выбери заготовку ниже.</div>';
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

function openSaved(i) {
  openWorkspace(JSON.parse(JSON.stringify(savedProjects[i])));
}

function deleteProj(i) {
  savedProjects.splice(i, 1);
  try { localStorage.setItem(KEY_PROJS, JSON.stringify(savedProjects)); } catch (e) {}
  renderSavedProjects();
}

function upsertProject(p) {
  if (!p.id) p.id = 'p_' + Date.now();
  const idx = savedProjects.findIndex(x => x.id === p.id);
  if (idx >= 0) savedProjects[idx] = p;
  else savedProjects.unshift(p);
  try {
    localStorage.setItem(KEY_PROJS, JSON.stringify(savedProjects));
  } catch (e) {
    showAlert('Память заполнена', 'Проект открыт, но не влез в кэш (лимит 5 МБ). Сохрани его через «В iCloud».');
  }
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
  ensureIconFile(p);
  openWorkspace(p);
  autoSave();
}

function openWorkspace(p) {
  currentProject = p;
  ensureIconFile(currentProject);
  document.getElementById('previewFrame').srcdoc = '';
  document.getElementById('home-screen').classList.remove('active');
  document.getElementById('workspace-screen').style.display = 'block';
  document.getElementById('backHomeBtn').style.display = 'inline-block';
  document.getElementById('headerTitle').innerText = p.appName;
  document.getElementById('appName').value = p.appName;
  document.getElementById('bundleId').value = p.bundleId;
  document.getElementById('iconPreview').innerHTML = `<img src="data:image/png;base64,${p.iconBase64}">`;
  document.querySelectorAll('.tab').forEach((t, i) => t.classList.toggle('active', i === 0));
  document.querySelectorAll('#workspace-screen .section').forEach((s, i) => s.classList.toggle('active', i === 0));
  renderFiles();
  updateEditorSelect();
  renderPip();
}

function goHome() {
  autoSave();
  document.getElementById('previewFrame').srcdoc = '';
  document.getElementById('previewCard').classList.remove('preview-fullscreen');
  document.getElementById('workspace-screen').style.display = 'none';
  document.getElementById('home-screen').classList.add('active');
  document.getElementById('backHomeBtn').style.display = 'none';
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

function loadIcon(e) {
  const f = e.target.files[0];
  if (!f || !currentProject) return;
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
      const url = c.toDataURL('image/png');
      currentProject.iconBase64 = url.split(',')[1];
      ensureIconFile(currentProject);
      document.getElementById('iconPreview').innerHTML = `<img src="${url}">`;
      renderFiles();
      autoSave();
    };
    img.src = ev.target.result;
  };
  r.readAsDataURL(f);
  e.target.value = '';
}

function openNativeIPAPicker() {
  if (window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.nativeBuilder) {
    window.webkit.messageHandlers.nativeBuilder.postMessage({ action: 'pickIPA' });
  } else {
    document.getElementById('ipaExtractInput').click();
  }
}

function handleIPAFileUpload(e) {
  const f = e.target.files[0];
  if (!f) return;
  const r = new FileReader();
  r.onload = ev => {
    if (window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.nativeBuilder) {
      window.webkit.messageHandlers.nativeBuilder.postMessage({
        action: 'parseIPA',
        data: ev.target.result.split(',')[1]
      });
    } else {
      showAlert('LiveContainer', 'Распаковка .IPA работает внутри iOS приложения.');
    }
  };
  r.readAsDataURL(f);
  e.target.value = '';
}

function onIPAExtractedB64(b64) {
  try {
    const bin = atob(b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const jsonStr = new TextDecoder('utf-8').decode(bytes);
    onIPAExtracted(jsonStr);
  } catch (e) {
    showAlert('Ошибка', 'Не удалось прочитать ответ: ' + e.message);
  }
}

function onIPAExtracted(jsonStr) {
  try {
    const res = JSON.parse(jsonStr);
    if (res.error) return showAlert('LiveContainer', res.error);
    const p = {
      id: 'p_' + Date.now(),
      appName: res.appName || 'ImportedIPA',
      bundleId: res.bundleId || 'com.imported.app',
      iconBase64: res.iconBase64 || null,
      pip: [],
      files: res.files || []
    };
    ensureIconFile(p);
    upsertProject(p);
    renderSavedProjects();
    openWorkspace(p);
    if (res.warnings && res.warnings.length) {
      showAlert('LiveContainer', res.warnings.map(w => `• ${w}`).join('<br><br>'));
    }
  } catch (e) {
    showAlert('Ошибка', 'Сбой разбора IPA: ' + e.message);
  }
}

function renderFiles() {
  if (!currentProject) return;
  document.getElementById('fileCount').innerText = currentProject.files.length + ' шт.';
  document.getElementById('fileList').innerHTML = currentProject.files.map((f, i) => {
    if (f.isIcon || f.path === 'icon/AppIcon.png') {
      return `
        <div class="row-item">
          <div class="row-left" onclick="document.getElementById('iconInput').click()">
            <div class="icon-box sm"><img src="${f.content}"></div>
            <div style="min-width:0">
              <div style="font-size:13px;font-weight:600">${f.path}</div>
              <div class="row-sub">Иконка приложения (нажми чтобы сменить)</div>
            </div>
          </div>
          <span class="tag icon-tag">ICON</span>
        </div>`;
    }
    return `
      <div class="row-item">
        <div class="row-left" onclick="jumpEdit(${i})">
          <span class="tag">${f.lang}</span>
          <span style="font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${f.path}</span>
        </div>
        <button type="button" class="btn-del" onclick="delFile(${i})">Удалить</button>
      </div>`;
  }).join('');
}

function jumpEdit(i) {
  const tabs = document.querySelectorAll('.tab');
  switchTab('editor', tabs[2]);
  document.getElementById('editorFileSelect').value = i;
  openFileInEditor();
}

function createFile() {
  const path = document.getElementById('newFilePath').value.trim().replace(/^\/+/, '');
  if (!path) return;
  currentProject.files.push({
    path,
    lang: document.getElementById('newFileLang').value,
    content: '// ' + path + '\n'
  });
  document.getElementById('newFilePath').value = '';
  renderFiles();
  updateEditorSelect();
  autoSave();
}

function delFile(i) {
  if (currentProject.files[i].path === 'index.html') return;
  currentProject.files.splice(i, 1);
  renderFiles();
  updateEditorSelect();
  autoSave();
}

function updateEditorSelect() {
  if (!currentProject) return;
  const sel = document.getElementById('editorFileSelect');
  const prev = sel.value;
  sel.innerHTML = currentProject.files.map((f, i) => {
    if (f.isIcon || f.path === 'icon/AppIcon.png') return '';
    return `<option value="${i}">${f.path}</option>`;
  }).join('');
  if (prev && currentProject.files[prev] && !currentProject.files[prev].isIcon) sel.value = prev;
  openFileInEditor();
}

function openFileInEditor() {
  const idx = document.getElementById('editorFileSelect').value;
  const f = currentProject && currentProject.files[idx];
  if (f && !f.isIcon) {
    document.getElementById('codeArea').value = f.content;
    document.getElementById('errPopup').style.display = 'none';
    checkErrors();
  }
}

function onCodeInput() { autoSave(); checkErrors(); }
function syncScroll() { document.getElementById('lineGutter').scrollTop = document.getElementById('codeArea').scrollTop; }

function checkErrors() {
  const lines = document.getElementById('codeArea').value.split('\n');
  lineErrors = {};
  const stack = [];
  const pairs = { '(': ')', '{': '}', '[': ']' };
  const close = { ')': '(', '}': '{', ']': '[' };

  lines.forEach((txt, idx) => {
    const ln = idx + 1;
    let inStr = null;
    for (let i = 0; i < txt.length; i++) {
      const ch = txt[i];
      if (ch === '\\') { i++; continue; }
      if (inStr) {
        if (ch === inStr) inStr = null;
        continue;
      }
      if (ch === '"' || ch === "'") { inStr = ch; continue; }
      if (pairs[ch]) stack.push({ ch, ln });
      else if (close[ch]) {
        const last = stack.pop();
        if (!last || last.ch !== close[ch]) lineErrors[ln] = `Строка ${ln}: Непарная скобка «${ch}»`;
      }
    }
  });
  stack.forEach(u => {
    if (!lineErrors[u.ln]) lineErrors[u.ln] = `Строка ${u.ln}: Незакрытая скобка «${u.ch}»`;
  });

  const cnt = Object.keys(lineErrors).length;
  document.getElementById('errBadge').innerText = cnt ? `Ошибок: ${cnt}` : '';
  document.getElementById('lineGutter').innerHTML = lines.map((_, i) => {
    const ln = i + 1;
    return lineErrors[ln]
      ? `<div class="l-num"><span class="err-dot" onclick="showErr(${ln})"></span>${ln}</div>`
      : `<div class="l-num">${ln}</div>`;
  }).join('');
  syncScroll();
}

function showErr(ln) {
  const p = document.getElementById('errPopup');
  p.style.display = 'block';
  p.innerHTML = `<b>Ошибка:</b> ${lineErrors[ln]}`;
}

function saveCurrentCode() {
  autoSave();
  const s = document.getElementById('saveStatus');
  s.style.display = 'block';
  s.innerText = 'Код применён';
  setTimeout(() => { s.style.display = 'none'; }, 1400);
}

function addPip() {
  const v = document.getElementById('pipInput').value.trim();
  if (!v || !currentProject) return;
  if (!currentProject.pip) currentProject.pip = [];
  if (!currentProject.pip.includes(v)) currentProject.pip.push(v);
  document.getElementById('pipInput').value = '';
  renderPip();
  autoSave();
}

function remPip(i) {
  currentProject.pip.splice(i, 1);
  renderPip();
  autoSave();
}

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

function renderLivePreview() {
  if (!currentProject) return;
  const f = document.getElementById('previewFrame');
  document.getElementById('previewConsole').innerHTML = 'Запуск...';
  f.srcdoc = '';

  const idxFile = currentProject.files.find(x => x.path === 'index.html') || currentProject.files[0];
  let html = idxFile ? idxFile.content : '';

  const iconFile = currentProject.files.find(x => x.path === 'icon/AppIcon.png');
  if (iconFile) {
    html = html.split('./icon/AppIcon.png').join(iconFile.content);
    html = html.split('icon/AppIcon.png').join(iconFile.content);
  }

  const hook = `<script>
    (function(){
      const oldLog = console.log;
      console.log = function(...a){
        oldLog.apply(console, a);
        parent.postMessage({type:'previewLog', level:'log', text: a.map(String).join(' ')}, '*');
      };
      window.onerror = function(m, u, l){
        parent.postMessage({type:'previewLog', level:'error', text: m + ' (строка ' + l + ')'}, '*');
      };
    })();
  <\/script>`;

  const css = currentProject.files.filter(x => x.path.endsWith('.css')).map(x => `<style>${x.content}</style>`).join('');
  const js = currentProject.files.filter(x => x.path.endsWith('.js')).map(x => `<script>${x.content}<\/script>`).join('');

  if (html.includes('<head>')) html = html.replace('<head>', '<head>' + hook);
  else html = hook + html;

  if (html.includes('</head>')) html = html.replace('</head>', css + '</head>');
  else html = css + html;

  if (html.includes('</body>')) html = html.replace('</body>', js + '</body>');
  else html = html + js;

  setTimeout(() => { f.srcdoc = html; }, 30);
}

function toggleFullscreen() {
  const card = document.getElementById('previewCard');
  const isFs = card.classList.toggle('preview-fullscreen');
  document.getElementById('fsBtn').innerText = isFs ? 'Свернуть' : 'На весь экран';
}

function exportToICloud() {
  if (!currentProject) return;
  if (window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.nativeBuilder) {
    window.webkit.messageHandlers.nativeBuilder.postMessage({
      action: 'exportProject',
      filename: currentProject.appName + '.ipaproj',
      data: JSON.stringify(currentProject)
    });
  } else {
    const blob = new Blob([JSON.stringify(currentProject)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = currentProject.appName + '.ipaproj';
    a.click();
  }
}

function importProjectFromICloud(e) {
  const f = e.target.files[0];
  if (!f) return;
  const r = new FileReader();
  r.onload = ev => {
    try {
      const p = JSON.parse(ev.target.result);
      ensureIconFile(p);
      upsertProject(p);
      renderSavedProjects();
      openWorkspace(p);
    } catch (err) {
      showAlert('Ошибка', 'Не удалось прочитать файл проекта.');
    }
  };
  r.readAsText(f);
  e.target.value = '';
}

function buildOfflineIPA() {
  if (!currentProject) return;
  ensureIconFile(currentProject);
  const btn = document.getElementById('buildBtn');
  const out = document.getElementById('buildOutput');
  const files = [...currentProject.files];
  if (currentProject.pip && currentProject.pip.length) {
    files.push({ path: 'requirements.txt', lang: 'txt', content: currentProject.pip.join('\n') });
  }
  btn.innerText = 'Сборка...';
  out.style.display = 'block';
  out.innerText = 'Упаковываем файлы и icon/AppIcon.png в .ipa...';

  if (window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.nativeBuilder) {
    window.webkit.messageHandlers.nativeBuilder.postMessage({
      action: 'buildIPA',
      appName: currentProject.appName,
      bundleId: currentProject.bundleId,
      files: files,
      iconBase64: currentProject.iconBase64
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
