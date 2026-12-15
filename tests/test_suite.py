import sys, os, json, tempfile, threading, subprocess, struct
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform
from PySide6.QtCore import QUrl, QTimer, QEventLoop
from PySide6.QtWidgets import QApplication, QMessageBox
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
app = QApplication(sys.argv)
v = linform.Vault(); v.load_plain()
v.profiles=[{"id":"1","name":"Forum me","fields":{"email":"red@x.com","username":"redwan","fullName":"Red Wan","firstName":"Red","lastName":"Wan","website":"https://jk.com"},
 "custom":[{"label":"location","value":"Narail, Bangladesh","site":""},
           {"label":"programming language","value":"Python","site":""},
           {"label":"occupation","value":"SEO freelancer","site":""},
           {"label":"skype, discord","value":"redwan#1","site":""},
           {"label":"gender","value":"Male","site":""},
           {"label":"forum rules, terms","value":"yes","site":""},
           {"label":"newsletter","value":"no","site":""},
           {"label":"username","value":"special_name","site":"forum.test"}]}]
w = linform.MainWindow(v); w.show(); w.panel.cur_id="1"; w.panel.refresh()
assert w.bridge.ok, "bridge"
view = w.browser.view()
def after_load(cb):
    loop=QEventLoop(); view.loadFinished.connect(lambda ok: loop.quit()); cb(); loop.exec()
after_load(lambda: view.load(QUrl("file:///tmp/forum.html")))
# --- fill (host '' so site-scoped entry shouldn't apply)
w.fill_page()
def dump(next_):
    view.page().runJavaScript("JSON.stringify([...document.querySelectorAll('input,select')].map(e=>[e.name,e.type=='checkbox'||e.type=='radio'?e.checked+':'+e.value:e.value]))", 0, next_)
res = {}
def step2(r):
    res['fill']=json.loads(r)
    for k,x in res['fill']: print(f"  {k:22} {x}")
    print("status:", w.statusBar().currentMessage())
    # scan: what remains unhandled?
    view.page().runJavaScript(linform.build_js(v.profiles[0]["fields"], v.profiles[0]["custom"], "", "scan"), 0, step3)
def step3(rows):
    print("scan leftovers:", [(r['label'], r['type']) for r in json.loads(rows)]); 
    # bridge via the real native host (subprocess in a thread)
    out = {}
    def worker():
        def call(msg):
            p = subprocess.run([sys.executable, "/home/claude/linform-suite/app/linform_host.py", "chrome-extension://abc/"],
                input=struct.pack("=I", len(json.dumps(msg)))+json.dumps(msg).encode(), capture_output=True, env=os.environ)
            n = struct.unpack("=I", p.stdout[:4])[0]; return json.loads(p.stdout[4:4+n])
        out['status']=call({"cmd":"status"}); out['list']=call({"cmd":"list"})
        out['get']=call({"cmd":"get","id":"1"})
        out['add']=call({"cmd":"add_custom","id":"1","label":"pet","value":"Tom","site":"forum.test"})
        out['get2']=call({"cmd":"get","id":"1"}); out['bad']=call({"cmd":"get","id":"nope"})
        out['done']=True
    t=threading.Thread(target=worker); t.start()
    poll=QTimer(); 
    def chk():
        if out.get('done'):
            poll.stop(); t.join()
            print("bridge status:", out['status']); print("list:", out['list'])
            print("get fields keys:", sorted(out['get']['profile']['fields'])[:3], "custom n =", len(out['get']['profile']['custom']))
            print("add:", out['add'], "-> custom n after =", len(out['get2']['profile']['custom']), "| bad id:", out['bad'])
            print("approved.json:", open(os.path.join(tmp,'linform','approved.json')).read())
            # site-scoped override test
            after_load(lambda: view.load(QUrl("file:///tmp/forum.html")))
            view.page().runJavaScript(linform.build_js(out['get2']['profile']['fields'], out['get2']['profile']['custom'], "forum.test", "fill"), 0,
              lambda n: dump(lambda r: (print("on forum.test: filled", int(n), [x for x in json.loads(r) if x[0] in ('reg_u','mystery_q')]), app.quit())))
    poll.timeout.connect(chk); poll.start(100)
dump(step2)
app.exec()

