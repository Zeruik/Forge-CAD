import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from forge import catalog, features as f, feature_history as h, outline, ports, sketch_linear as sk
from forge.splice import splice


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def request(doc, **kwargs):
    return dict(revision=f.compile_design(doc)["fingerprint"], **kwargs)


def edge(doc, index):
    return outline.edge_table(f.compile_design(doc))[index]["ref"]


class TwinPorts(unittest.TestCase):
    def setUp(self):
        self.base = f.loads((EXAMPLES / "desk.features.json").read_bytes())
        self.recipe = json.loads((EXAMPLES / "desk.ports.json").read_bytes())
        self.pair = ports.apply(self.base, self.recipe)
        self.rules = self.recipe["rules"]

    def test_driven_and_independent(self):
        spec = f.compile_design(self.pair)
        self.assertEqual(spec["ports"]["x_y_d_mm"]["port_left"], [66, 48, 24])
        self.assertAlmostEqual(spec["plan"]["volume"], 8*(18000-108*14-226*math.pi))
        outer = self.base["sketch"]["rules"][:]
        outer[1], outer[4] = "E2 = 21 cm", "E3 - E5 = 20"
        wide = sk.apply(self.pair, outer)
        updated = f.compile_design(wide)
        self.assertEqual(updated["ports"]["x_y_d_mm"], {"port_left": [81, 42, 24], "port_right": [129, 42, 16]})
        self.assertEqual(updated["reference"]["bores"]["cut1__r1c2"], spec["reference"]["bores"]["cut1__r1c2"])
        self.assertEqual(updated["reference"]["owners"]["port_left"], "outline")
        self.assertEqual(f.loads(f.dumps(wide)), wide)
        linked = self.rules[:3]+["DR = DL", "DL = 2 cm"]
        linked.reverse()
        pair = ports.apply(wide, request(wide, rules=linked))
        self.assertEqual(f.compile_design(pair)["ports"]["x_y_d_mm"]["port_right"], [129, 42, 20])

    def test_diagnostics(self):
        for rules, code in ((self.rules[:-1], "free"), (self.rules+["L = 66"], "redundant"),
                            (self.rules+["L = 69"], "conflict"), (["Y - E2 = 2"], "axis"),
                            (["L + R = E4 + E4"], "reference"), (["Y - E99 = 1"], "reference"),
                            (["DL = 24"]*13, "limit"), (["DL = 2**3"], "syntax"),
                            (["DL = 2\n"], "syntax"), (["DL = 1/0"], "syntax"),
                            (self.rules[:4]+["DR = 41"], "diameter"),
                            (["L = 90", "R = 86"]+self.rules[2:], "order")):
            with self.subTest(code=code), self.assertRaises(sk.ConstraintError) as err:
                ports.apply(self.base, request(self.base, rules=rules))
            self.assertEqual(err.exception.code, code)
        self.assertNotIn("ports", self.base)

    def test_failure_atomicity(self):
        before = f.dumps(self.pair)
        for rows in (self.rules[:1]+["R - L = 20"]+self.rules[2:],
                     self.rules[:2]+["Y = 84"]+self.rules[3:],
                     ["L = 12", "R = 90", "Y = 12", "DL = 8", "DR = 8"]):
            with self.assertRaises(catalog.DesignError):
                ports.apply(self.pair, request(self.pair, rules=rows))
        with self.assertRaises(sk.ConstraintError):
            ports.apply(self.pair, self.recipe)
        with self.assertRaises(sk.ConstraintError):
            f.compile_design(dict(self.pair, ports=dict(self.pair["ports"], format="unknown")))
        with self.assertRaises(sk.ConstraintError):
            ports.apply(self.pair, request(self.pair, rules=self.rules, remove=True))
        self.assertEqual(f.dumps(self.pair), before)

    def test_split_remaps_and_merge_refuses_consumer(self):
        # The left end of the ledge becomes two spans. Bind the second explicitly.
        split = splice(self.pair, dict(mode="split", ref=edge(self.pair, 4), keep="last",
                                       offset="12", width="10", depth="6"))
        self.assertEqual(split["ports"]["rules"][:3],
                         ["L + R = E4 + E10", "R - L = 48", "Y - E9 = -38"])
        self.assertEqual(f.compile_design(split)["ports"]["x_y_d_mm"],
                         f.compile_design(self.pair)["ports"]["x_y_d_mm"])
        self.assertEqual(splice(split, dict(mode="merge", ref=edge(split, 4), keep="last")), self.pair)
        changed = split["ports"]["rules"][:]
        changed[2] = "Y - E7 = -32"
        other = ports.apply(split, request(split, rules=changed))
        with self.assertRaises(sk.ConstraintError) as err:
            splice(other, dict(mode="merge", ref=edge(other, 4), keep="last"))
        self.assertEqual(err.exception.rows, (2,))

    def test_redo_and_recovery_isolation(self):
        removed = ports.apply(self.pair, request(self.pair, remove=True))
        self.assertEqual(removed, self.base)
        prior = h.History.first(self.base)
        sequence = prior.change(self.pair).change(removed)
        undone = sequence.move(-2)
        self.assertEqual(json.loads(undone.pack())["format"], h.V10)
        self.assertEqual(h.History.unpack(undone.pack()).move(2), sequence)
        with TemporaryDirectory() as directory:
            store = h.Checkpoints(Path(directory))
            old = Path(directory) / "features.v9.0.2.0rc10.current.json"
            old.write_bytes(prior.pack())
            self.assertEqual(store.read(), (None, False))
            store.update(undone)
            store.update(sequence)
            store.latest.write_bytes(b"{")
            self.assertEqual(store.read(), (undone, True))
            store.clear()
            self.assertEqual(old.read_bytes(), prior.pack())
