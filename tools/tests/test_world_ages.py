import copy
import unittest

from tools.world_conversion import ConversionError, ages


TABLE = {
    "groups": {"child": ["kid"], "teen": ["girl"]},
    "may_carry": {"waypoint": "where they walk"},
}
PROTOS = {
    "kid": {"kind": "monster", "animation": "kid", "image": "kid.131", "loot": "mob_npc"},
    "girl": {"base": "woman", "animation": "girl", "image": "girl.131"},
    "woman": {"kind": "monster", "animation": "woman", "image": "woman.131"},
    "waypoint": {"kind": "waypoint"},
    "sword": {"kind": "weapon", "image": "sword.101"},
    "spawn_point": {"kind": "spawn_point"},
}


class AgesTest(unittest.TestCase):
    def setUp(self):
        self.protos, self.table = copy.deepcopy(PROTOS), copy.deepcopy(TABLE)
        self.drawn = {"kid": {"figure": "child"}}
        self.objects = [
            {"proto": "spawn_point", "inventory": [{"proto": "kid", "inventory": [{"proto": "waypoint"}]}]},
            {"proto": "woman", "inventory": [{"proto": "sword"}]},
        ]

    def add(self):
        documents = {
            f"defs/proto/{name}.jsonc": {"type": "proto", "id": name, "fields": fields}
            for name, fields in self.protos.items()
        }
        documents["planes/overworld/layers/0/0_0.jsonc"] = {"objects": self.objects}
        before = copy.deepcopy(documents)
        changed = ages.add(documents, self.table, self.drawn)
        self.assertEqual(documents, before)
        return changed

    def refuses(self, words):
        with self.assertRaisesRegex(ConversionError, words):
            self.add()

    def test_the_mark_is_new_and_the_loot_is_gone(self):
        changed = self.add()
        self.assertEqual(changed.keys(), {"defs/proto/kid.jsonc", "defs/proto/girl.jsonc"})
        for name, group in (("kid", "child"), ("girl", "teen")):
            fields = changed[f"defs/proto/{name}.jsonc"]["fields"]
            before = {key: value for key, value in self.protos[name].items() if key != "loot"}
            self.assertEqual(fields, {**before, "age_group": group})

    def test_whoever_looks_like_a_child_is_one(self):
        self.protos["imp"] = {"kind": "monster", "animation": "kid", "image": "imp.131"}
        self.refuses("imp looks like a child")
        self.protos["imp"] = {"kind": "monster", "base": "girl", "animation": "imp", "image": "imp.131"}
        self.refuses("imp is made from a child")
        del self.protos["imp"]
        self.objects[1]["fields"] = {"animation": "girl"}
        self.refuses("woman in .* looks like a child or a teen, but is none")
        self.objects[1]["fields"] = {"image": "kid.151"}
        self.refuses("woman in .* looks like a child or a teen, but is none")

    def test_nobody_has_anything_to_win_from_a_child(self):
        kid = self.objects[0]["inventory"][0]
        for held in (kid["inventory"], kid["inventory"][0].setdefault("inventory", [])):
            held.append({"proto": "sword"})
            self.refuses(r"kid in .* may not carry \['sword'\]")
            held.pop()
        kid["fields"] = {"loot": "treasure"}
        self.refuses(r"kid in .* may not carry \['loot'\]")
        del kid["fields"]
        self.add()
        self.protos["woman"]["loot"] = "mob_npc"
        self.refuses("girl may not have loot")
        del self.protos["woman"]["loot"]
        self.protos["kid"]["carries"] = [{"proto": "sword"}]
        self.refuses("kid may not have carries")

    def test_everybody_has_a_look_for_their_age(self):
        # A teen may have the picture of an adult, but only an animation of their own.
        self.protos["girl"] = {"kind": "monster", "image": "woman.131"}
        girl = {"proto": "girl", "fields": {"animation": "teen_ann", "image": "woman.131"}}
        self.objects.append({"proto": "spawn_point", "inventory": [girl]})
        self.refuses("girl in .* has a look .*: teen_ann")
        self.drawn["teen_ann"] = {"figure": "child"}
        self.refuses("girl in .* has a look .*: teen_ann")
        self.drawn["teen_ann"] = {"figure": "teen", "image": "man.131"}
        self.refuses("teen_ann has another image")
        self.drawn["teen_ann"]["image"] = "woman.131"
        self.add()
        self.objects[1]["fields"] = {"animation": "teen_ann"}
        self.refuses("woman in .* has a look .*: teen_ann")
        self.objects[1]["fields"] = {}
        self.drawn["teen_bob"] = {"figure": "teen"}
        self.refuses(r"nobody has these looks in people.json: \['teen_bob'\]")

    def test_the_table_fits_the_world(self):
        for groups, words in (
            ({"child": ["kid", "boy"]}, "there is no boy"),
            ({"child": ["kid"], "teen": ["kid"]}, "kid is there twice"),
            ({"child": ["sword"]}, "sword is nobody"),
            ({"adult": ["woman"]}, "unknown groups"),
        ):
            with self.subTest(words):
                self.table["groups"] = groups
                self.refuses(words)

    def test_the_real_table(self):
        groups = ages.by_hand()["groups"]
        self.assertEqual({group: len(names) for group, names in groups.items()}, {"child": 12, "teen": 2})


if __name__ == "__main__":
    unittest.main()
