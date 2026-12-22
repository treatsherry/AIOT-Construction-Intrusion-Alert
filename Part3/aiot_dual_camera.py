from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import argparse
import ipaddress
import json
from urllib.error import URLError
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler

PAGE = r"""<!doctype html><html lang="zh-Hant"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>人行道吊掛警戒｜雙視角</title>
<style>
:root{color-scheme:dark;font:16px system-ui;background:#15191d;color:#eef2f4}
*{box-sizing:border-box}body{max-width:1280px;margin:auto;padding:22px}
h1{font-size:clamp(23px,4vw,32px);margin:0 0 12px}h2{font-size:18px}
header,.card,details{border:1px solid #45505a;background:#22282e;padding:16px;border-radius:8px}
#alarm{font-size:22px;padding:12px;border-left:5px solid #a2abb3;background:#2d363e}
#alarm[data-level=warning]{border-color:#ff737f}#alarm[data-level=near]{border-color:#ffcb69}#alarm[data-level=safe]{border-color:#77dbab}
.views{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:14px 0}
.frame{aspect-ratio:16/9;background:#10171d;position:relative;display:grid;place-items:center}
.frame img{position:absolute;width:100%;height:100%;object-fit:contain}.frame img[hidden]{display:none}
button,input,a{font:inherit}button{padding:8px 12px;cursor:pointer}a{color:#b3defa}
small{color:#c5ccd2}output{font-weight:bold}details{margin-top:12px}form{margin-top:14px}
.links{display:flex;gap:18px;flex-wrap:wrap;margin-top:12px}
@media(max-width:760px){.views{grid-template-columns:1fr}}

#alarm{font-weight:800;font-size:clamp(24px,3.4vw,42px);padding:16px 20px;border-radius:8px}
#alarm[data-level=warning]{background:#761e27;color:#fff}
#alarm[data-level=near]{background:#ffca66;color:#261900;border-color:#ff9e24}
#alarm[data-level=distance]{background:#3d2d15;color:#ffe2a3;border-color:#ffca66}
#criteria{display:flex;gap:12px;flex-wrap:wrap}
.condition{background:#343e48;padding:8px 12px;border-radius:6px}
.condition[data-met=true]{background:#1f4939;color:#baf4d7}
#distance{font-size:clamp(24px,4vw,42px);margin-left:10px}
</style>
<body><header><h1>人行道吊掛警戒</h1>
<p id="alarm" data-level="offline" aria-live="polite">等待開發板資料</p>
<button id="voice" type="button" aria-pressed="false">啟用語音警報</button>
</header>
<main class="views">
<section class="card"><h2>A 板 · 正面接近監測</h2>
<div class="frame"><span id="empty-a">等待正面影像</span><img id="img-a" alt="正面即時影像" hidden></div>
<p id="status-a">等待設備</p><p id="criteria"><span id="person-check" class="condition">人物：等待辨識</span><span id="distance-check" class="condition">距離：等待讀值</span></p><p>實際偵測距離 <strong id="distance">尚無讀值</strong></p>
</section>
<section class="card"><h2>B 板 · 側面跨線監測</h2>
<div class="frame"><span id="empty-b">等待側面影像</span><img id="img-b" alt="側面即時影像" hidden></div>
<p id="status-b">等待設備</p><p id="event-count">入侵次數 —</p>
<nav class="links"><a id="board-b" hidden target="_blank" rel="noopener">查看 B 板事件照片</a>
<a href="/api/b/history.csv" download="board-b-events.csv" id="csv" hidden>匯出 B 板事件 CSV</a></nav>
</section></main>
<details><summary>警戒距離設定</summary>
<form id="settings"><label for="threshold">電腦端警戒距離（cm）</label>
<input id="threshold" type="number" min="2" max="400" step="1" value="50" required>
<button type="submit">儲存並套用</button> <output id="saved">生效：50 cm</output></form>
<p><small>門檻只套用於 A 板的接近提示，需有有效距離讀值。</small></p></details>
<script>
const $ = id => document.getElementById(id);
const speech = window.speechSynthesis;
let voiceOn = false;
let alarmAudio;
let siren;
function stopSiren() {
  if (!siren) return;
  for (const oscillator of [siren.tone, siren.sweep]) oscillator.stop();
  for (const node of Object.values(siren)) node.disconnect();
  siren = null;
}
function startSiren(level) {
  stopSiren();
  if (!voiceOn || !alarmAudio || alarmAudio.state !== 'running' || !voiceText[level]) return;
  const urgent = level === 'warning';
  const tone = alarmAudio.createOscillator();
  const sweep = alarmAudio.createOscillator();
  const depth = alarmAudio.createGain();
  const volume = alarmAudio.createGain();
  tone.type = 'triangle';
  tone.frequency.value = urgent ? 1040 : 800;
  sweep.type = 'triangle';
  sweep.frequency.value = urgent ? 5 : 2.5;
  depth.gain.value = urgent ? 310 : 165;
  volume.gain.value = urgent ? 0.26 : 0.17;
  sweep.connect(depth).connect(tone.frequency);
  tone.connect(volume).connect(alarmAudio.destination);
  tone.start();
  sweep.start();
  siren = {tone, sweep, depth, volume};
}
function cancelVoice() {
  if (speech) speech.cancel();
}
let currentLevel = 'offline';
let threshold = 50;
try {
  const stored = Number(localStorage.getItem('aiot.threshold'));
  if (Number.isInteger(stored) && stored >= 2 && stored <= 400) threshold = stored;
} catch {}
function showThreshold() {
  $('threshold').value = threshold;
  $('saved').textContent = '生效：' + threshold + ' cm';
}
showThreshold();
$('settings').onsubmit = event => {
  event.preventDefault();
  threshold = $('threshold').valueAsNumber;
  try { localStorage.setItem('aiot.threshold', String(threshold)); } catch {}
  showThreshold();
  render();
};
const voiceText = {
  warning: '你已在警戒區，請快速離開。',
  near: '前方有危險，請勿進入。'
};
function speak(message) {
  if (!voiceOn || !speech || !message) return;
  cancelVoice();
  const utterance = new SpeechSynthesisUtterance(message);
  utterance.lang = 'zh-TW';
  utterance.volume = 1;
  speech.speak(utterance);
}
$('voice').onclick = async () => {
  voiceOn = !voiceOn;
  $('voice').setAttribute('aria-pressed', voiceOn);
  $('voice').textContent = voiceOn ? '關閉語音警報' : '啟用語音警報';
  if (voiceOn) {
    try {
      const Audio = window.AudioContext || window.webkitAudioContext;
      if (Audio) {
        alarmAudio ??= new Audio();
        await alarmAudio.resume();
      }
    } catch {}
  }
  startSiren(currentLevel);
  if (voiceOn) speak(voiceText[currentLevel] || '語音警報已啟用');
  else cancelVoice();
};
window.addEventListener('pagehide', () => { stopSiren(); cancelVoice(); });

const boards = { a: {}, b: {} };
async function request(path) {
  const response = await fetch(path, {cache: 'no-store', signal: AbortSignal.timeout(5000)});
  if (!response.ok) throw new Error('無法取得資料');
  return response;
}
function valid(board) {
  return Boolean(board.data && Date.now() - board.statusAt < 4000 &&
    ['SAFE', 'WARNING'].includes(board.data.state) && !(board.data.frame_age_ms > 3000));
}
function render() {
  const a = boards.a, b = boards.b;
  const distance = a.data?.distance_cm;
  const hasDistance = valid(a) && a.data.distance_valid !== false &&
    typeof distance === 'number' && Number.isFinite(distance) && distance >= 2 && distance <= 400;
  $('distance').textContent = hasDistance ? distance.toFixed(1) + ' cm' : '尚無有效讀值';
  $('event-count').textContent = '入侵次數 ' + (valid(b) ? b.data.events ?? '—' : '—');
  const warning = valid(b) && b.data.state === 'WARNING';
  const hasPerson = valid(a) && a.data.persons > 0;
  const withinDistance = hasDistance && distance < threshold;
  const near = hasPerson && withinDistance;
  $('person-check').dataset.met = hasPerson;
  $('person-check').textContent = !valid(a) ? '人物：等待辨識' :
    hasPerson ? '人物：偵測到 ' + a.data.persons + ' 人' : '人物：尚未辨識到';
  $('distance-check').dataset.met = withinDistance;
  $('distance-check').textContent = !hasDistance ? '距離：尚無有效讀值' :
    distance.toFixed(1) + (withinDistance ? ' < ' : ' ≥ ') + threshold + ' cm';
  const camerasReady = [a, b].every(board => valid(board) && Date.now() - board.imageAt < 4000);
  const level = warning ? 'warning' : near ? 'near' : withinDistance ? 'distance' : camerasReady && hasDistance ? 'safe' : 'offline';
  const title = voiceText[level] || (level === 'distance' ? '距離已達門檻 · 等待人物辨識' : level === 'safe' ? '監測中 · 未觸發警示' :
    !camerasReady ? '部分監測未就緒' : '側面監測中 · 接近測距未就緒');
  $('alarm').dataset.level = level;
  $('alarm').textContent = title;
  if (level !== currentLevel) {
    const previousLevel = currentLevel;
    currentLevel = level;
    startSiren(level);
    if (voiceText[level]) speak(voiceText[level]);
    else if (voiceText[previousLevel]) cancelVoice();
  }
  for (const key of ['a', 'b']) {
    const board = boards[key], image = $('img-' + key);
    const hasImage = Date.now() - board.imageAt < 4000;
    image.hidden = !hasImage;
    $('empty-' + key).hidden = hasImage;
    $('status-' + key).textContent = !board.enabled ? '尚未設定板址' :
      !valid(board) ? '狀態未更新' : !hasImage ? '已連線 · 影像未更新' :
      key === 'a' ? '已連線 · 畫面辨識人數 ' + (board.data.persons ?? '—') :
      '已連線 · 區內人數 ' + (board.data.inside_persons ?? '—');
  }
}
async function loadStatus(key, board) {
  try {
    board.data = await (await request('/api/' + key + '/status.json')).json();
    board.statusAt = Date.now();
  } catch {}
}
async function loadImage(key, board) {
  try {
    const blob = await (await request('/api/' + key + '/snapshot.jpg')).blob();
    // Decode before replacing the last usable frame.
    const url = URL.createObjectURL(blob);
    const probe = new Image();
    probe.src = url;
    try { await probe.decode(); } catch (error) { URL.revokeObjectURL(url); throw error; }
    $('img-' + key).src = url;
    if (board.url) URL.revokeObjectURL(board.url);
    board.url = url;
    board.imageAt = Date.now();
  } catch {}
}
async function poll(key, board) {
  if (!board.enabled) return;
  try { await Promise.all([loadStatus(key, board), loadImage(key, board)]); }
  finally {
    render();
    setTimeout(() => poll(key, board), 900);
  }
}
async function start() {
  try {
    const config = await (await request('/config.json')).json();
    boards.a.enabled = Boolean(config.a);
    boards.b.enabled = Boolean(config.b);
    if (config.b) {
      $('board-b').href = config.b;
      $('board-b').hidden = false;
      $('csv').hidden = false;
    }
    for (const [key, board] of Object.entries(boards)) poll(key, board);
    setInterval(render, 500);
    render();
  } catch {
    $('alarm').textContent = '無法讀取電腦端設定';
  }
}
start();
</script></body></html>"""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = build_opener(ProxyHandler({}), NoRedirect())
ENDPOINTS = {
    'snapshot.jpg': 'image/jpeg',
    'status.json': 'application/json',
    'history.csv': 'text/csv; charset=utf-8',
}


def private_board_ip(value):
    try:
        address = ipaddress.IPv4Address(value)
    except ipaddress.AddressValueError as error:
        raise argparse.ArgumentTypeError('Enter a board IPv4 address without http://') from error
    if not any(address in ipaddress.IPv4Network(prefix) for prefix in
               ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')):
        raise argparse.ArgumentTypeError('Use a local-network board IPv4 address')
    return f'http://{address}'


class PreviewHandler(BaseHTTPRequestHandler):
    def send_content(self, kind, payload):
        self.send_response(200)
        self.send_header('Content-Type', kind)
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == '/':
            self.send_content('text/html; charset=utf-8', PAGE.encode('utf-8'))
            return
        if self.path == '/config.json':
            self.send_content('application/json', json.dumps(self.server.boards).encode())
            return
        parts = self.path.split('/')
        if len(parts) != 4 or parts[1] != 'api' or parts[2] not in self.server.boards:
            self.send_error(404)
            return
        board, endpoint = self.server.boards[parts[2]], parts[3]
        if not board or endpoint not in ENDPOINTS:
            self.send_error(404)
            return
        max_bytes = 2 * 1024 * 1024
        try:
            with OPENER.open(f'{board}/{endpoint}', timeout=3) as response:
                data = response.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise ValueError('Board response too large')
            if endpoint == 'snapshot.jpg' and not data.startswith(b'\xff\xd8'):
                raise ValueError('Board did not return a JPEG')
        except (URLError, OSError, ValueError):
            self.send_error(502, 'Board unavailable')
            return
        self.send_content(ENDPOINTS[endpoint], data)

    def log_message(self, format, *args):
        # Continuous camera polling would otherwise fill the console.
        pass


def main():
    parser = argparse.ArgumentParser(description='Ameba dual-camera dashboard')
    parser.add_argument('--a', type=private_board_ip, help='Front board IP')
    parser.add_argument('--b', type=private_board_ip, help='Side board IP')
    parser.add_argument('--port', type=int, default=8783)
    options = parser.parse_args()
    if options.a and options.a == options.b:
        parser.error('A and B must be different devices.')
    with ThreadingHTTPServer(('127.0.0.1', options.port), PreviewHandler) as server:
        server.boards = {'a': options.a, 'b': options.b}
        print(f'Open http://127.0.0.1:{options.port}/ (Ctrl+C to stop)', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()

