import sys, os, json, tempfile
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp); os.environ["LINFORM_BROWSER"] = "1"
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform
from PySide6.QtCore import QUrl, QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv); v = linform.Vault(); v.load_plain(); w = linform.MainWindow(v); w.show(); view = w.browser.view(); view.resize(1100, 800)
open("/tmp/st_case.html", "w").write("""<html><body><form>
<label for=u>Username *</label><input id=u name=reg_user><label for=e>Email *</label><input id=e name=reg_email>
<div class="tagify" id=wrap><label for=s>SERVICES</label><input id=s placeholder="e.g. Dental cleaning"></div></form></body></html>""")
profile = {"name": "R", "fields": {"username": "Vipwinpgcom", "email": "bank@example.com"}, "custom": []}
stub = "window.__LINFORM_TEST=true; window.__msgs=[]; const PROFILE=%s;\n" % json.dumps(profile) + """
const same = (x, m) => (x.label||'').toLowerCase() === (m.label||'').toLowerCase() && (x.site||'') === (m.site||'');
window.chrome={runtime:{onMessage:{addListener(f){(window.__mh=window.__mh||[]).push(f)}},lastError:null,id:'x',sendMessage:(m,cb)=>{ const q=m.linform||{}, c=q.cmd; window.__msgs.push(q);
 if (c==='add_custom') { PROFILE.custom = PROFILE.custom.filter(x=>!same(x,q)); PROFILE.custom.push({label:q.label,value:q.value,alt:q.alt||'',site:q.site||''}); }
 if (c==='remove_custom') PROFILE.custom = PROFILE.custom.filter(x=>!same(x,q));
 setTimeout(()=>cb&&cb(c==='status'?{ok:true,locked:false}:c==='list'?{ok:true,current:'1',profiles:[{id:'1',name:'R'}]}:c==='get'?{ok:true,profile:PROFILE}:{ok:true}),5)}},
 storage:{local:{get:(k,cb)=>cb({}),set:(o,cb)=>cb&&cb()},onChanged:{addListener(){}}}};"""
test = r"""
(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms)); const out = {};
  const host = [...document.querySelectorAll('*')].find(e => /^(LF|LINFORM|X)-/i.test(e.tagName)), R = host.shadowRoot, $ = id => R.getElementById(id);
  const btn = (txt, scope = R) => [...scope.querySelectorAll('button')].find(b => b.textContent.trim() === txt || b.textContent.trim().startsWith(txt));
  const adds = () => window.__msgs.filter(m => m.cmd === 'add_custom'), rems = () => window.__msgs.filter(m => m.cmd === 'remove_custom');
  await sleep(300);
  // 1) Skip… then click the Services box (inside a tag-chips wrapper)
  $('skip').click(); await sleep(100); out.prompt = $('st').textContent;
  const s = document.getElementById('s'); s.dispatchEvent(new MouseEvent('mouseover', { bubbles: true })); out.outline = s.style.outline;
  s.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true })); await sleep(300);
  out.added = adds().map(m => ({ label: m.label, value: m.value, site: m.site })); out.statusAfterPick = $('st').textContent; out.outlineCleared = s.style.outline === '';
  // 2) Esc cancels the picker
  $('skip').click(); await sleep(50); document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); await sleep(50); out.cancelled = $('st').textContent; out.addsAfterEsc = adds().length;
  // 3) Why? shows the rule with an Undo button, Undo removes it, then Skip is offered again
  $('why').click(); await sleep(300);
  const row = [...R.querySelectorAll('#panel .wy')].find(r => r.textContent.includes('SERVICES')); out.whyRow = row && row.children[1].textContent; out.hasUndo = !!(row && btn('Undo', row));
  btn('Undo', row).click(); await sleep(400);
  out.removed = rems().map(m => ({ label: m.label, site: m.site }));
  const row2 = [...R.querySelectorAll('#panel .wy')].find(r => r.textContent.includes('Username')); out.skipOffered = !!(row2 && btn('Skip', row2));
  // 4) "Skip" button in the panel for Username, then the whole-site switch
  btn('Skip', row2).click(); await sleep(400); out.addedFromPanel = adds().slice(-1).map(m => ({ label: m.label, value: m.value }));
  btn("Don't fill anything on").click(); await sleep(400); out.siteRule = adds().slice(-1).map(m => ({ label: m.label, value: m.value }));
  $('fill').click(); await sleep(300); out.fillMsg = $('st').textContent; out.valuesWhenOff = [document.getElementById('u').value, document.getElementById('e').value];
  $('why').click(); await sleep(300); out.turnOnButton = !!btn('Turn LinForm back on'); btn('Turn LinForm back on').click(); await sleep(400);
  out.siteRuleRemoved = rems().slice(-1).map(m => m.label);
  $('fill').click(); await sleep(1200); out.valuesAfterOn = [document.getElementById('u').value, document.getElementById('e').value];   // Username still skipped, Email fills
  window.__out = JSON.stringify(out); window.__done = true;
})();
"""
loop = QEventLoop(); view.loadFinished.connect(lambda ok: loop.quit()); view.load(QUrl("file:///tmp/st_case.html")); loop.exec()
page = view.page(); page.runJavaScript(stub); page.runJavaScript(open("/home/claude/linform-suite/extension/fill.js").read()); page.runJavaScript(open("/home/claude/linform-suite/extension/content.js").read())
QTimer.singleShot(1500, lambda: page.runJavaScript(test))
def poll(): page.runJavaScript("window.__done ? window.__out : null", 0, lambda r: fin(r) if r else None)
def fin(r):
    tm.stop(); d = json.loads(r); bad = []
    def t(msg, good, info=""):
        print(("PASS " if good else "FAIL ") + msg + (f"   [{info}]" if info and not good else "")); (bad.append(msg) if not good else None)
    t("Skip… asks you to click a field", "Click the field" in d["prompt"], d["prompt"])
    t("hovering marks the field", d["outline"] != "", d["outline"])
    t("clicking a field inside a tag-chips box saves a {skip} rule for that site", d["added"] == [{"label": "SERVICES", "value": "{skip}", "site": "local-file"}], d["added"])
    t("confirmation + outline removed", "never fill" in d["statusAfterPick"] and d["outlineCleared"], d["statusAfterPick"])
    t("Esc cancels without saving anything", d["cancelled"] == "Cancelled." and d["addsAfterEsc"] == 1, d["cancelled"])
    t("Why? explains the rule and offers Undo", d["hasUndo"] and "told LinForm" in (d["whyRow"] or ""), d["whyRow"])
    t("Undo removes the rule", d["removed"] == [{"label": "SERVICES", "site": "local-file"}], d["removed"])
    t("fields without a rule offer Skip", d["skipOffered"])
    t("Skip button in Why? saves a rule", d["addedFromPanel"] == [{"label": "Username", "value": "{skip}"}], d["addedFromPanel"])
    t("'Don't fill anything on this site' saves a * rule", d["siteRule"] == [{"label": "*", "value": "{skip}"}], d["siteRule"])
    t("Fill does nothing while the site is switched off", d["valuesWhenOff"] == ["", ""] and "switched off" in d["fillMsg"], d["fillMsg"])
    t("'Turn LinForm back on' removes the * rule", d["turnOnButton"] and d["siteRuleRemoved"] == ["*"])
    t("after turning on: Email fills, Username stays skipped", d["valuesAfterOn"] == ["", "bank@example.com"], d["valuesAfterOn"])
    print("ALL SKIP TOOLBAR TESTS PASSED" if not bad else "FAILED: " + "; ".join(bad)); app.quit()
tm = QTimer(); tm.timeout.connect(poll); QTimer.singleShot(2500, lambda: tm.start(300)); QTimer.singleShot(40000, lambda: (print("TIMEOUT"), app.quit()))
app.exec()

