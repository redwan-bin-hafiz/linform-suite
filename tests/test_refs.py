import sys, os, json, tempfile
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform as L
from PySide6.QtCore import QUrl, QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
# ---------- Python side
print("to_reference:", [L.to_reference(x, ["nickname"]) for x in ["username", "Email", "first name", "nickname", "Narail", "{city}", "Postal code", ""]])
v = L.Vault(); v.load_plain(); w = L.MainWindow(v); w.show()
t = w.panel.table; row = [t.item(r, 0).text() for r in range(t.rowCount())].index("nickname")
t.item(row, 1).setText("username");      print("table cell 'username' ->", t.item(row, 1).text())
t.item(row, 1).setText("Vietnam");       print("table cell 'Vietnam'  ->", t.item(row, 1).text())
row2 = [t.item(r, 0).text() for r in range(t.rowCount())].index("keyword")
t.item(row2, 1).setText("nickname");     print("table cell 'nickname' on 'keyword' row ->", t.item(row2, 1).text())
t.item(row, 1).setText("nickname");      print("self-reference on 'nickname' row stays literal ->", t.item(row, 1).text())
d = L.ScanDialog([{"label": "Pet", "name": "pet", "type": "text", "options": [], "alias": "Pet"}, {"label": "Country", "name": "c", "type": "select", "options": ["Username"], "alias": "Country"}], "x.com", None, [])
d.t.item(0, 0).setCheckState(L.Qt.CheckState.Checked); d.t.item(0, 3).setText("username")
d.t.item(1, 0).setCheckState(L.Qt.CheckState.Checked); d.t.item(1, 3).setText("Username")
print("scan dialog entries:", [(e["label"], e["value"]) for e in d.entries()], "(select keeps its literal option text)")
# ---------- toolbar in a real page (stubbed extension API)
profile = {"name": "Redwan", "fields": {"username": "sunwin18app", "email": "red@x.com", "password": "S3cret!", "firstName": "Sun", "lastName": "Win"},
           "custom": [{"label": "nickname", "value": "{username}", "alt": "", "site": ""}, {"label": "city", "value": "{firstName} {lastName}", "alt": "", "site": ""}]}
stub = "window.__LINFORM_TEST=true; window.__msgs=[]; window.__store={}; window.__ls=[]; const PROFILE=%s;\n" % json.dumps(profile) + """
window.chrome={runtime:{ onMessage:{addListener(f){(window.__mh=window.__mh||[]).push(f)}}, lastError:null,id:'x',sendMessage:(m,cb)=>{window.__msgs.push(m.linform); const c=m.linform.cmd;
 setTimeout(()=>cb(c==='status'?{ok:true,locked:false}:c==='list'?{ok:true,current:'1',profiles:[{id:'1',name:'Redwan'}]}:c==='get'?{ok:true,profile:PROFILE}:{ok:true}),5)}},
 storage:{local:{get:(k,cb)=>cb({}),set:(o,cb)=>cb&&cb()},onChanged:{addListener(){}}}};"""
test = r"""
(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms)); const out = {};
  const host = [...document.querySelectorAll('*')].find(e => /^(LF|LINFORM|X)-/i.test(e.tagName)), R = host.shadowRoot, $ = id => R.getElementById(id);
  await sleep(300);
  // 1) fill uses references: nickname -> {username}; "pet" field is unknown so it stays empty
  $('fill').click(); await sleep(150);
  out.filled = Object.fromEntries([...document.querySelectorAll('input')].filter(e => e.value && e.type !== 'checkbox' && e.type !== 'radio').map(e => [e.name, e.value]));
  // 2) Scan panel: type "username" for the unknown field, see preview, save
  document.querySelector('[name=mystery_q]').value = '';
  $('scan').click(); await sleep(150);
  const rows = [...R.querySelectorAll('#panel .row')];
  const row = rows.find(r => /pet/i.test(r.querySelector('.t').textContent)); out.scanRows = rows.length;
  const inputs = row.querySelectorAll('input[type=text]'), val = inputs[1];
  row.querySelector('input[type=checkbox]').checked = true;
  val.value = 'user'; val.dispatchEvent(new Event('input')); out.previewWhileTyping_user = row.querySelector('.pv').textContent;
  val.value = 'username'; val.dispatchEvent(new Event('input')); out.preview_username = row.querySelector('.pv').textContent;
  val.value = 'password'; val.dispatchEvent(new Event('input')); out.preview_password = row.querySelector('.pv').textContent;
  val.value = 'First name'; val.dispatchEvent(new Event('input')); out.preview_firstname = row.querySelector('.pv').textContent;
  val.value = 'username'; val.dispatchEvent(new Event('input'));
  out.suggestions = [...R.querySelectorAll('#lfrefs option')].map(o => o.value).slice(0, 6);
  [...R.querySelectorAll('#panel button')].find(b => b.textContent === 'Save selected').click(); await sleep(150);
  out.saved = window.__msgs.filter(m => m.cmd === 'add_custom').map(m => ({ label: m.label, value: m.value, site: m.site }));
  // 3) toolbar search shows the resolved value (nickname -> sunwin18app, city -> Sun Win) and masks the password
  $('q').value = ''; $('q').dispatchEvent(new Event('input')); await sleep(150);
  out.search = [...R.querySelectorAll('#panel .item')].map(e => e.textContent);
  window.__out = JSON.stringify(out); window.__done = true;
})();
"""
loop = QEventLoop(); view = w.browser.view(); view.resize(1000, 800)
view.loadFinished.connect(lambda ok: loop.quit()); view.load(QUrl("file:///tmp/forum2.html")); loop.exec()
page = view.page()
page.runJavaScript(stub); page.runJavaScript(open("/home/claude/linform-suite/extension/fill.js").read()); page.runJavaScript(open("/home/claude/linform-suite/extension/content.js").read())
QTimer.singleShot(1500, lambda: page.runJavaScript(test))
def poll(): page.runJavaScript("window.__done ? window.__out : null", 0, lambda r: finish(r) if r else None)
def finish(r):
    tm.stop()
    for k, x in json.loads(r).items(): print(f"{k}: {x}")
    app.quit()
tm = QTimer(); tm.timeout.connect(poll); QTimer.singleShot(2500, lambda: tm.start(300)); QTimer.singleShot(30000, lambda: (print("TIMEOUT"), app.quit()))
app.exec()

