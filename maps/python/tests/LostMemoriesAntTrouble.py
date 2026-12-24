import os
import runpy
import unittest
from unittest import mock

import Atrinik
import Merchant
from Interface import Interface
from InterfaceQuests import lost_memories
from QuestManager import QuestManager
from tests import TestSuite


MAPS_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
INTERFACES = os.path.join(MAPS_ROOT, "interfaces/quests/lost_memories")
ANGELA_INTERFACE = os.path.join(INTERFACES, "angela_sawthrow.py")
ARVEND_INTERFACE = os.path.join(INTERFACES, "arvend_blessed.py")

ANTS = ["helping_out", "ant_trouble", "the_ants"]
SLAY_QUEEN = ANTS + ["slay_queen"]
BEFRIEND = ANTS + ["befriend"]
REPORT_ANGELA = ANTS + ["report_angela"]
REPORT_ARVEND = ANTS + ["report_arvend"]
ANT_FACTION = "incuna_barn_ants"
HEAD_ARCH = "head_ant_queen"
HEAD_NAME = "incuna barn ant queen head"

# Guidance saved by earlier content revisions, before content#193.
LEGACY_INFO = {
    "the_ants": "Angela the priestess has asked you to deal with the ants "
                "however you see fit, within reason.",
    "slay_queen": "Slay the ant queen under the Incuna Barn to stop the ant "
                  "invasion. [b]OR[/b]",
    "befriend": "Befriend the ants by dropping the calming tonic Angela gave "
                "you near some ants and a source of food (such as straw or "
                "hay).",
}

HEAD_LINK = "Here's the queen's head."
PROPOSED_LINK = "Yes, she proposed to calm the ants."
CALMED_LINK = "The ants have been calmed."
HEAD_REMINDER = "You should bring her head to him at his tavern"


def authored_info(path):
    part = lost_memories
    for uid in path:
        part = part["parts"][uid]
    return part["info"]


class LostMemoriesAntTroubleSuite(TestSuite):
    def setUp(self):
        super().setUp()
        self.inventory = list(activator.inv)
        pl = activator.Controller()
        self.had_faction = ANT_FACTION in pl.factions
        self.faction = pl.factions[ANT_FACTION] if self.had_faction else None
        # The plugin test player's socket never drains, and clearing
        # s_packets does not release its outbound queue allowance, so every
        # packet any suite sends counts against one shared limit. Keep these
        # scenarios from spending it: the stand-in NPCs stay off the map,
        # dialogs are captured below instead of being sent, and quest sounds
        # are silenced.
        self.angela = Atrinik.CreateObject("ranger")
        self.angela.name = "Angela Sawthrow"
        self.arvend = Atrinik.CreateObject("ranger")
        self.arvend.name = "Arvend Blessed"

        sound = mock.patch.object(QuestManager, "sound")
        sound.start()
        self.addCleanup(sound.stop)

    def tearDown(self):
        for npc in (self.angela, self.arvend):
            if npc:
                npc.Destroy()

        self.reset_player()
        super().tearDown()

    def reset_player(self):
        """Drop quest state, rewards and the ant faction this test added."""

        quest_container = activator.Controller().quest_container
        while quest_container.inv:
            quest_container.inv[0].Destroy()

        for obj in list(activator.inv):
            if obj not in self.inventory:
                obj.Destroy()

        pl = activator.Controller()
        if self.had_faction:
            pl.factions[ANT_FACTION] = self.faction
        elif ANT_FACTION in pl.factions:
            del pl.factions[ANT_FACTION]

    def talk(self, path, npc, msg):
        """Run one compiled NPC dialog and return the text and links shown."""

        shown = []

        def capture(dialog):
            # Interface.send shows nothing for an empty, non-restored dialog.
            if not dialog._msg and not dialog._restore:
                return

            shown.append(dialog._msg)
            shown.extend(dialog._links)

        # The bartender's stock is event-object state, which a direct call
        # outside an NPC event does not have; the quest dialog does not use it.
        with mock.patch.object(Interface, "send", new=capture), \
                mock.patch.object(Merchant.Seller, "goods",
                                  new_callable=mock.PropertyMock,
                                  return_value=[]):
            runpy.run_path(path, init_globals={
                "activator": activator,
                "me": npc,
                "msg": msg,
            })
        return "\n".join(shown)

    def talk_angela(self, msg):
        return self.talk(ANGELA_INTERFACE, self.angela, msg)

    def talk_arvend(self, msg):
        return self.talk(ARVEND_INTERFACE, self.arvend, msg)

    def greet_arvend(self):
        """Greet Arvend where his dialog includes the bartender greeting."""

        conversation = self.talk_arvend("hello")
        self.assertIn("Welcome to my tavern", conversation)
        return conversation

    @staticmethod
    def quest():
        return QuestManager(activator, lost_memories)

    @staticmethod
    def status(qm, path):
        return qm.get_quest_status(path)

    @staticmethod
    def part(qm, uid):
        return qm.quest_object.FindObject(name=uid)

    def statuses(self, qm):
        return sorted((obj.name, obj.magic) for obj in qm.quest_object.inv)

    @staticmethod
    def count(archname):
        return sum(
            max(1, obj.nrof) for obj in activator.FindObjects(
                Atrinik.INVENTORY_CONTAINERS, archname=archname
            )
        )

    @staticmethod
    def heads():
        return activator.FindObjects(
            Atrinik.INVENTORY_CONTAINERS, HEAD_ARCH, HEAD_NAME
        )

    def accept_ant_task(self):
        """Reach Angela's task through the authored dialog that starts it."""

        qm = self.quest()
        qm.start("helping_out")
        qm.start(["helping_out", "ant_trouble"])
        qm.start(["helping_out", "ant_trouble", "the_priestess"])
        self.talk_angela("sure")

        qm = self.quest()
        for path in (ANTS, SLAY_QUEEN, BEFRIEND):
            self.assertEqual(Atrinik.QUEST_STATUS_STARTED,
                             self.status(qm, path))
        self.assertEqual(Atrinik.QUEST_STATUS_COMPLETED, self.status(
            qm, ["helping_out", "ant_trouble", "the_priestess"]
        ))
        self.assertEqual(1, self.count("incuna_angelas_tonic"))
        return qm

    def take_head(self):
        """Carry the quest item the barn's ant queen drops."""

        head = activator.CreateObject(HEAD_ARCH)
        head.name = HEAD_NAME
        head.f_quest_item = True
        return head

    def calm_ants(self):
        """Apply the tonic's effects, as maps/python/items does near ants."""

        activator.Controller().factions[ANT_FACTION] = 2000.0
        qm = self.quest()
        qm.start(REPORT_ANGELA)
        qm.complete(BEFRIEND)
        for tonic in activator.FindObjects(
                Atrinik.INVENTORY_CONTAINERS,
                archname="incuna_angelas_tonic"):
            tonic.Destroy()

    def assert_reported_to_sam(self, qm):
        self.assertEqual(Atrinik.QUEST_STATUS_STARTED,
                         self.status(qm, "report_sam"))
        for path in (ANTS, ANTS[:2], ANTS[:1]):
            self.assertEqual(Atrinik.QUEST_STATUS_COMPLETED,
                             self.status(qm, path))

    def test_new_ant_task_explains_both_outcomes_and_the_turn_in(self):
        qm = self.accept_ant_task()

        for path in (ANTS, SLAY_QUEEN, BEFRIEND):
            self.assertEqual(authored_info(path),
                             self.part(qm, path[-1]).msg)

        slay = self.part(qm, "slay_queen").msg
        self.assertNotIn("[b]OR[/b]", slay)
        self.assertIn("Arvend Blessed", slay)
        self.assertIn("Incuna tavern", slay)
        self.assertIn("head", slay)
        self.assertIn("If you already carry her head", slay)
        the_ants = self.part(qm, "the_ants").msg
        self.assertIn("calm them", the_ants)
        self.assertIn("slay their queen", the_ants)
        self.assertIn("or do both", the_ants)

        # Without the head Arvend only hears about the plan.
        conversation = self.greet_arvend()
        self.assertIn(PROPOSED_LINK, conversation)
        self.assertNotIn(HEAD_LINK, conversation)

    def test_combined_outcome_reported_to_angela_first(self):
        """The order from content#193: calm, slay, then Angela, then Arvend."""

        self.accept_ant_task()
        self.calm_ants()
        self.take_head()
        self.assertTrue(self.quest().finished(SLAY_QUEEN))

        conversation = self.talk_angela("resolved")
        self.assertIn("you also calmed the ants", conversation)
        self.assertIn(HEAD_REMINDER, conversation)

        qm = self.quest()
        self.assertEqual(Atrinik.QUEST_STATUS_COMPLETED,
                         self.status(qm, REPORT_ANGELA))
        self.assertEqual(Atrinik.QUEST_STATUS_COMPLETED,
                         self.status(qm, BEFRIEND))
        self.assertEqual(Atrinik.QUEST_STATUS_STARTED,
                         self.status(qm, SLAY_QUEEN))
        self.assertTrue(qm.finished(SLAY_QUEEN))
        self.assertFalse(qm.started("report_sam"))
        self.assertEqual(1, len(self.heads()))

        # The persistent step names the turn-in, not another kill, and the
        # next load of the quest state (any later Lost Memories interaction,
        # such as after a relog) leaves it as it is.
        slay = self.part(qm, "slay_queen")
        self.assertEqual(authored_info(SLAY_QUEEN), slay.msg)
        state = self.statuses(qm)
        reloaded = self.quest()
        self.assertEqual(0, reloaded.refresh_part_info())
        self.assertEqual(state, self.statuses(reloaded))
        self.assertEqual(authored_info(SLAY_QUEEN),
                         self.part(reloaded, "slay_queen").msg)

        conversation = self.greet_arvend()
        self.assertIn(HEAD_LINK, conversation)

        silver = self.count("silvercoin")
        conversation = self.talk_arvend("head")
        self.assertIn("you calmed the ants as well", conversation)
        self.assertEqual(silver + 20, self.count("silvercoin"))
        self.assertEqual([], self.heads())
        qm = self.quest()
        self.assertEqual(Atrinik.QUEST_STATUS_COMPLETED,
                         self.status(qm, SLAY_QUEEN))
        self.assert_reported_to_sam(qm)

        # The turn-in happens once.
        state = self.statuses(qm)
        silver = self.count("silvercoin")
        self.assertNotIn(HEAD_LINK, self.greet_arvend())
        self.talk_arvend("head")
        self.assertEqual(silver, self.count("silvercoin"))
        self.assertEqual(state, self.statuses(self.quest()))

    def test_combined_outcome_reported_to_arvend_first(self):
        self.accept_ant_task()
        self.calm_ants()
        self.take_head()

        silver = self.count("silvercoin")
        conversation = self.talk_arvend("head")
        self.assertIn("you calmed the ants as well", conversation)
        self.assertEqual(silver + 20, self.count("silvercoin"))
        self.assertEqual([], self.heads())
        qm = self.quest()
        self.assertEqual(Atrinik.QUEST_STATUS_COMPLETED,
                         self.status(qm, SLAY_QUEEN))
        self.assertEqual(Atrinik.QUEST_STATUS_STARTED,
                         self.status(qm, REPORT_ANGELA))
        self.assertFalse(qm.started("report_sam"))

        conversation = self.talk_angela("resolved")
        self.assertIn("you also calmed the ants", conversation)
        self.assertNotIn(HEAD_REMINDER, conversation)
        qm = self.quest()
        self.assertEqual(Atrinik.QUEST_STATUS_COMPLETED,
                         self.status(qm, REPORT_ANGELA))
        self.assert_reported_to_sam(qm)

    def test_killing_only_reported_to_arvend_first(self):
        self.accept_ant_task()
        self.take_head()

        silver = self.count("silvercoin")
        conversation = self.talk_arvend("head")
        self.assertNotIn("you calmed the ants as well", conversation)
        self.assertEqual(silver + 15, self.count("silvercoin"))
        qm = self.quest()
        self.assertEqual(Atrinik.QUEST_STATUS_COMPLETED,
                         self.status(qm, SLAY_QUEEN))
        self.assertEqual(authored_info(REPORT_ANGELA),
                         self.part(qm, "report_angela").msg)
        self.assertIn("Angela Sawthrow in the Incuna temple",
                      self.part(qm, "report_angela").msg)

        conversation = self.talk_angela("resolved")
        self.assertIn("killed the ant queen in cold blood", conversation)
        qm = self.quest()
        self.assertEqual(Atrinik.QUEST_STATUS_FAILED,
                         self.status(qm, BEFRIEND))
        self.assertEqual(0, self.count("incuna_angelas_tonic"))
        self.assert_reported_to_sam(qm)

    def test_calmed_then_angered_reported_to_angela_first(self):
        """Fighting through the barn can turn the calmed ants hostile again."""

        self.accept_ant_task()
        self.calm_ants()
        activator.Controller().factions[ANT_FACTION] = -2000.0
        self.take_head()

        conversation = self.talk_angela("resolved")
        self.assertIn("angering them once more", conversation)
        self.assertIn(HEAD_REMINDER, conversation)
        qm = self.quest()
        self.assertEqual(Atrinik.QUEST_STATUS_COMPLETED,
                         self.status(qm, REPORT_ANGELA))
        self.assertEqual(Atrinik.QUEST_STATUS_COMPLETED,
                         self.status(qm, BEFRIEND))
        self.assertEqual(Atrinik.QUEST_STATUS_STARTED,
                         self.status(qm, SLAY_QUEEN))
        self.assertEqual(authored_info(SLAY_QUEEN),
                         self.part(qm, "slay_queen").msg)
        self.assertFalse(qm.started("report_sam"))

        silver = self.count("silvercoin")
        self.assertIn(HEAD_LINK, self.greet_arvend())
        conversation = self.talk_arvend("head")
        self.assertNotIn("you calmed the ants as well", conversation)
        self.assertEqual(silver + 15, self.count("silvercoin"))
        self.assertEqual([], self.heads())
        self.assert_reported_to_sam(self.quest())

    def test_calming_only_offers_no_head_turn_in(self):
        self.accept_ant_task()
        self.calm_ants()

        conversation = self.talk_angela("resolved")
        self.assertIn("didn't kill the queen", conversation)
        self.assertNotIn(HEAD_REMINDER, conversation)
        qm = self.quest()
        self.assertEqual(Atrinik.QUEST_STATUS_FAILED,
                         self.status(qm, SLAY_QUEEN))
        self.assertEqual(Atrinik.QUEST_STATUS_STARTED,
                         self.status(qm, REPORT_ARVEND))
        self.assertEqual(authored_info(REPORT_ARVEND),
                         self.part(qm, "report_arvend").msg)
        self.assertIn("Arvend Blessed in his Incuna tavern",
                      self.part(qm, "report_arvend").msg)

        conversation = self.greet_arvend()
        self.assertIn(CALMED_LINK, conversation)
        self.assertNotIn(HEAD_LINK, conversation)

        copper = self.count("coppercoin")
        self.talk_arvend("calmed")
        self.assertEqual(copper + 50, self.count("coppercoin"))
        self.assert_reported_to_sam(self.quest())

    def test_legacy_active_guidance_is_refreshed_without_state_changes(self):
        """A save from before content#193 in the reported state."""

        self.accept_ant_task()
        self.calm_ants()
        self.take_head()
        self.talk_angela("resolved")

        qm = self.quest()
        # The legacy save still carries the old copies of the guidance.
        self.part(qm, "the_ants").msg = LEGACY_INFO["the_ants"]
        self.part(qm, "slay_queen").msg = LEGACY_INFO["slay_queen"]
        self.part(qm, "befriend").msg = LEGACY_INFO["befriend"]
        state = self.statuses(qm)
        inventory = list(activator.inv)
        silver = self.count("silvercoin")
        faction = activator.Controller().factions[ANT_FACTION]

        current = self.quest()

        self.assertEqual(authored_info(ANTS),
                         self.part(current, "the_ants").msg)
        self.assertEqual(authored_info(SLAY_QUEEN),
                         self.part(current, "slay_queen").msg)
        # Making Friends already ended; it keeps the text it ended with.
        self.assertEqual(LEGACY_INFO["befriend"],
                         self.part(current, "befriend").msg)
        self.assertEqual(state, self.statuses(current))
        self.assertEqual(inventory, list(activator.inv))
        self.assertEqual(1, len(self.heads()))
        self.assertEqual(silver, self.count("silvercoin"))
        self.assertEqual(faction,
                         activator.Controller().factions[ANT_FACTION])
        self.assertEqual(0, self.quest().refresh_part_info())

        # The refreshed record still turns in exactly as before.
        self.assertIn(HEAD_LINK, self.greet_arvend())
        self.talk_arvend("head")
        self.assertEqual(silver + 20, self.count("silvercoin"))
        self.assert_reported_to_sam(self.quest())

    def test_arvend_remembers_how_the_ants_were_dealt_with(self):
        thanks = "Thank you very much for solving the ant issue!"

        self.accept_ant_task()
        self.take_head()
        self.assertNotIn(thanks, self.greet_arvend())
        self.talk_arvend("head")
        self.talk_angela("resolved")
        self.assertEqual(Atrinik.QUEST_STATUS_COMPLETED,
                         self.status(self.quest(), ANTS[:2]))
        self.assertIn(thanks, self.greet_arvend())

        self.reset_player()
        self.accept_ant_task()
        self.calm_ants()
        self.talk_angela("resolved")
        self.talk_arvend("calmed")
        self.assertEqual("Did you not hear me?! Be off!",
                         self.talk_arvend("hello"))

    def test_legacy_terminal_guidance_stays_terminal(self):
        for label in ("completed", "failed"):
            with self.subTest(state=label):
                self.reset_player()
                self.accept_ant_task()
                if label == "completed":
                    self.take_head()
                    self.talk_arvend("head")
                    expected = Atrinik.QUEST_STATUS_COMPLETED
                else:
                    self.calm_ants()
                    self.talk_angela("resolved")
                    expected = Atrinik.QUEST_STATUS_FAILED

                qm = self.quest()
                self.assertEqual(expected, self.status(qm, SLAY_QUEEN))
                self.part(qm, "slay_queen").msg = LEGACY_INFO["slay_queen"]
                state = self.statuses(qm)
                silver = self.count("silvercoin")

                current = self.quest()
                self.assertEqual(LEGACY_INFO["slay_queen"],
                                 self.part(current, "slay_queen").msg)
                self.assertEqual(state, self.statuses(current))
                self.assertNotIn(HEAD_LINK, self.greet_arvend())
                self.talk_arvend("head")
                self.assertEqual(silver, self.count("silvercoin"))
                self.assertEqual(state, self.statuses(self.quest()))


activator = Atrinik.WhoIsActivator()
suites = [
    unittest.TestLoader().loadTestsFromTestCase(LostMemoriesAntTroubleSuite),
]
