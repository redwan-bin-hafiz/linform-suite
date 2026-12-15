import sys, os, json, tempfile, time
from pathlib import Path
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp + "/conf", XDG_DATA_HOME=tmp)
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform as L
from linform import Vault, NeedPassword, BadPassword
shared = Path(tmp) / "Sync"; shared.mkdir(); F = shared / L.SYNC_NAME
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m) or (c or sys.exit(1))
def names(v): return sorted(p["name"] for p in v.profiles)
def get(v, n): return next(p for p in v.profiles if p["name"] == n)
def edit(v, n, **fields):
    p = get(v, n); p["fields"].update(fields); Vault.touch(p); v.save(); time.sleep(0.01)

# --- PC creates vault with 2 profiles, encrypted, in the shared folder
pc = Vault(); pc.path = F
a = Vault.new_profile("Forum A"); a["fields"]["email"] = "a@x.com"; b = Vault.new_profile("Forum B")
pc.profiles = [a, b]; pc.set_password("correct horse")        # writes encrypted file
ok(json.loads(F.read_text())["encrypted"] and "a@x.com" not in F.read_text(), "vault file in shared folder is encrypted (no plaintext)")

# --- laptop joins with the password; wrong password refused
lap = Vault(); lap.profiles = [Vault.new_profile("My profile")]            # fresh install default (empty)
try: lap.adopt(F, "wrong"); ok(False, "wrong pw")
except BadPassword: ok(True, "wrong password rejected")
lap.adopt(F, "correct horse")
ok(names(lap) == ["Forum A", "Forum B"], "laptop joined: sees PC's profiles, empty default profile not merged in")

# --- change on PC reaches laptop
edit(pc, "Forum A", email="new@x.com")
ok(lap.disk_changed(), "laptop notices the file changed")
ok(lap.sync_from_disk() and get(lap, "Forum A")["fields"]["email"] == "new@x.com", "PC edit arrives on laptop")
ok(not lap.sync_from_disk(), "second sync is a no-op")

# --- edits to different profiles on both devices before syncing -> both survive
edit(pc, "Forum A", phone="111")
edit(lap, "Forum B", phone="222")                       # lap.save() merges PC's change first
ok(get(lap, "Forum A")["fields"]["phone"] == "111" and get(lap, "Forum B")["fields"]["phone"] == "222", "laptop save merged PC's concurrent edit")
pc.sync_from_disk()
ok(get(pc, "Forum B")["fields"]["phone"] == "222" and get(pc, "Forum A")["fields"]["phone"] == "111", "both devices converge")

# --- same profile edited on both -> newest wins, other kept as conflict copy
pc_state = [p["updated"] for p in pc.profiles]
# make both edit offline: write laptop's change to a SEPARATE file (as if not yet synced), then PC writes
lap_off = Vault(); lap_off.path = shared / "offline.json"; lap_off.key, lap_off.salt, lap_off.encrypted = lap.key, lap.salt, True
lap_off.profiles = json.loads(json.dumps(lap.profiles)); lap_off.deleted = dict(lap.deleted); lap_off.base = dict(lap.base)
get(lap_off, "Forum A")["fields"]["city"] = "Dhaka"; Vault.touch(get(lap_off, "Forum A")); lap_off._write()
time.sleep(0.02)
edit(pc, "Forum A", city="Narail")
shutil_target = shared / "linform-vault.sync-conflict-20260101-101010-ABC.json"
(shared / "offline.json").rename(shutil_target)              # sync tool drops the other device's version as a conflict file
ok(len(pc.conflict_files()) == 1, "conflict file detected")
ok(pc.absorb_conflicts(), "conflict file merged")
pc.save()
n = names(pc); ok(any("conflict copy" in x for x in n), f"nothing lost: conflict copy kept {n}")
ok({get(pc, "Forum A")["fields"]["city"], [p for p in pc.profiles if "conflict" in p["name"]][0]["fields"]["city"]} == {"Narail", "Dhaka"}, "both city values preserved")
ok(not pc.conflict_files() and (shared / (shutil_target.name + ".merged")).exists(), "conflict file renamed .merged (not re-imported)")

# --- deletion propagates and is not resurrected by the other device's next save
conf_name = [p["name"] for p in pc.profiles if "conflict" in p["name"]][0]
pcid = get(pc, conf_name)["id"]; pc.deleted[pcid] = L.now_ms(); pc.profiles = [p for p in pc.profiles if p["id"] != pcid]; pc.save()
lap.sync_from_disk(); ok(conf_name not in names(lap), "deletion reached laptop")
edit(lap, "Forum B", city="X"); pc.sync_from_disk(); ok(conf_name not in names(pc) and conf_name not in names(lap), "deleted profile stays deleted")

# --- password changed on PC (new salt) -> laptop needs the new password, never overwrites blindly
pc.set_password("new password 9")
asked = []
lap.need_password = lambda path: (asked.append(1), lap.try_password("new password 9", path))[1]
lap.sync_from_disk(); ok(asked and lap.disk_changed() is False, "laptop asked for the new password and re-synced")
lap2 = Vault(); lap2.path = F; lap2.profiles = [Vault.new_profile("tmp")]; lap2.key, lap2.salt, lap2.encrypted = lap.key, lap.salt, True
lap2.key = b"x" * 32      # wrong key: simulates not knowing the new password
before = F.read_bytes(); lap2.need_password = lambda p: False; lap2.sig = None
ok(lap2.save() is False and F.read_bytes() == before and lap2.dirty, "cannot read newer vault -> refuses to overwrite it, keeps change pending")

# --- partially synced / garbage file: no overwrite
F_good = F.read_bytes(); F.write_text("{ not json"); lap.sig = None
ok(lap.save() is False and F.read_text() == "{ not json", "half-written file is left alone")
F.write_bytes(F_good); lap.sig = None; ok(lap.save() is True and not lap.dirty, "retry succeeds once file is readable")

# --- old v1 vault still opens
v1 = Path(tmp) / "v1.json"; v1.write_text(json.dumps({"v": 1, "encrypted": False, "profiles": [{"id": "z", "name": "Old", "fields": {"email": "o@x"}, "custom": [{"label": "a", "value": "b"}]}]}))
o = Vault(); o.path = v1; o.load_plain(); ok(o.profiles[0]["custom"][0]["site"] == "" and o.profiles[0]["fields"]["email"] == "o@x", "v1 vault migrates")
print("ALL SYNC TESTS PASSED")

