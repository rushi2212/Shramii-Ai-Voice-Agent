import unittest
from demo import simulate, CASES, ORIGINAL, WAIT, ROOT
from agents import rules, retrieve, Details
import json


class RepairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.schedule = simulate()

    def check_review(self,i,word):
        row = self.rows[i-1]
        self.assertTrue(row["human"])
        self.assertIn(word,row["reason"])

    def test_01_invalid(self):
        self.check_review(1,"Invalid")
        self.assertEqual(self.rows[0]["key"],"7")

    def test_02_no_answer(self):
        self.check_review(2,"No answer")

    def test_03_reversal(self):
        self.check_review(3,"unavailable")
        self.assertEqual(self.rows[2]["action"],"release")

    def test_04_vague(self):
        self.check_review(4,"uncertain")

    def test_05_full(self):
        self.check_review(5,"full")

    def test_06_hazard(self):
        self.check_review(6,"Urgent")

    def test_07_price(self):
        self.check_review(7,"don't have")
        self.assertEqual(self.rows[6]["source"],"unknown")

    def test_08_stop(self):
        self.assertTrue(self.rows[7]["suppress"])
        self.assertFalse(simulate(blocked={8})[0][7]["transcript"])

    def test_schedule(self):
        self.assertEqual(self.rows[8]["action"],"book")
        self.assertEqual(self.rows[9]["action"],"cancel")
        self.assertEqual(len({r[:2] for r in self.schedule}),10)
        self.assertEqual({r[2] for r in self.schedule if r[3]=="standby"},{11,12})
        self.assertEqual(len(WAIT),4)

    def test_reschedule(self):
        rows, slots = simulate([("3","Fan noisy, Lake Road, 3 pm")]+CASES[1:])
        self.assertEqual(rows[0]["action"],"book")
        self.assertIn(("15",1),[r[1:3] for r in slots])

    def test_faq(self):
        self.assertIn("299",retrieve("What is the inspection fee?")[1])
        self.assertIsNone(retrieve("Total repair cost?"))

    def test_training(self):
        lines = (ROOT/"samples.jsonl").read_text(encoding="utf8").splitlines()
        self.assertEqual(len(lines),10)
        for line in lines:
            item = json.loads(line)
            self.assertEqual(Details.model_validate(item["output"]),rules(item["input"]))
