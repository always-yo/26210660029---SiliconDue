"""演练资料更新、网络失败、模型越权和恢复；所有故障注入均显式模拟。"""
import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from run import compile_case,dumps,load,publish
from silicondue.research import search_web

def exercise():
    base=ROOT/"cases/silicon/case.json"
    main=ROOT/"cases/unitree/case.json"
    _,original=compile_case(base)
    case=load(base)
    with (base.parent/"field-log.csv").open(encoding="utf-8") as stream:
        reading=next(csv.DictReader(stream))
    case["sources"].append(dict(id="T2",name="24 小时现场合成记录",kind="合成记录",url="",
                                loc="cases/silicon/field-log.csv 第 2 行",note="合成现场功耗 17 W。"))
    case["observations"].append({k:reading[k] for k in ("metric","scope","value","unit","bound")}|{"source":"T2"})
    with tempfile.TemporaryDirectory() as tmp:
        td=Path(tmp)
        (td/"brief.md").write_bytes((base.parent/"brief.md").read_bytes())
        source=td/"case.json"
        source.write_text(dumps(case),"utf-8")
        _,revised=compile_case(source,previous=original)
        with patch("run.search_web",side_effect=lambda q,p:search_web(q,p,fetch=lambda url:(_ for _ in ()).throw(TimeoutError()))):
            live_case,failure=compile_case(main,"live")
        dest=publish(live_case,failure,td/"offline")
        _,normal=compile_case(main)
        assert failure["ledger"]==normal["ledger"]
        assert all(s["state"]=="不可用，保留快照" for s in failure["search"])
        assert (dest/"memo.html").is_file()
        field_change=next(c for c in revised["changes"] if c["id"]=="C02")
        assert field_change["before"]["status"]=="证据不足"
        assert field_change["after"]["status"]=="与证据冲突"
        damaged=case.copy()
        damaged["observations"]=[dict(case["observations"][0],source="不存在")]
        source.write_text(dumps(damaged),"utf-8")
        try:
            bad_case,bad_report=compile_case(source)
            publish(bad_case,bad_report,td/"retry")
            raise AssertionError("错误输入被接受")
        except ValueError as exc:
            rejected=str(exc)
        assert not (td/"retry").exists()
        source.write_text(dumps(case),"utf-8")
        good_case,good_report=compile_case(source)
        recovered=publish(good_case,good_report,td/"retry")
        return {"run_utc":datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "update":{"dataset":"虚构芯片案例，注入合成现场观测","delta":revised["changes"]},
                "network":{"injection":"两路 fetch 同时抛出 TimeoutError","services":failure["search"],
                           "same_ledger_as_snapshot":True,"memo_written":True},
                "retry":{"rejection":rejected,"partial_output":False,"recovered_files":sorted(p.name for p in recovered.iterdir())}}

if __name__=="__main__":
    print(dumps(exercise()),end="")

