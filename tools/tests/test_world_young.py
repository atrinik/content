import copy
import unittest

from tools.world_conversion import ConversionError, ages, young


TABLE = {
    "plane": "overworld",
    "definitions": {"teen_girl": {"kind": "monster"}},
    "talks": {"ann": {"topics": []}, "bea": {"topics": []}},
    "changed": [
        {
            "name": "Ann", "at": [33, -1], "proto": "woman", "becomes": "teen_girl",
            "fields": {"animation": "teen_ann"}, "dialogue": "ann",
        },
    ],
    "new": [
        {
            "name": "Bea", "at": [34, -1], "proto": "teen_girl", "animation": "teen_bea",
            "direction": "west", "faction": "town", "dialogue": "bea",
        },
    ],
}
PATH, ABOVE = (f"planes/overworld/layers/{layer}/1_-1.jsonc" for layer in (0, 1))


class YoungTest(unittest.TestCase):
    def setUp(self):
        self.table = copy.deepcopy(TABLE)
        self.ann = {"proto": "woman", "fields": {"name": "Ann", "level": 3}}
        self.objects = [{"at": [1, 31], "proto": "spawn_point", "inventory": [self.ann]}]
        rows = ["g" * 32] * 32
        self.chunk = {
            "terrain": {"floor": {"palette": {"g": "grass"}, "rows": rows}}, "objects": self.objects,
        }
        self.documents = {
            "defs/proto/grass.jsonc": {"id": "grass", "fields": {"terrain": ["ground"]}},
            "defs/proto/spawn_point.jsonc": {"id": "spawn_point", "fields": {"kind": "spawn_point"}},
            PATH: self.chunk,
        }

    def add(self):
        before = copy.deepcopy(self.documents)
        changed = young.add(self.documents, self.table)
        self.assertEqual(self.documents, before)
        return changed

    def refuses(self, words):
        with self.assertRaisesRegex(ConversionError, words):
            self.add()

    def test_people_change_and_come(self):
        changed = self.add()
        self.assertEqual(
            changed.keys(),
            {"defs/proto/teen_girl.jsonc", "defs/dialogue/ann.jsonc", "defs/dialogue/bea.jsonc", PATH},
        )
        ann, bea = (thing["inventory"][0] for thing in changed[PATH]["objects"])
        self.assertEqual(ann["proto"], "teen_girl")
        self.assertEqual(ann["fields"], {"name": "Ann", "level": 3, "animation": "teen_ann"})
        self.assertEqual(ann["inventory"][0]["fields"]["event"]["dialogue"], "ann")
        self.assertEqual(bea["fields"]["name"], "Bea")
        self.assertEqual(bea["fields"]["faction"], {"name": "town"})
        self.assertEqual(changed[PATH]["objects"][1]["at"], [2, 31])

    def test_who_changes_has_to_be_there(self):
        self.ann["fields"]["name"] = "Anna"
        self.refuses("Ann is not at")
        self.ann["fields"].update(name="Ann", text="Hi!")
        self.refuses("Ann already says something")

    def test_somebody_new_needs_room(self):
        self.objects.append({"at": [2, 31], "proto": "spawn_point"})
        self.refuses("Bea cannot be at .* spawn_point is in the way")
        self.objects.pop()
        self.documents[ABOVE] = self.chunk
        self.refuses("it is under a roof")
        del self.documents[ABOVE]
        self.table["new"][0]["is_inside"] = True
        self.refuses("it has no roof")
        del self.documents[PATH]
        self.refuses("nothing is at 33,-1")

    def test_all_words_are_said_and_nothing_is_there_twice(self):
        self.table["talks"]["cat"] = {}
        self.refuses(r"nobody says it, or it is not there: \['cat'\]")
        del self.table["talks"]["cat"]
        self.documents["defs/dialogue/ann.jsonc"] = {}
        self.refuses("Classic has defs/dialogue/ann.jsonc as well")

    def test_the_real_table(self):
        table = young.by_hand()
        self.assertEqual([len(table[key]) for key in ("changed", "new", "talks")], [5, 5, 6])
        self.assertEqual(set(table["definitions"]), set(ages.by_hand()["groups"]["teen"]))
        for fields in table["definitions"].values():
            self.assertFalse({"attack", "damage", "loot", "carries"} & fields.keys())


if __name__ == "__main__":
    unittest.main()
