from unittest import TestCase

from forge import catalog, features, feature_history as h
from forge.projects import decode, encode, sha


class FeatureTransactions(TestCase):
    def setUp(self):
        self.case = h.derived_case()
        self.initial = h.History.first(self.case)

    def test_units_driver_and_freeze(self):
        case = h.edit(self.case, {"thickness": "0.4 cm"})
        solved = features.compile_design(case)["solved"]
        self.assertEqual((solved["height"]["mm"], solved["offset"]["mm"]), (50, 16))
        frozen = h.edit(case, {"height": None})
        self.assertEqual(h.edit(frozen, {"thickness": 3})["driver"]["params"]["height"], 50)
        for change in ({"thickness": "=height"}, {"height": "=length*width"},
                       {"height": 20}, {"pitch_x": "5 kg"}, {"bad": 4}, {"thickness": "18 cm"}):
            with self.subTest(change=change), self.assertRaises(catalog.DesignError):
                h.edit(self.case, change)
        self.assertEqual(h.History.first(self.case), self.initial)

    def test_dependencies_and_repeated_cut(self):
        plate = features.plate()
        pocket, tag = h.append(plate, "pocket", None, dict(x=24, y=16, length=72, width=48, depth=5))
        hole = dict(x=45, y=30, diameter=4)
        a, _ = h.append(pocket, "hole", tag, hole)
        with self.assertRaises(features.Conflict):
            h.append(a, "hole", tag, hole)
        b, _ = h.append(a, "hole", tag, {**hole, "x": 65})
        self.assertEqual(len(features.compile_design(b)["reference"]["bores"]), 2)
        with self.assertRaises(catalog.DesignError):
            h.remove(b, 3)
        self.assertEqual(h.remove(h.remove(h.remove(b, 5), 4), 3), plate)
        with self.assertRaises(features.Conflict):
            h.append(a, "hole", "missing", hole)

    def test_hidden_invalid_history_and_branch(self):
        a = self.initial.change(h.edit(self.case, {"thickness": 4}))
        b = a.move(-1).change(h.edit(self.case, {"thickness": 3.5}))
        self.assertEqual(h.History.unpack(b.pack()), b)
        self.assertNotEqual(b, a)
        self.assertEqual(b.move(-1).move(1), b)
        self.assertEqual(h.History.unpack(features.dumps(self.case)), self.initial)
        data = decode(b.pack())
        data.pop("sha256")
        ops = data["revisions"][0]["features"]
        ops[-1]["id"] = ops[0]["id"]
        with self.assertRaises(catalog.DesignError):
            h.History.unpack(encode({**data, "sha256": sha(encode(data))}))

    def test_offset_array_within_pocket(self):
        plate, tag = h.append(features.plate(), "pocket", None, dict(x=24, y=16, length=72, width=48, depth=5))
        params = h.suggested_cut(plate, tag, True)
        self.assertEqual((params["x"], params["y"]), (42, 28))
        result, _ = h.append(plate, "array", tag, params)
        self.assertEqual(len(features.compile_design(result)["reference"]["bores"]), 4)

    def test_array_conflicts(self):
        settings = dict(x=10, y=10, diameter=5, pitch_x=12, pitch_y=10)
        plate, _ = h.append(features.plate(), "array", "base", settings, 3, 2)
        self.assertEqual(len(features.compile_design(plate)["reference"]["bores"]), 6)
        with self.assertRaises(features.Conflict):
            h.edit(plate, {"cut1_pitch_y": "4mm"})
