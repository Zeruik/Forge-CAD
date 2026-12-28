"""Review standalone designs, then explicitly rebuild and commit a checked graph."""

from pathlib import Path

from . import graph
from .delivery import export, receipt
from .jobs import Runner
from .plugins import compile_design
from .projects import Timeline, atomic_write, decode, encode, read_limited, sha


def register(commands):
    actions = commands.add_parser("graph", help="experimental parameter graph").add_subparsers(
        dest="action", required=True)
    for name, operand, help_text in (
        ("plan", "edits", "preview edits and write a reversible patch"),
        ("diff", "other", "compare two designs without building"),
        ("apply", "patch", "rebuild before saving a new graph"),
        ("export", None, "rebuild and export a numeric CAD snapshot"),
    ):
        parser = actions.add_parser(name, help=help_text)
        parser.add_argument("design", type=Path)
        if operand:
            parser.add_argument(operand, type=Path)
        if name != "diff":
            parser.add_argument("-o", "--out", type=Path, required=True)
        if name == "apply":
            parser.add_argument("--reverse", action="store_true")


def _read(path):
    return read_limited(path, 32768)


def _estimate(doc):
    return compile_design(graph.flatten(doc))["plan"]["volume"]


def run(args):
    before = graph.loads(_read(args.design))
    if args.action == "diff":
        return graph.make_patch(before, graph.loads(_read(args.other)))
    out = args.out
    if out.exists() or out.is_symlink():
        raise FileExistsError()
    if args.action == "export":
        if out.suffix.lower() not in (".zip", ".step", ".stp", ".stl"):
            raise graph.Error("Choose ZIP, STEP or STL.", "请选择 ZIP、STEP 或 STL。")
        after = before
    else:
        if out.suffix.lower() != ".json":
            raise graph.Error("Choose a new JSON file.", "请选择新的 JSON 文件。")
        if args.action == "plan":
            after = graph.edit(before, decode(_read(args.edits), 32768))
            patch = graph.make_patch(before, after)
            preview = {"stage": "analytical_only", "patch": patch,
                       "dependencies": graph.dependencies(after),
                       "reference_mm3": {"before": _estimate(before), "after": _estimate(after)}}
            atomic_write(out, encode(patch, pretty=True))
            return preview
        after = graph.apply_patch(before, decode(_read(args.patch), 32768), reverse=args.reverse)

    timeline = Timeline.first(graph.flatten(after))
    with Runner() as runner:
        product = runner.build(timeline.current)
    evidence = {"stage": "rebuilt", "action": args.action,
                "graph_sha256": graph.fingerprint(after), "receipt": receipt(timeline, product)}
    if args.action == "export":
        evidence["snapshot_sha256"] = export(out, timeline, product)
    else:
        evidence.update(parent_sha256=graph.fingerprint(before), reverse=args.reverse,
                        changes=graph.diff(before, after))
        data = graph.dumps(after).encode("utf-8")
        if sha(data) != evidence["graph_sha256"]:
            raise ValueError("Graph serialization mismatch")
        atomic_write(out, data)
    return evidence
