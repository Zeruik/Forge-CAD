"""Exercise a real 0.1.0 → candidate → 0.1.0 switch in fresh isolated prefixes."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tomllib
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WIN = sys.platform == "win32"
CURRENT = tomllib.loads((ROOT / "pyproject.toml").read_text("utf8"))["project"]["version"]
OLD = "0.1.0"
SUFFIX = "Setup-x64.exe" if WIN else "Linux-x86_64.tar.gz"
PIN = ("d365491b3390cb2c23f53a03ae982e224f1729e735850845d9911bbc89db9f06" if WIN else
       "91d9e28f71e08a3dc401a3764664f921f04e57d4af12ab612afcf698f54a1769")


def require(ok, stage):
    if not ok:
        raise RuntimeError(stage)


def paired_cli(folder, samples, cli, run):
    """Compare installed editor histories against clean CLI transactions and external triangles."""
    source, entered = samples/"tray-start.json", samples/"tray-pair.json"
    def invoke(label, *args, expected=0):
        return run("pair "+label, *cli, "features", *args, expected=expected)

    linked = folder/"cli-linked.json"
    invoke("add", "outline", source, "--routing", entered, "-o", linked)
    require(linked.read_bytes() == (samples/"tray-pair.features.json").read_bytes()
            == (folder/"linked.json").read_bytes() == (folder/"restored.json").read_bytes(), "Paired history")
    require(source.read_bytes() == (folder/"original.json").read_bytes(), "Changed original")
    invoke("old request", "outline", linked, "--routing", entered, "-o", folder/"invalid.json", expected=2)
    same = json.loads(invoke("different sources", "check", folder/"linked.zip",
                             "--against", folder/"detached.json", expected=1))
    require(same["same_stl_surface"] and not same["checks"]["active_design"], "Lost dependency")
    impact = json.loads(invoke("impact", "plan", linked, "--impact", folder/"detached.json"))
    require([(r["id"], r["state"]) for r in impact["rows"] if r["state"] != "same"]
            == [("companion", "reference")], "Missing source-only change")
    wide = folder/"wide.json"
    plan = json.loads(invoke("plan", "plan", wide))
    revision = plan["revision"]
    graph = plan["routing"]
    request = dict(revision=revision, window=graph["window"])
    for name in ("channel", "companion"):
        item = graph[name].copy()
        item.pop("datum")
        request[name] = dict(item, edge=revision+":E2")
    for reason, changes in (("omit", {k:v for k,v in request.items() if k != "companion"}),
                            ("omit-a", dict(revision=revision, window=request["window"], companion=None)),
                            ("clash", dict(request, companion=dict(request["companion"], offset="151")))):
        bad = folder/(reason+".json")
        bad.write_text(json.dumps(changes), encoding="utf8")
        invoke(reason, "outline", wide, "--routing", bad, "-o", folder/"invalid.json", expected=2)
    require(not (folder/"invalid.json").exists(), "Rejected operation wrote a document")
    moved = folder/"moved.json"
    request["companion"]["offset"] = "188"
    moved.write_text(json.dumps(request), encoding="utf8")
    invoke("move B", "outline", wide, "--routing", moved, "-o", folder/"wrong.json")
    invoke("wrong build", "build", folder/"wrong.json", "-o", folder/"wrong.zip")
    invoke("wrong position", "check", folder/"wrong.zip", "--against", wide, expected=1)
    invoke("match reopened", "check", folder/"reopened.zip", "--against", folder/"split.json")
    for name in ("mount-edited", "bins-edited"):
        invoke(name, "check", folder/(name+".zip"), "--against", folder/(name+".json"))
    with zipfile.ZipFile(folder/"wide.zip") as archive:
        entries = {name:archive.read(name) for name in archive.namelist()}
    with zipfile.ZipFile(folder/"wrong.zip") as other:
        substituted = other.read("model.stl")
    for label in ("reference", "stl", "legacy", "omitted"):
        proof = json.loads(entries["receipt.json"])
        files = entries.copy()
        if label == "reference":
            proof["routing"]["companion"]["datum"]["id"] = proof["routing"]["channel"]["datum"]["id"]
        elif label in ("legacy", "omitted"):
            if label == "legacy":
                proof["application"] = "Forge 0.2.0rc1 · F14 prototype"
            proof.pop("shared_diameters")
        else:
            files["model.stl"] = substituted
            proof["sha256"]["model.stl"] = sha256(substituted).hexdigest()
        files["receipt.json"] = json.dumps(proof).encode()
        fake = folder/("swapped-"+label+".zip")
        with zipfile.ZipFile(fake, "x") as z:
            for key, blob in files.items():
                z.writestr(key, blob)
        invoke("reject "+label, "check", fake, expected=2)
    measured = run("pair independent geometry", sys.executable, "-I", "-S", "-B",
                   ROOT/"tools/wall_readback.py", folder, "--paired")
    require(measured.count(b"Paired STL") == 10 and b"Rejected equal-volume" in measured,
            "Paired fixture geometry")
    print(measured.decode("ascii"), flush=True)


def exercise(out, cache, fetch):
    require(sys.platform in ("win32", "linux") and CURRENT != OLD, "Unsupported setup")
    out.mkdir(parents=True)
    home = out / "home"
    home.mkdir()
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "OMP_NUM_THREADS": "1",
           "OPENBLAS_NUM_THREADS": "1", "PYTHONUTF8": "1"}
    for name in ("HOME", "APPDATA", "LOCALAPPDATA", "USERPROFILE", "TMPDIR", "TEMP", "TMP",
                 "XDG_STATE_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_CONFIG_HOME"):
        env[name] = str(home)
    records = []

    def run(stage, *args, expected=0):
        job = subprocess.run(args, cwd=out, env=env, timeout=480, capture_output=True,
                             creationflags=subprocess.CREATE_NO_WINDOW if WIN else 0)
        records.append({"stage": stage, "code": job.returncode, "expected": expected})
        (out / "steps.json").write_text(json.dumps(records, indent=2), encoding="utf8")
        print(stage, job.returncode, flush=True)
        if job.returncode != expected and (stage == "installed GUI feature" or stage.startswith("installed pair")):
            # Report only source line numbers, never paths, user input or raw stderr.
            import re
            lines = re.findall(rb'feature_acceptance[.]py", line ([0-9]{1,6}),', job.stderr)
            print("Feature GUI lines", [int(n) for n in lines[-8:]], flush=True)
        require(job.returncode == expected, stage)
        return job.stdout

    def install(version):
        filename = f"Forge-{version}-{SUFFIX}"
        setup = ROOT / "dist" / filename
        if version == OLD:
            if fetch:
                require(os.environ.get("GITHUB_ACTIONS") == "true", "Use the checked local asset outside CI")
                setup = out / filename
                url = "https://github.com/Zeruik/Forge-CAD/releases/download/v0.1.0/" + filename
                with urllib.request.urlopen(url, timeout=60) as response:
                    data = response.read(2 << 20)
                require(sha256(data).hexdigest() == PIN, "Published asset mismatch")
                setup.write_bytes(data)
            require(sha256(setup.read_bytes()).hexdigest() == PIN, "Untrusted baseline")
        print(version, sha256(setup.read_bytes()).hexdigest(), flush=True)
        dest = out / ("版本 " + version)
        py = [sys.executable, "-I", "-B"]
        if WIN:
            run("install " + version, setup, "--quiet", "--target", dest, "--offline", cache, "--portable")
            cli = [dest / "runtime/python.exe", "-I", "-B", "-X", "utf8", "-m", "forge"]
            launch = [dest / "Forge.exe", "--self-test"]
            verify, remove = [setup, "--verify", dest], [setup, "--remove", dest]
        else:
            folder = out / version
            folder.mkdir()
            with tarfile.open(setup) as archive:
                archive.extractall(folder, filter="data")
            installer = folder / filename.removesuffix(".tar.gz") / "install.py"
            run("install " + version, *py, installer, "install", "--prefix", dest, "--wheelhouse", cache)
            cli = [dest / "bin/forge-cad"]
            launch = [*cli, "gui", "--self-test"]
            verify = [*py, dest / "manage.py", "verify"]
            remove = [*py, dest / "manage.py", "uninstall"]
        if version == CURRENT:
            # Windows installs the examples. Linux ships them alongside install.py.
            sample = (dest if WIN else installer.parent) / "examples/nest.features.json"
            require(sample.read_text("utf8") == (ROOT / "examples/nest.features.json").read_text("utf8"),
                    "Fixture missing or stale")
            result = out / "centered.zip"
            build = run("installed center fixture", *cli, "features", "build", sample,
                        "--center-hole", "lift", "-o", result)
            axes = json.loads(build)["receipt"]["centered"]
            require([axes["lift_" + a]["mm"] for a in "xy"] == [37, 40], "Fixture center")
            run("installed verify fixture", *cli, "features", "check", result)
        run("verify " + version, *verify)
        require(run("version " + version, *cli, "--version").strip() == ("Forge " + version).encode(), "Version")
        run("launch " + version, *launch)
        return dest, cli, launch, verify, remove

    old, first, start, verify, remove = install(OLD)
    project = out / "original.zip"
    run("baseline export", *first, "build", ROOT / "examples/bracket.json", "-o", project)
    original = sha256(project.read_bytes()).hexdigest()
    current, cli, _, _, uninstall = install(CURRENT)
    run("inspect baseline", *cli, "check", project)
    python = cli[0] if WIN else sys.executable
    packages = current / ("app" if WIN else "packages")
    for test in ("graph", "feature"):
        output = run("installed GUI " + test, python, "-I", "-B", "-X", "utf8",
                     ROOT / "tools" / (test + "_acceptance.py"), "--installed", packages,
                     "--out", out / test)
        require(("Installed Forge " + CURRENT).encode() in output, "Installed package identity")
        if test == "feature":
            require(b"PASS compare fixture" in output, "Installed comparison workflow")
            require(b"PASS cable box" in output, "Installed cable box")
            require(b"PASS routing" in output, "Installed routing")
            require(b"PASS twin ports" in output, "Installed twin ports")
            require(b"PASS splice" in output, "Installed notch transaction")
            require(b"PASS dimensions" in output, "Installed dimension graph")
            require(b"PASS transfer" in output, "Installed combined edit")
            require(b"PASS jaws A+B" in output, "Installed pair")
            require(b"PASS bench stop" in output, "Installed bench stop")
            require(b"PASS outline" in output, "Installed orthogonal sketch")
            require(b"PASS taper" in output, "Installed tapered profile")
            require(b"PASS link preflight" in output, "Installed joint edit")
            require(b"PASS shared diameters" in output, "Installed linked diameters")
            require(b"PASS wall bindings" in output, "Installed wall constraints")
            require(b"PASS edge fit" in output, "Installed opposing edge workflow")
            require((out / "feature/narrow.zip").read_bytes() == (out / "feature/restored.zip").read_bytes(),
                    "Export changed after history replay")
    round_dir = out / "round"
    for option, success in (("--round", b"PASS round channel"), ("--resume-round", b"PASS round restart")):
        result = run("installed "+option, python, "-I", "-B", "-X", "utf8",
                     ROOT / "tools/feature_acceptance.py", "--installed", packages, option, "--out", round_dir)
        require(success in result and ("Installed Forge " + CURRENT).encode() in result, "Round GUI")

    def round_edit(source, option, values, target, expected=0):
        revision = json.loads(run("channel refs", *cli, "features", "plan", source))["revision"]
        path = round_dir / ("request-"+target.name)
        path.write_text(json.dumps(dict(revision=revision, **values)), encoding="utf8")
        run("channel "+target.stem, *cli, "features", "outline", source,
            option, path, "-o", target, expected=expected)
        if expected:
            require(not target.exists(), "Invalid channel was saved")

    initial = round_dir / "initial.json"
    pitched = round_dir / "pitched.json"
    tuned = round_dir / "tuned.json"
    request = dict(window=dict(length="34", width="12", drop="27"),
                   channel=dict(ends="round", extension="10", rise="23", depth="3", width="6"))
    round_edit(round_dir / "round-base.json", "--routing", request, initial)
    example = current if WIN else out / CURRENT / f"Forge-{CURRENT}-Linux-x86_64"
    require(json.loads((example / "examples/cable-box.round.json").read_bytes()) ==
            json.loads((round_dir / "request-initial.json").read_bytes()), "Round request revision")
    round_edit(initial, "--ports", dict(rules=["L + R = E2 + E4", "R - L = 76", "Y - E3 = -46",
                                               "DL = 24", "DR = 18"]), pitched)
    request["channel"].update(extension="14", width="10", rise="24", depth="6")
    round_edit(pitched, "--routing", request, tuned)
    require(tuned.read_bytes() == (round_dir / "round-final.json").read_bytes(), "Round history")
    request["channel"]["depth"] = "24"
    round_edit(tuned, "--routing", request, round_dir / "no-floor.json", expected=2)
    good, shifted = round_dir / "round-final.zip", round_dir / "round-shift.zip"
    run("round check", *cli, "features", "check", good, "--against", tuned)
    run("round misplaced", *cli, "features", "check", shifted, "--against", tuned, expected=1)
    # A consistent file digest alone must not validate a displaced triangulation.
    swapped = round_dir / "wrong-mesh.zip"
    with zipfile.ZipFile(good) as a, zipfile.ZipFile(shifted) as b, zipfile.ZipFile(swapped, "x") as c:
        data = {key: a.read(key) for key in a.namelist()}
        data["model.stl"] = b.read("model.stl")
        info = json.loads(data["receipt.json"])
        info["sha256"]["model.stl"] = sha256(data["model.stl"]).hexdigest()
        data["receipt.json"] = json.dumps(info).encode()
        for key, value in data.items():
            c.writestr(key, value)
    run("round swapped mesh", *cli, "features", "check", swapped, expected=2)
    evidence = run("round walls", sys.executable, "-I", "-S", "-B",
                   ROOT / "tools/wall_readback.py", round_dir, "--round")
    require(b"Rejected shifted round channel" in evidence, "Round wall control")
    print(evidence.decode("ascii"))
    side = out / "vertical"
    for option, success in (("--vertical", b"PASS vertical edit"), ("--resume-vertical", b"PASS vertical replay")):
        result = run("installed "+option, python, "-I", "-B", "-X", "utf8",
                     ROOT / "tools/feature_acceptance.py", "--installed", packages, option, "--out", side)
        require(success in result and ("Installed Forge " + CURRENT).encode() in result, "Vertical GUI")

    def side_edit(source, target, sizes, expected=0, edge="E2"):
        revision = json.loads(run("side refs", *cli, "features", "plan", source))["revision"]
        request = dict(revision=revision, window=dict(length="34", width="12", drop="27"),
                       channel=dict(axis="vertical", ends="round", edge=revision+":"+edge, **sizes))
        path = side / ("request-"+target.name)
        path.write_text(json.dumps(request), encoding="utf8")
        run("side "+target.stem, *cli, "features", "outline", source, "--routing", path,
            "-o", target, expected=expected)
        if expected:
            require(not target.exists(), "Invalid vertical channel was saved")
        return request

    side_start = side / "first.json"
    wide = side / "wide.json"
    last = side / "last.json"
    side_request = side_edit(side / "base.json", side_start,
                      dict(offset="20", center_y="106", length="60", width="8", depth="5"))
    require(side_request == json.loads((example / "examples/cable-box.vertical.json").read_bytes()), "Side example")
    rules = side / "dimensions.json"
    rules.write_text(json.dumps(dict(rules=["E1 = 0 mm", "E2 = 216", "E3 = 150 mm", "E4 = 0 mm"])),
                     encoding="utf8")
    run("side grow", *cli, "features", "outline", side_start, "--dimensions", rules, "-o", wide)
    sizes = dict(offset="22", center_y="108", length="64", width="10", depth="6")
    side_edit(wide, last, sizes)
    require(last.read_bytes() == (side / "vertical.json").read_bytes(), "Vertical GUI and CLI history")
    side_edit(last, side / "overlap.json", dict(sizes, offset="78"), expected=2)
    run("side check", *cli, "features", "check", side / "vertical.zip", "--against", last)
    run("side shifted", *cli, "features", "check", side / "displaced.zip", "--against", last, expected=1)
    revision = json.loads(run("slot datum", *cli, "features", "plan", last))["revision"]
    split_file = side / "split-slot.json"
    for keep, code in (("first", 2), ("last", 0)):
        payload = dict(mode="split", ref=revision+":E2", keep=keep, offset="24", width="10", depth="5")
        split_req = side / ("keep-"+keep+".json")
        split_req.write_text(json.dumps(payload), encoding="utf8")
        run("slot keep "+keep, *cli, "features", "outline", last, "--splice", split_req, "-o", split_file,
            expected=code)
        require(split_file.exists() == (code == 0), "Rejected segment persisted")
    require(split_file.read_bytes() == (side / "notched.json").read_bytes(), "Inherited slot history")
    swapped_side = side / "other-side.json"
    side_edit(split_file, swapped_side, sizes, edge="E8")
    require(swapped_side.read_bytes() == (side / "left.json").read_bytes(), "Side selection history")
    for stage, original_file, proposed_file in (("grow", "narrow-side", "grown-side"),
                                                 ("notch", "vertical", "notched"), ("swap", "notched", "left")):
        report = run("impact "+stage, *cli, "features", "plan", side / (original_file+".json"),
                     "--impact", side / (proposed_file+".json"))
        require(json.loads(report) == json.loads((side / (stage+"-impact.json")).read_bytes()), "Impact mismatch")
    run("opposite datum", *cli, "features", "check", side / "notched.zip", "--against",
        side / "left.json", expected=1)
    measured = run("vertical walls", sys.executable, "-I", "-S", "-B",
                   ROOT / "tools/wall_readback.py", side, "--vertical")
    require(b"Rejected shifted vertical slot" in measured and b"Rejected opposite datum" in measured, "Vertical control")
    print(measured.decode("ascii"))
    paired = out/"paired"
    require((example/"docs/Paired.md").is_file(), "Missing paired guide")
    for name in ("tray-start.json", "tray-pair.json", "tray-pair.features.json",
                 "mount-pair.features.json", "bin-pair.features.json"):
        require((example/"examples"/name).read_bytes() == (ROOT/"examples"/name).read_bytes(), "Stale pair fixture")
    for option, code, marker in (("--paired", 73, b"PASS pair checkpoint before exit"),
                                 ("--resume-paired", 0, b"PASS pair tray, mounting plate and bins")):
        result = run("installed pair "+option, python, "-I", "-B", "-X", "utf8",
                     ROOT/"tools/feature_acceptance.py", "--installed", packages,
                     "--pair-examples", example/"examples", "--prior-vertical", side/"vertical.json",
                     option, "--out", paired, expected=code)
        require(marker in result and ("Installed Forge "+CURRENT).encode() in result, "Paired GUI")
        for line in result.splitlines():
            if line.startswith((b"Pair platform", b"PASS pair")):
                print(line.decode("ascii"), flush=True)
    paired_cli(paired, example/"examples", cli, run)
    pair_hash = sha256((paired/"split.json").read_bytes()).hexdigest()
    tilt = out / "inclined"
    for option, success in (("--inclined", b"PASS inclined edit"), ("--resume-inclined", b"PASS inclined replay")):
        result = run("installed "+option, python, "-I", "-B", "-X", "utf8",
                     ROOT / "tools/feature_acceptance.py", "--installed", packages, option, "--out", tilt)
        require(success in result and ("Installed Forge " + CURRENT).encode() in result, "Inclined GUI")
    rise = tilt / "cli-rise.json"
    fall = tilt / "cli-fall.json"
    source = example / "examples/cable-box.inclined.json"
    run("inclined rise", *cli, "features", "outline", tilt / "base.json", "--routing", source, "-o", rise)
    require(rise.read_bytes() == (tilt / "rise.json").read_bytes(), "Inclined history")
    axis_request = json.loads(source.read_bytes())
    axis_request["revision"] = json.loads(run("inclined plan", *cli, "features", "plan", rise))["revision"]
    axis_request["channel"]["edge"] = axis_request["revision"]+":E2"
    for slope, code in (("3:0", 2), ("3:-4", 0)):
        axis_request["channel"]["slope"] = slope
        path = tilt / f"axis-{code}.json"
        path.write_text(json.dumps(axis_request), encoding="utf8")
        run("inclined "+slope, *cli, "features", "outline", rise, "--routing", path, "-o", fall, expected=code)
        require(fall.exists() == (code == 0), "Direction rejection wrote a file")
    require(fall.read_bytes() == (tilt / "fall.json").read_bytes(), "Mirrored history")
    report = run("inclined impact", *cli, "features", "plan", rise, "--impact", fall)
    require(json.loads(report) == json.loads((tilt / "fall-impact.json").read_bytes()), "Axis impact")
    run("inclined replay", *cli, "features", "check", tilt / "replay.zip", "--against", fall)
    prior = fall
    for name, slope in (("degrees", "35.5deg"), ("mirror", "-35.5deg")):
        revision = json.loads(run(name+" plan", *cli, "features", "plan", prior))["revision"]
        axis_request["revision"] = revision
        axis_request["channel"].update(edge=revision+":E2", slope=slope)
        request = tilt / (name+"-request.json")
        request.write_text(json.dumps(axis_request), encoding="utf8")
        dest = tilt / ("cli-"+name+".json")
        run(name+" edit", *cli, "features", "outline", prior, "--routing", request, "-o", dest)
        require(dest.read_bytes() == (tilt / (name+".json")).read_bytes(), name+" history")
        run(name+" verify", *cli, "features", "check", tilt / (name+".zip"), "--against", dest)
        prior = dest
    for label in ("fall", "translate", "mirror"):
        correct = tilt / "degrees.json" if label == "mirror" else rise
        run("inclined wrong "+label, *cli, "features", "check", tilt / (label+".zip"), "--against", correct, expected=1)
        wrong = tilt / (label+"-substitute.zip")
        with zipfile.ZipFile(tilt / ("degrees.zip" if label == "mirror" else "rise.zip")) as a, zipfile.ZipFile(tilt / (label+".zip")) as b:
            data = {k: a.read(k) for k in a.namelist()}
            data["model.stl"] = b.read("model.stl")
        receipt = json.loads(data["receipt.json"])
        receipt["sha256"]["model.stl"] = sha256(data["model.stl"]).hexdigest()
        data["receipt.json"] = json.dumps(receipt).encode()
        with zipfile.ZipFile(wrong, "x") as archive:
            for key, value in data.items():
                archive.writestr(key, value)
        run("inclined substituted "+label, *cli, "features", "check", wrong, expected=2)
    evidence = run("inclined walls", sys.executable, "-I", "-S", "-B",
                   ROOT / "tools/wall_readback.py", tilt, "--inclined")
    require(evidence.count(b"Rejected inclined substitute") == 2, "Inclined controls")
    print(evidence.decode("ascii"))
    guide = out / "feature"
    bundle = current if WIN else out / CURRENT / f"Forge-{CURRENT}-Linux-x86_64"
    require((bundle / "examples/transfer.features.json").read_bytes() == (guide / "transfer.json").read_bytes(),
            "Missing transfer fixture")
    patch = json.loads((bundle / "examples/symmetric-seat.rules.json").read_bytes())
    patch["rules"][1] = "E2 = 22 cm"
    patch["rules"][6] = "E3 - E5 = 26"
    patch["rules"][10] = "E6 - E8 = 80"
    patch["rules"][11] = "E4 - E6 = 36"
    rules = guide / "resize.json"
    rules.write_text(json.dumps(patch), encoding="utf8")
    solved = guide / "dimension-cli.json"
    run("dimension solve", *cli, "features", "outline", guide / "bound.json", "--dimensions", rules, "-o", solved)
    require(solved.read_bytes() == (guide / "solved.json").read_bytes(), "Dimension history mismatch")
    run("dimension check", *cli, "features", "check", guide / "solved.zip", "--against", solved)
    def notch(source, name, mode, keep="last", offset="24"):
        edge = json.loads(run(name+" refs", *cli, "features", "plan", source))["revision_edges"][6]
        request = dict(ref=edge["ref"], mode=mode, keep=keep)
        if mode == "split":
            request.update(offset=offset, width="24", depth="16")
        edit = guide / (name+"-request.json")
        edit.write_text(json.dumps(request), encoding="utf8")
        dest = guide / (name+"-cli.json")
        run(name+" splice", *cli, "features", "outline", source, "--splice", edit, "-o", dest,
            expected=2 if keep == "first" else 0)
        if keep == "first":
            require(not dest.exists(), "Wrong merge published")
        return dest

    notched = notch(solved, "notched", "split")
    graph = json.loads(notched.read_bytes())["revisions"][-1]["sketch"]["rules"]
    graph[1] = "E2 = 24 cm"
    expand = guide / "expand.json"
    expand.write_text(json.dumps({"rules": graph}), encoding="utf8")
    wider = guide / "wider-cli.json"
    run("expand", *cli, "features", "outline", notched, "--dimensions", expand, "-o", wider)
    notch(wider, "incorrect", "merge", "first")
    flush = notch(wider, "flush", "merge")
    for name, path in (("notched", notched), ("wider", wider), ("flush", flush)):
        require(path.read_bytes() == (guide / (name+".json")).read_bytes(), name+" history")
        run(name+" export", *cli, "features", "check", guide / (name+".zip"), "--against", path)
    shifted = notch(solved, "shifted", "split", offset="27")
    wrong = guide / "wrong-notch"
    wrong.mkdir()
    run("shifted build", *cli, "features", "build", shifted, "-o", wrong / "notched.zip")
    run("shifted check", *cli, "features", "check", wrong / "notched.zip", "--against", notched, expected=1)
    evidence = run("shifted STL", sys.executable, "-I", "-S", "-B", ROOT / "tools/wall_readback.py",
                   wrong, "--shifted-notch")
    require(b"Rejected shifted top span" in evidence, "Missing exact span rejection")
    desk = guide / "desk.json"
    desk_rules = bundle / "examples/desk.ports.json"
    require(desk.read_bytes() == (bundle / "examples/desk.features.json").read_bytes(), "Desk sample")
    first_pair = guide / "pair-cli.json"
    run("twin create", *cli, "features", "outline", desk, "--ports", desk_rules, "-o", first_pair)
    shape = json.loads(desk.read_bytes())["sketch"]["rules"]
    shape[1], shape[4] = "E2 = 21 cm", "E3 - E5 = 20"
    frame = guide / "frame.json"
    frame.write_text(json.dumps({"rules": shape}), encoding="utf8")
    stretched = guide / "desk-wide-cli.json"
    run("twin resize", *cli, "features", "outline", first_pair, "--dimensions", frame, "-o", stretched)
    stale = guide / "stale-pair.json"
    run("old port reference", *cli, "features", "outline", stretched, "--ports", desk_rules, "-o", stale, expected=2)
    require(not stale.exists(), "Stale pair written")
    revision = json.loads(run("twin refs", *cli, "features", "plan", stretched))["revision"]
    for suffix, offset in (("final", "-34"), ("wrong", "-31")):
        request = guide / ("pair-"+suffix+".json")
        values = ["L + R = E4 + E6", "R - L = 62", "Y - E5 = "+offset, "DL = 26", "DR = 18"]
        request.write_text(json.dumps(dict(revision=revision, rules=values)), encoding="utf8")
        run("pair "+suffix, *cli, "features", "outline", stretched, "--ports", request,
            "-o", guide / ("desk-"+suffix+"-cli.json"))
    for stage in ("pair", "desk-wide", "desk-final"):
        actual = guide / (stage+"-cli.json")
        require(actual.read_bytes() == (guide / (stage+".json")).read_bytes(), stage+" history")
        run("verify "+stage, *cli, "features", "check", guide / (stage+".zip"), "--against", actual)
    offset_dir = guide / "offset-ports"
    offset_dir.mkdir()
    offset_zip = offset_dir / "desk-final.zip"
    run("port control", *cli, "features", "build", guide / "desk-wrong-cli.json", "-o", offset_zip)
    run("reject shifted ports", *cli, "features", "check", offset_zip, "--against", guide / "desk-final-cli.json", expected=1)
    reader = ROOT / "tools/wall_readback.py"
    print(run("port measurements", sys.executable, "-I", "-S", "-B", reader, guide, "--ports").decode("ascii"))
    shifted_ports = run("wrong ports", sys.executable, "-I", "-S", "-B", reader, offset_dir, "--shifted-ports")
    require(b"Rejected shifted left port" in shifted_ports, "Wrong port was accepted")
    cable = guide / "cable.json"
    route = guide / "route-cli.json"
    recipe = bundle / "examples/desk.routing.json"
    run("routing create", *cli, "features", "outline", cable, "--routing", recipe, "-o", route)
    require(route.read_bytes() == (guide / "route.json").read_bytes(), "Routing initial history")
    wide = guide / "route-wide.json"
    run("routing stretch", *cli, "features", "outline", route, "--dimensions", frame, "-o", wide)

    def revise_route(doc, flag, output, values, expected=0):
        revision = json.loads(run("routing refs", *cli, "features", "plan", doc))["revision"]
        path = guide / ("request-"+output.name)
        path.write_text(json.dumps(dict(revision=revision, **values)), encoding="utf8")
        run("routing "+output.stem, *cli, "features", "outline", doc, flag, path, "-o", output, expected=expected)
        if expected:
            require(not output.exists(), "Rejected routing change written")

    adjusted = guide / "route-adjusted.json"
    revise_route(wide, "--ports", adjusted, {"rules": ["L + R = E4 + E6", "R - L = 62",
                                                      "Y - E5 = -34", "DL = 26", "DR = 18"]})
    edits = dict(window=dict(length="40", width="14", drop="26"),
                 channel=dict(extension="12", width="8", rise="24", depth="4"))
    final_route = guide / "route-final-cli.json"
    revise_route(adjusted, "--routing", final_route, edits)
    require(final_route.read_bytes() == (guide / "route-final.json").read_bytes(), "Routing full history")
    revise_route(final_route, "--ports", guide / "dependent.json", {"remove": True}, 2)
    edits["channel"]["depth"] = "8"
    revise_route(final_route, "--routing", guide / "floor.json", edits, 2)
    run("routing verify", *cli, "features", "check", guide / "route-final.zip", "--against", final_route)
    run("routing wrong position", *cli, "features", "check", guide / "route-shift.zip",
        "--against", final_route, expected=1)
    measured = run("routing geometry", sys.executable, "-I", "-S", "-B", reader, guide, "--routing")
    require(b"Rejected shifted window" in measured, "Missing routing negative control")
    print(measured.decode("ascii"))
    box = guide / "box-restored.json"
    require(json.loads((bundle / "examples/cable-box.features.json").read_bytes()) ==
            json.loads((guide / "box-original.json").read_bytes())["revisions"][0], "Box starter")
    run("box verify", *cli, "features", "check", guide / "box-restored.zip", "--against", box)
    run("box shifted build", *cli, "features", "build", box, "--move-pocket", "cut1", "11", "8",
        "-o", guide / "box-shift.zip")
    run("box wrong pocket", *cli, "features", "check", guide / "box-shift.zip", "--against", box, expected=1)
    checked = run("box walls", sys.executable, "-I", "-S", "-B", reader, guide, "--cable")
    require(b"Rejected shifted storage pocket" in checked, "Missed pocket shift")
    print(checked.decode("ascii"))
    source = guide / "transfer-start.json"
    refs = json.loads(run("row refs", *cli, "features", "plan", source))["revision_edges"]
    a, b = refs[3]["stop_ref"], refs[5]["guide_ref"]
    path = guide / "transfer-cli.json"
    run("row conflict", *cli, "features", "outline", source, "--move-pair", a, "144", b, "96",
        "-o", path, expected=2)
    require(not path.exists(), "Invalid intermediate written")
    run("row joint", *cli, "features", "outline", source, "--fit-row", b, "96", a, "144",
        "cut1", "14", "84", "22", "4", "-o", path)
    require(path.read_bytes() == (guide / "row-transfer-final.json").read_bytes(), "Combined history mismatch")
    run("row export", *cli, "features", "check", guide / "transfer-final.zip", "--against", path)
    require((bundle / "examples/jaws.features.json").read_bytes() == (guide / "jaws.json").read_bytes(),
            "Missing two-edge fixture")
    refs = json.loads(run("jaw refs", *cli, "features", "plan", guide / "jaw-assigned.json"))["revision_edges"]
    a, b = refs[3]["stop_ref"], refs[5]["guide_ref"]
    for order, args in (("ab", (a, "144", b, "96")), ("ba", (b, "96", a, "144"))):
        path = guide / ("jaw-cli-" + order + ".json")
        run("jaw " + order, *cli, "features", "outline", guide / "jaw-base.json", "--move-pair", *args,
            "-o", path)
        require(path.read_bytes() == (guide / "jaw-ab.json").read_bytes(), "Paired history mismatch")
    run("jaw stale", *cli, "features", "outline", guide / "jaw-split.json", "--move-pair",
        a, "148", b, "92", "-o", guide / "jaw-rejected.json", expected=2)
    require(not (guide / "jaw-rejected.json").exists(), "Retired A accepted")
    run("jaw export", *cli, "features", "check", guide / "jaw-split.zip", "--against", guide / "jaw-split.json")
    source = bundle / "examples/bench.features.json"
    table = json.loads(run("bench plan", *cli, "features", "plan", source))["revision_edges"]
    marked = guide / "assigned.json"
    run("bench mark", *cli, "features", "outline", source, "--mark-stop", table[4]["ref"], "-o", marked)
    prior = json.loads(run("bench original", *cli, "features", "plan", guide / "marked.json"))["revision_edges"]
    stop = prior[4]["stop_ref"]
    table = json.loads(run("bench after notch", *cli, "features", "plan",
                           guide / "renumbered.json"))["revision_edges"]
    require(table[8]["stop_ref"] == stop and "stop_ref" not in table[4], "Reused edge number")
    run("bench move", *cli, "features", "outline", guide / "renumbered.json", "--move-edge", stop,
        "74", "-o", guide / "located-cli.json")
    require((guide / "located-cli.json").read_bytes() == (guide / "located.json").read_bytes(),
            "CLI selected wrong stop")
    run("bench stale", *cli, "features", "outline", guide / "reselected.json", "--move-edge", stop,
        "76", "-o", guide / "invalid-stop.json", expected=2)
    require(not (guide / "invalid-stop.json").exists(), "Retired stop accepted")
    run("bench check", *cli, "features", "check", guide / "reselected.zip", "--against", guide / "reselected.json")
    source = bundle / "examples/clearance.features.json"
    for stage in ("top", "side"):
        target = guide / (stage + "-cli.json")
        run("outline " + stage, *cli, "features", "outline", source, "--loop",
            bundle / ("examples/clearance." + stage + ".json"), "-o", target)
        require(target.read_bytes() == (guide / (stage + ".json")).read_bytes(), "Sketch history mismatch")
        source = target
    edges = json.loads(run("inspect side", *cli, "features", "plan", source))["revision_edges"]
    ref = edges[3]["ref"]
    edited = guide / "access-cli.json"
    run("move edge", *cli, "features", "outline", source, "--move-edge", ref, "118", "-o", edited)
    require(edited.read_bytes() == (guide / "access.json").read_bytes(), "Edge edit mismatch")
    stale = guide / "stale.json"
    run("reject stale edge", *cli, "features", "outline", edited, "--move-edge", ref, "110",
        "-o", stale, expected=2)
    require(not stale.exists(), "Stale edit saved")
    run("check outline", *cli, "features", "check", guide / "access.zip", "--against", guide / "access.json")
    saddle = bundle / "examples/saddle.features.json"
    run("invalid taper", *cli, "features", "taper", saddle, "--setbacks", "42", "30", "26", "26",
        "-o", guide / "invalid.json", expected=2)
    require(not (guide / "invalid.json").exists(), "Invalid taper saved")
    run("taper extrusion", *cli, "features", "taper", saddle, "--setbacks", "32", "24", "20", "30",
        "-o", guide / "first-cli.json")
    require((guide / "first-cli.json").read_bytes() == (guide / "first.json").read_bytes(),
            "Taper history mismatch")
    run("check taper export", *cli, "features", "check", guide / "grown.zip")
    sample = bundle / "examples/organizer.features.json"
    require(json.loads(sample.read_bytes()) == json.loads((guide / "organizer.json").read_bytes()),
            "Installed organizer must match the GUI fixture")
    run("diameter link", *cli, "features", "diameter", sample,
        "--share", "cut4", "cut3", "-o", guide / "group-cli.json")
    run("diameter edit", *cli, "features", "diameter", guide / "group-cli.json",
        "--size", "cut4", "8 mm", "-o", guide / "matched-cli.json")
    require((guide / "matched-cli.json").read_bytes() == (guide / "matched.json").read_bytes(),
            "Resizing from the other compartment must produce the same history")
    plate = bundle / "examples/alignment.features.json"
    report = json.loads(run("inspect before linking", *cli, "features", "diameter", plate,
                            "--inspect-link", "cut2", "cut1", expected=1))
    require(report["maximum_mm"] == 9 and len(report["conflicts"]) == 2 and report["stays"] == ["cut3"],
            "Unexpected limit or affected features")
    run("link and resize", *cli, "features", "diameter", plate, "--join-at", "cut2", "cut1", "8 mm",
        "-o", guide / "joined-cli.json")
    require((guide / "joined-cli.json").read_bytes() == (guide / "joined.json").read_bytes(),
            "The atomic link must produce the same history from both entry points")
    # Same files and hashes, false grouping. A volume check cannot catch this.
    wrong = guide / "incorrect-group.zip"
    with zipfile.ZipFile(guide / "joined.zip") as source, zipfile.ZipFile(wrong, "x") as changed:
        for name in source.namelist():
            data = source.read(name)
            if name == "receipt.json":
                claims = json.loads(data)
                group = claims["shared_diameters"]["cut1_diameter"]
                require(group == {"members": ["cut1", "cut2"], "mm": 8}, "Wrong shared size")
                group["members"][1] = "cut3"
                data = json.dumps(claims).encode()
            changed.writestr(name, data)
    run("check shared size", *cli, "features", "check", guide / "joined.zip")
    run("reject incorrect group", *cli, "features", "check", wrong, expected=2)
    run("wall rebuild", *cli, "features", "build", guide / "holder-final.json", "-o", guide / "rebuilt.zip")
    measurements = run("independent wall and organizer STL", sys.executable, "-I", "-S", "-B",
                       ROOT / "tools/wall_readback.py", guide, "--organizer", "--taper", "--outline", "--bench", "--jaws", "--transfer", "--dimensions", "--splice")
    print(measurements.decode("ascii").strip(), flush=True)
    for stage, expected in (("c", 0), ("b", 1)):
        report = json.loads(run("compare fixture " + stage, *cli, "features", "check", guide / f"guide-{stage}.zip",
                                "--against", guide / "guide-history.json", expected=expected))
        require(report["matches"] == (stage == "c") and len(report["changed_stl_rims"]) == expected * 4,
                "Installed geometry comparison")
    tray = bundle / "examples/tray.features.json"
    require(tray.read_text("utf8") == (ROOT / "examples/tray.features.json").read_text("utf8"),
            "Tray missing or stale")
    output = run("installed GUI tray", python, "-I", "-B", "-X", "utf8",
                 ROOT / "tools/feature_acceptance.py", "--installed", packages,
                 "--tray", tray, "--out", out / "tray")
    require(b"PASS tray edit" in output, "Tray session")
    if WIN:
        run("refuse foreign uninstall", uninstall[0], "--remove", old, expected=4)
        run("refuse newer uninstall", remove[0], "--remove", current, expected=4)
    sentinel = current / "keep.json"
    sentinel.write_bytes(b'{"user":"synthetic"}')
    result = out / "features.zip"
    run("feature build", *cli, "features", "build", ROOT / "examples/case.features.json", "-o", result)
    run("feature integrity", *cli, "features", "check", result)
    changed = sha256(result.read_bytes()).hexdigest()
    run("remove candidate", *uninstall)
    require(not cli[0].exists() and sentinel.read_bytes() == b'{"user":"synthetic"}', "User file preservation")
    run("verify prior installation", *verify)
    run("rollback startup", *start)
    run("rollback read", *first, "check", project)
    run("remove baseline", *remove)
    require(not first[0].exists() and sha256(project.read_bytes()).hexdigest() == original
            and sha256(result.read_bytes()).hexdigest() == changed, "Rollback file integrity")
    require(sha256((paired/"split.json").read_bytes()).hexdigest() == pair_hash, "Lost v16 history on rollback")
    print("PASS side-by-side switch and rollback", original, changed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--fetch-baseline", action="store_true")
    args = parser.parse_args()
    exercise(args.out.resolve(), args.cache.resolve(strict=True), args.fetch_baseline)
