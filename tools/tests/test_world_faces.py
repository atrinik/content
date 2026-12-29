import copy
import unittest

from tools.world_conversion import ConversionError, faces


TABLE = {
    "own": [{"animation": "thelra_bo", "map": "/town/a", "at": [2, 3], "proto": "mage", "name": "Bo"}],
    "groups": [
        {
            "proto": "guard", "faces": ["guard", "guard_2", "guard_3"], "women": ["guard_2"],
            "men": ["Captain Tom"], "nameless": ["Guard"], "instead": {"guard_2": "guard_3"},
        }
    ],
}
LOOKS = {name: {"image": f"{name}.131"} for name in ("thelra_bo", "guard_2", "guard_3")}
PATH = "planes/overworld/layers/0/1_-1.jsonc"


def spawns(x, y, proto, **fields):
    return {"at": [x, y], "proto": "spawn_point", "inventory": [{"proto": proto, "fields": fields}]}


class FacesTest(unittest.TestCase):
    def setUp(self):
        self.table = copy.deepcopy(TABLE)
        # The map begins at 34, -30, which is 2, 2 in its chunk.
        self.objects = [
            spawns(4, 5, "mage", name="Bo", level=3),
            {"at": [4, 5], "proto": "tree"},
            spawns(2, 2, "guard"),
            spawns(3, 2, "guard", level=9),
            spawns(3, 3, "guard", name="Guard"),
            spawns(5, 3, "guard", name="Captain Tom"),
        ]
        self.maps = [{"path": "/town/a", "plane": "overworld", "layer": 0, "at": [34, -30], "size": [24, 24]}]
        self.documents = {
            "classic-maps.json": {"maps": self.maps},
            "defs/proto/guard.jsonc": {"id": "guard", "fields": {"is_male": True}},
            PATH: {"objects": self.objects},
        }

    def add(self):
        before = copy.deepcopy(self.documents)
        added = faces.add(self.documents, self.table, LOOKS)
        self.assertEqual(self.documents, before)
        return added

    def refuses(self, words):
        with self.assertRaisesRegex(ConversionError, words):
            self.add()

    def test_people_get_their_looks(self):
        added = self.add()
        self.assertEqual(added.report, {"guard": 1, "guard_2": 1, "guard_3": 2, "thelra_bo": 1})
        self.assertEqual(added.documents.keys(), {PATH})
        bo, tree, first, second, third, tom = added.documents[PATH]["objects"]
        self.assertEqual(
            bo["inventory"][0]["fields"],
            {"name": "Bo", "level": 3, "animation": "thelra_bo", "image": "thelra_bo.131"},
        )
        self.assertEqual([tree, first], self.objects[1:3])
        self.assertEqual(
            second["inventory"][0]["fields"],
            {"level": 9, "animation": "guard_2", "image": "guard_2.131", "is_female": True, "is_male": False},
        )
        self.assertEqual(third["inventory"][0]["fields"]["animation"], "guard_3")
        # He would be a woman by his place.
        self.assertEqual(
            tom["inventory"][0]["fields"], {"name": "Captain Tom", "animation": "guard_3", "image": "guard_3.131"}
        )

    def test_who_has_a_look_already_keeps_it(self):
        self.objects.append(spawns(6, 2, "guard", animation="guard_royal"))
        self.assertEqual(self.add().documents[PATH]["objects"][-1], self.objects[-1])

    def test_whoever_is_in_the_table_has_to_be_there(self):
        self.objects[0]["inventory"][0]["fields"]["name"] = "Bob"
        self.refuses("not there: .'thelra_bo'")
        self.objects[0]["inventory"][0]["fields"]["name"] = "Bo"
        self.objects.append(self.objects[0])
        self.refuses("thelra_bo is twice")
        self.objects.pop()
        self.objects.pop()
        self.refuses("not there: .'Captain Tom'")

    def test_a_new_name_has_to_be_looked_at(self):
        self.objects.append(spawns(6, 2, "guard", name="Bob Smith"))
        self.refuses("Bob Smith is new")

    def test_a_look_has_to_exist_and_belongs_to_one(self):
        self.table["own"].append({**self.table["own"][0], "at": [9, 9]})
        self.refuses("have the same look")
        self.table["own"] = [{**self.table["own"][0], "animation": "thelra_nobody"}]
        self.refuses("thelra_nobody is not in people.json")

    def test_a_square_is_in_one_map(self):
        self.maps.append({**self.maps[0], "path": "/town/b"})
        self.refuses("2 maps are at")

    def test_the_real_table_has_all_new_looks(self):
        table, looks = faces.by_hand(), faces.looks_by_hand()
        own = {who["animation"] for who in table["own"]}
        self.assertEqual(own, {name for name in looks if name.startswith("thelra_")})
        (guards,) = table["groups"]
        self.assertLessEqual(set(guards["faces"]), looks.keys())
        women = {name for name in guards["faces"] if looks[name]["figure"] == "woman"}
        self.assertEqual(set(guards["women"]), women)
        # Whoever is a man in the talks gets a man's look instead of each woman's.
        self.assertEqual(guards["instead"].keys(), women)
        self.assertFalse(women & set(guards["instead"].values()))
        self.assertLessEqual(set(guards["instead"].values()), set(guards["faces"]))


if __name__ == "__main__":
    unittest.main()
