"""Native workbench and offline CLI. All entry points use the same worker."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .catalog import DesignError
from .delivery import check_bundle, export, receipt
from .jobs import JobError, Runner
from .plugins import compile_design, manifest
from .projects import Timeline, encode, read_limited


def _print(obj):
    sys.stdout.buffer.write(encode(obj, pretty=True))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="forge-cad", description="Forge • offline parametric CAD")
    parser.add_argument("--version", action="version", version="Forge " + __version__)
    commands = parser.add_subparsers(dest="command")
    gui = commands.add_parser("gui", help="launch the native workbench (default)")
    gui.add_argument("file", nargs="?", type=Path)
    gui.add_argument("--language", choices=["en", "zh"])
    gui.add_argument("--private", action="store_true", help="disable session recovery and task log")
    gui.add_argument("--self-test", action="store_true", help="start the workbench privately and verify a sample without showing a window")
    gui.add_argument("--feature-copies", action="store_true",
                     help="review closed feature recovery and save full copies without starting an editor")
    gui.add_argument("--portable", action="store_true", help="use a local data directory next to the embedded runtime")
    commands.add_parser("plugins", help="list the built-in tool registry")
    proposal = commands.add_parser("plan", help="review a proposal without building it")
    proposal.add_argument("text")
    proposal.add_argument("--base", type=Path)
    proposal.add_argument("-o", "--out", type=Path, help="write a new design JSON file")
    build = commands.add_parser("build", help="approve, build and export an explicitly chosen design")
    build.add_argument("file", type=Path)
    build.add_argument("-o", "--out", type=Path, required=True, help="new .zip, .step, .stl or .json")
    check = commands.add_parser("check", help="check bundle file digests without extraction")
    check.add_argument("file", type=Path)
    from . import graph_cli
    graph_cli.register(commands)
    features = commands.add_parser("features", help="inspect, build or check an experimental feature design")
    features.add_argument("action", choices=["plan", "build", "check", "outline", "taper", "diameter",
                                             "review", "probe", "rc2-copy", "rc3-copy", "rc12-copy"],
                          help="review checks the complete native timeline, formulas and datums. "
                               "rc12-copy checks all revisions and keeps undo/redo. "
                               "rc2-copy and rc3-copy freeze constraints and omit history")
    features.add_argument("file", type=Path)
    binding = features.add_mutually_exclusive_group()
    binding.add_argument("--center-hole", metavar="ID", help="plan/build: bind both axes to host center")
    binding.add_argument("--move-pocket", nargs=3, metavar=("ID", "X", "Y"),
                         help="plan/build only: move pocket and its holes to absolute X Y")
    binding.add_argument("--fit-pocket", nargs=5, metavar=("ID", "X", "Y", "L", "W"),
                         help="plan/build: move and resize a pocket with its holes in one edit")
    binding.add_argument("--release-pocket", metavar="ID",
                         help="plan/build: remove pocket, freeze its layouts and keep bores through plate")
    binding.add_argument("--adopt-pocket", nargs=5, metavar=("X", "Y", "L", "W", "DEPTH"),
                         help="plan/build: cut a pocket around complete bore groups and freeze their layouts")
    binding.add_argument("--impact", type=Path, metavar="PROPOSED",
                         help="plan: show cable layout dependencies and changes without saving")
    binding.add_argument("--routing", type=Path, help="outline: replace routing from revisioned JSON (v16 requires companion or explicit null)")
    binding.add_argument("--ports", type=Path, help="outline: twin circles from revision and rules JSON")
    binding.add_argument("--splice", type=Path, help="outline: split or merge a dimensioned edge using a JSON request")
    binding.add_argument("--dimensions", type=Path, help="outline: JSON with a rules array for this sketch")
    binding.add_argument("--fit-row", nargs=9, metavar=("REF1", "POS1", "REF2", "POS2", "ID", "X", "Y", "PITCH", "N"),
                         help="outline: move both locating edges and one independent base row together")
    binding.add_argument("--mark-guide", metavar="REF", help="outline: designate guide B after stop A")
    binding.add_argument("--move-pair", nargs=4, metavar=("REF1", "POS1", "REF2", "POS2"),
                         help="outline: set A and B together in either order")
    binding.add_argument("--mark-stop", metavar="REF", help="outline: bind a new stop to a current edge ref")
    binding.add_argument("--move-edge", nargs=2, metavar=("REF", "POSITION"),
                         help="outline: current features plan edge ref and absolute X or Y")
    binding.add_argument("--loop", type=Path, help="outline: closed CCW orthogonal XY list in mm (JSON)")
    binding.add_argument("--setbacks", nargs=4, metavar=("LOWER_X", "LOWER_Y", "UPPER_X", "UPPER_Y"),
                         help="taper: cut the two right corners of the base sketch, save a new history")
    binding.add_argument("--inspect-link", nargs=2, metavar=("ID", "WITH"),
                         help="diameter: report fixed-center conflicts without changing the file")
    binding.add_argument("--join-at", nargs=3, metavar=("ID", "WITH", "MM"),
                         help="diameter: link and set receiving group diameter in one revision")
    binding.add_argument("--share", nargs=2, metavar=("ID", "WITH"), help="diameter: join the other group")
    binding.add_argument("--detach", nargs=1, metavar="ID", help="diameter: make this group independent")
    binding.add_argument("--size", nargs=2, metavar=("ID", "MM"), help="diameter: resize all linked groups")
    binding.add_argument("--reviewed", metavar="SOURCE_SHA256",
                         help="review: copy exactly this reviewed input to a new native history with -o")
    binding.add_argument("--against", type=Path, metavar="REFERENCE",
                         help="review: full histories. check: ZIP and rebuild. probe: second design.")
    features.add_argument("--edits", type=Path, metavar="MENU.json",
                          help="probe only: compare finite dimension edits without saving or building")
    features.add_argument("-o", "--out", type=Path, help="new ZIP for build or new JSON for diameter edits or compatibility copies")
    args = parser.parse_args(argv)
    try:
        if args.command in (None, "gui"):
            copies = getattr(args, "feature_copies", False)
            if copies and (args.file or args.private or args.self_test):
                parser.error("--feature-copies cannot open a project or run with --private or --self-test")
            from .app import launch
            return launch(getattr(args, "language", None), getattr(args, "file", None),
                          getattr(args, "private", False), getattr(args, "portable", False),
                          self_test=getattr(args, "self_test", False), feature_copies=copies)
        if args.command == "features":
            from .features import execute
            if args.reviewed is not None and args.action != "review":
                parser.error("Use --reviewed only with features review")
            if args.action == "probe":
                if not args.against or not args.edits or args.out:
                    parser.error("Use features probe LEFT --against RIGHT --edits MENU.json without -o")
                from .edit_response import probe
                report = probe(args.file, args.against, args.edits)
                _print(report)
                return report["exit"]
            if args.edits is not None:
                parser.error("Use --edits only with features probe")
            if args.impact:
                if args.action != "plan" or args.out:
                    parser.error("Use features plan ORIGINAL --impact PROPOSED without -o")
                from .impact import compare
                from .feature_history import History, LIMIT
                _print(compare(*(History.unpack(read_limited(p, LIMIT)).current for p in (args.file, args.impact))))
                return 0
            if args.ports or args.routing:
                if args.action != "outline" or not args.out:
                    parser.error("Use features outline with --ports or --routing and -o NEW.json")
                from .projects import decode
                from .feature_history import save_sketch
                if args.routing:
                    from .routing import apply
                else:
                    from .ports import apply
                payload = decode(read_limited(args.ports or args.routing, 8192), 8192)
                _print(save_sketch(args.file, args.out, payload, apply))
                return 0
            if args.splice:
                if args.action != "outline" or not args.out:
                    parser.error("Use features outline with --splice and -o NEW.json")
                from .projects import decode
                from .feature_history import save_sketch
                from .splice import splice
                payload = decode(read_limited(args.splice, 4096), 4096)
                _print(save_sketch(args.file, args.out, payload, splice))
                return 0
            if args.dimensions:
                if args.action != "outline" or not args.out:
                    parser.error("Use features outline with --dimensions and -o NEW.json")
                from .projects import decode
                from .feature_history import save_sketch
                from .sketch_linear import apply
                payload = decode(read_limited(args.dimensions, 16384), 16384)
                if set(payload) != {"rules"}:
                    parser.error("Expected a JSON object containing only rules")
                _print(save_sketch(args.file, args.out, payload["rules"], apply))
                return 0
            if args.fit_row:
                if args.action != "outline" or not args.out:
                    parser.error("Use features outline with --fit-row and -o NEW.json")
                from .feature_history import save_sketch, fit_row
                _print(save_sketch(args.file, args.out, args.fit_row, fit_row))
                return 0
            if args.mark_guide is not None or args.move_pair:
                if args.action != "outline" or not args.out:
                    parser.error("Use features outline with --mark-guide or --move-pair and -o NEW.json")
                from .feature_history import save_sketch, mark_guide, move_pair
                if args.move_pair:
                    _print(save_sketch(args.file, args.out, args.move_pair, move_pair))
                else:
                    _print(save_sketch(args.file, args.out, args.mark_guide, mark_guide))
                return 0
            if args.mark_stop is not None:
                if args.action != "outline" or not args.out:
                    parser.error("Use features outline with --mark-stop REF -o NEW.json")
                from .feature_history import save_sketch, mark_stop
                _print(save_sketch(args.file, args.out, args.mark_stop, mark_stop))
                return 0
            if args.move_edge:
                if args.action != "outline" or not args.out:
                    parser.error("Use features outline with --move-edge REF POSITION -o NEW.json")
                from .feature_history import save_sketch, move_edge
                _print(save_sketch(args.file, args.out, args.move_edge, move_edge))
                return 0
            if args.loop or args.action == "outline":
                if not args.loop or args.action != "outline" or not args.out:
                    parser.error("Use features outline with --loop LOOP.json -o NEW.json")
                from .feature_history import save_sketch, set_outline
                from .features import decode
                loop = decode(read_limited(args.loop, 8192), 8192)
                if set(loop) != {"points_mm"}:
                    parser.error("Expected {points_mm: [[x,y], ...]} with explicit closure")
                points = loop["points_mm"]
                _print(save_sketch(args.file, args.out, points, set_outline))
                return 0
            if args.setbacks or args.action == "taper":
                if not args.setbacks or args.action != "taper" or not args.out:
                    parser.error("Use features taper with --setbacks LX LY UX UY -o NEW.json")
                from .feature_history import save_sketch
                _print(save_sketch(args.file, args.out, args.setbacks))
                return 0
            if args.inspect_link:
                if args.action != "diameter" or args.out:
                    parser.error("Use features diameter --inspect-link without -o")
                from .diameters import inspect_link
                from .features import compile_design as compile_features
                from .feature_history import History, LIMIT
                report = inspect_link(compile_features(History.unpack(read_limited(args.file, LIMIT)).current),
                                      *args.inspect_link)
                _print(report)
                return 1 if report["conflicts"] else 0
            for action in ("share", "join_at", "detach", "size"):
                edit = getattr(args, action)
                if edit:
                    if args.action != "diameter" or not args.out:
                        parser.error("Use features diameter with -o NEW.json")
                    from .diameters import save
                    _print(save(args.file, args.out, action, edit))
                    return 0
            if args.action == "diameter":
                parser.error("Choose --inspect-link, --join-at, --share, --detach or --size")
            if args.action == "review":
                if any(v is not None for v in (args.move_pocket, args.center_hole, args.release_pocket,
                                                args.adopt_pocket, args.fit_pocket)):
                    parser.error("Use geometry edits with plan or build")
                from .native_review import run
                report = run(args.file, out=args.out, reviewed=args.reviewed, against=args.against)
                _print(report)
                return 0 if report.get("comparison", {}).get("matches", True) else 1
            if args.against is not None:
                if args.action != "check" or args.out is not None:
                    parser.error("--against requires features check without --out")
                from .feature_compare import compare
                from .feature_history import History, LIMIT
                doc = History.unpack(read_limited(args.against, LIMIT)).current
                with Runner() as runner:
                    result = compare(args.file, doc, runner.build(doc))
                _print(result)
                return 0 if result["matches"] else 1
            _print(execute(args.action, args.file, args.out, move=args.move_pocket, center=args.center_hole,
                           release=args.release_pocket, adopt=args.adopt_pocket, fit=args.fit_pocket))
        elif args.command == "graph":
            _print(graph_cli.run(args))
        elif args.command == "plugins":
            _print({"plugins": manifest()})
        elif args.command == "plan":
            from .intent import parse
            from .projects import atomic_write
            base = Timeline.open(args.base).current if args.base else None
            proposal = compile_design(parse(args.text, base))
            if args.out:
                if args.out.suffix.lower() != ".json":
                    parser.error("the proposal must be a .json file")
                atomic_write(args.out, encode(proposal["design"], pretty=True))
            _print(proposal)
        elif args.command == "build":
            if args.out.exists() or args.out.is_symlink():
                raise FileExistsError()
            if args.out.suffix.lower() not in (".zip", ".step", ".stp", ".stl", ".json"):
                parser.error("choose .zip, .step, .stp, .stl or .json")
            timeline = Timeline.open(args.file)
            with Runner() as runner:
                product = runner.build(timeline.current)
                digest = export(args.out, timeline, product)
            _print({"sha256": digest, "timings": product.timings, "receipt": receipt(timeline, product)})
        elif args.command == "check":
            timeline, _ = check_bundle(read_limited(args.file, 32 << 20))
            _print({"digests_match": True, "design_sha256": timeline.fingerprint,
                    "scope": "Archive integrity only. No geometry recheck or signature authentication."})
        return 0
    except DesignError as exc:
        print(exc.en, file=sys.stderr)
    except FileExistsError:
        print("File exists. Specify an unused output name.", file=sys.stderr)
    except JobError as exc:
        print(f"CAD task failed ({exc.code}) {exc.detail}", file=sys.stderr)
    except (ValueError, OSError):
        print("Invalid file, unreadable data or unwritable destination.", file=sys.stderr)
    except KeyboardInterrupt:
        print("Cancelled.", file=sys.stderr)
        return 130
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
