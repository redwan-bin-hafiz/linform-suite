import sys, os, json, tempfile
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform
from PySide6.QtCore import QUrl, QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv); v = linform.Vault(); v.load_plain()
w = linform.MainWindow(v); w.show(); view = w.browser.view(); view.resize(1000, 700)
loop = QEventLoop(); view.loadFinished.connect(lambda ok: loop.quit()); view.load(QUrl("file:///tmp/plain.html")); loop.exec()
fill_js = open("/home/claude/linform-suite/extension/fill.js").read()
content_js = open("/home/claude/linform-suite/extension/content.js").read()
stub = """
window.__LINFORM_TEST = true; window.__msgs = [];
const PROFILE = {name:'Forum me', fields:{email:'red@x.com', username:'redwan', password:'S3cret!', fullName:'Red Wan'},
  custom:[{label:'location', value:'Narail', site:''},{label:'gender', value:'Male', site:''},{label:'forum rules', value:'yes', site:''}]};
window.chrome = { runtime:{ onMessage:{addListener(f){(window.__mh=window.__mh||[]).push(f)}}, lastError:null, id:'x', sendMessage:(m,cb)=>{ window.__msgs.push(m.linform); const c=m.linform.cmd;
  setTimeout(()=>cb(c==='status'?{ok:true,locked:false}:c==='list'?{ok:true,current:'1',profiles:[{id:'1',name:'Forum me'},{id:'2',name:'Other'}]}
   :c==='get'?{ok:true,profile:PROFILE}:{ok:true}),5)}},
  storage:{ local:{ get:(k,cb)=>{ const ks=Array.isArray(k)?k:[k]; const o={}; ks.forEach(x=>{ if(x in window.__store) o[x]=window.__store[x]; }); cb(o); },
      set:(o,cb)=>{ const ch={}; for(const k in o){ ch[k]={newValue:o[k]}; window.__store[k]=o[k]; } window.__ls.forEach(f=>f(ch)); cb&&cb(); } },
    onChanged:{ addListener:f=>window.__ls.push(f) } } };
window.__store = {}; window.__ls = [];
"""
test = r"""
(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms)); const out = {};
  let host = ([...document.querySelectorAll('*')].find(e=>/^(LF|LINFORM|X)-/i.test(e.tagName))); out.mountedOnPlainPage = !!host;
  let R = host.shadowRoot, $ = id => R.getElementById(id);
  await sleep(200); out.dotAfterStatusPing = $('dot').className;
  out.nativeCallsOnLoad = window.__msgs.map(m => m.cmd);                       // only 'status' expected (lazy connect)
  $('prof').dispatchEvent(new MouseEvent('mousedown')); await sleep(200);      // first interaction -> list
  out.profiles = [...$('prof').options].map(o => o.text); out.cmds = window.__msgs.map(m => m.cmd);
  // switch OFF -> bar vanishes, toast appears, setting stored
  $('sw').checked = false; $('sw').dispatchEvent(new Event('change')); await sleep(150);
  out.afterSwitchOff = !!([...document.querySelectorAll('*')].find(e=>/^(LF|LINFORM|X)-/i.test(e.tagName))); out.barOnStored = window.__store.barOn;
  out.paddingRestored = JSON.stringify(document.documentElement.style.paddingBottom);
  out.toastShown = [...document.querySelectorAll('*')].some(e => /^LFT-/i.test(e.tagName));
  // turned on again (popup switch / Alt+Shift+L write barOn=true) -> bar returns in this tab
  window.chrome.storage.local.set({ barOn: true }); await sleep(150);
  out.afterSwitchOn = !!([...document.querySelectorAll('*')].find(e=>/^(LF|LINFORM|X)-/i.test(e.tagName)));
  out.dropdownFromCache = (() => { const r = ([...document.querySelectorAll('*')].find(e=>/^(LF|LINFORM|X)-/i.test(e.tagName))).shadowRoot; return [...r.getElementById('prof').options].map(o => o.text); })();
  window.__out = JSON.stringify(out); window.__done = true;
})();
"""
page = view.page()
page.runJavaScript(stub); page.runJavaScript(fill_js); page.runJavaScript(content_js)
def start(): page.runJavaScript(test)
QTimer.singleShot(1500, start)
def poll():
    page.runJavaScript("window.__done ? window.__out : null", 0, lambda r: finish(r) if r else None)
def finish(r):
    t.stop(); 
    for k, val in json.loads(r).items(): print(f"{k}: {val}")
    app.quit()
t = QTimer(); t.timeout.connect(poll); QTimer.singleShot(2500, lambda: t.start(300))
QTimer.singleShot(25000, lambda: (print("TIMEOUT"), app.quit()))
app.exec()

