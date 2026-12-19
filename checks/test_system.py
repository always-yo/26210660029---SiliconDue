import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from run import ROOT, compile_case, load, publish
from silicondue.agents import CONFLICT, INSUFFICIENT, SUPPORTED, extract, implication, verify, validate_sources
from silicondue.intake import from_prose
from silicondue.metrics import payback, price_volume
from silicondue.model import deliberate, replay_receipt
from silicondue.compose import markdown, pages, html
from checks.rehearse import exercise


class Workflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case,cls.r=compile_case(ROOT/"cases/unitree/case.json")

    def test_six_claim_outcomes(self):
        self.assertEqual([c["status"] for c in self.r["ledger"]],
                         [SUPPORTED,CONFLICT,SUPPORTED,SUPPORTED,INSUFFICIENT,INSUFFICIENT])

    def test_price_volume_reconciliation(self):
        b=self.r["bridge"]
        self.assertAlmostEqual(b["volume"]+b["price"],b["net"],places=1)
        self.assertEqual((b["revenue_growth"],b["asp_growth"],b["share_change"]),(202.60,-6.27,-17.85))

    def test_site_threshold(self):
        self.assertEqual(self.r["payback"]["threshold"],96.67)
        self.assertEqual(self.r["payback"]["rows"][1]["years"],4.44)
        c=dict(self.case["scenario"],utilization=[0])
        self.assertIsNone(payback(c)["rows"][0]["years"])

    def test_declared_period(self):
        c=copy.deepcopy(self.case["finance"])
        c["periods"][0]["year"]-=1
        with self.assertRaises(ValueError):
            price_volume(c)

    def test_lower_bound_not_point(self):
        claim={"op":">","value":5}
        self.assertIsNone(implication({"bound":"gt","value":4},claim))

    def test_different_site_not_proof(self):
        c=self.r["ledger"][-1]
        self.assertEqual(c["refs"],[])
        self.assertEqual(c["related"],["S2"])

    def test_modified_text_invalidates_mapping(self):
        c=extract("- [C01] 营业利润大幅增长。",self.case["contracts"])[0]
        self.assertFalse(c["bound_contract"])
        self.assertEqual(verify(c,[],{})["status"],INSUFFICIENT)

    def test_duplicated_claim_rejected(self):
        with self.assertRaises(ValueError):
            extract("- [C01] A\n- [C01] B",[])

    def test_synthetic_fact_in_real_case_is_rejected(self):
        c=copy.deepcopy(self.case)
        c["sources"][1]["kind"]="合成记录"
        with self.assertRaises(ValueError):
            validate_sources(c,c["observations"])

    def test_disagreeing_sources_return_conflict(self):
        claim=self.case["contracts"][3]
        obs=self.case["observations"][1]
        facts=[obs,dict(obs,value=0)]
        c=verify(dict(claim,bound_contract=True),facts,{"S3":{"kind":"独立研究"}})
        self.assertEqual(c["status"],CONFLICT)
        self.assertIn("相反结果",c["reason"])

    def test_model_invalid_id_is_rejected(self):
        r=deliberate(self.r["ledger"],self.r["risks"],"fixture",chat=lambda *args:{"id":"FAKE","question":"请核对？"})
        self.assertIn("故障",r["mode"])
        self.assertIsNone(r["question"])

    def test_model_handoff(self):
        def fake(role,data,model):
            if role=="reviewer":
                return {"id":"C05","question":"可否提供首单客户的复购记录？"}
            self.assertIn("复购",data["review"])
            return {"agenda":["C05","C01"]}
        r=deliberate(self.r["ledger"],self.r["risks"],"fixture",fake)
        self.assertEqual(r["events"],["reviewer:accepted","editor:accepted"])
        self.assertEqual(r["agenda"][0],"C05")

    def test_replay_requires_same_inputs(self):
        with self.assertRaisesRegex(ValueError,"输入版本"):
            replay_receipt(self.r,{"inputs":{}})

    def test_replay_rechecks_editor_ids(self):
        receipt=dict(inputs=self.r["inputs"],chosen_claims=[c["id"] for c in self.r["ledger"]],
                     model="fixture",deliberation=dict(mode="本地模型",events=["editor:accepted"],
                     review_id="C05",question="能否提供发票？",agenda=["BAD"]))
        with self.assertRaisesRegex(ValueError,"输出合同"):
            replay_receipt(self.r,receipt)

    def test_free_text_preserves_quoted_sentence(self):
        claims,meta=from_prose("请核验。"+self.case["contracts"][1]["text"],self.case["contracts"],
                               "fixture",lambda *args:{"sentences":[2]})
        self.assertEqual(claims[0]["id"],"C02")
        self.assertEqual(meta["selected"],[2])

    def test_model_on_raw_cannot_invent_sources(self):
        claims,meta=from_prose("营收翻倍。",[],"fixture",lambda *args:{"sentences":[999]})
        self.assertFalse(claims[0]["bound_contract"])
        self.assertIn("故障",meta["method"])

    def test_second_pack(self):
        _,r=compile_case(ROOT/"cases/silicon/case.json")
        self.assertEqual(r["sector"],"semiconductor")
        self.assertEqual([c["status"] for c in r["ledger"]],[SUPPORTED,INSUFFICIENT])

    def test_concurrent_or_repeated_publish_preserves_prior_output(self):
        with tempfile.TemporaryDirectory() as td:
            dest=Path(td)/"memo"
            publish(self.case,self.r,dest)
            raw=(dest/"memo.html").read_bytes()
            with self.assertRaises(FileExistsError):
                publish(self.case,self.r,dest)
            self.assertEqual(raw,(dest/"memo.html").read_bytes())

    def test_print_and_markdown_share_claims(self):
        sect=pages(self.case,self.r)
        for text in (markdown(self.case,sect),html(self.case,sect)):
            for c in self.r["ledger"]:
                self.assertIn(c["id"],text)
            self.assertIn("96.67%",text)

    def test_fault_recovery_and_update(self):
        trace=exercise()
        field=next(c for c in trace["update"]["delta"] if c["id"]=="C02")
        self.assertEqual(field["after"]["refs"],["T2"])
        self.assertFalse(trace["retry"]["partial_output"])

