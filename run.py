"""从项目根运行 python run.py --help。每次运行只创建一个新的输出目录。"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
from uuid import uuid4

from silicondue.agents import compare_runs, extract, red_team, validate_sources, verify
from silicondue.compose import html, markdown, pages
from silicondue.metrics import payback, price_volume
from silicondue.model import deliberate, local_chat, replay_receipt
from silicondue.intake import from_prose
from silicondue.research import search_web

ROOT = Path(__file__).resolve().parent

def load(path):
    return json.loads(Path(path).read_text("utf-8-sig"))

def dumps(data):
    return json.dumps(data,ensure_ascii=False,indent=2)+"\n"

def compile_case(path, mode="snapshot", model=None, previous=None, raw=None):
    path=Path(path)
    case=load(path)
    sector=case["sector"]
    if not sector.isidentifier():
        raise ValueError("赛道名错误")
    pack_path=ROOT/"packs"/(sector+".json")
    pack=load(pack_path)
    brief_path=(path.parent/case["materials"]).resolve()
    if not brief_path.is_relative_to(path.parent.resolve()):
        raise ValueError("材料须位于案例目录内")
    brief_path=Path(raw) if raw else brief_path
    brief=brief_path.read_text("utf-8-sig")
    if raw:
        claims,intake=from_prose(brief,case["contracts"],model,local_chat)
    else:
        claims=extract(brief,case["contracts"])
        intake={"method":"带编号材料","unit":"Markdown 行号"}
    findings=search_web(case["search"],pack) if mode=="live" else []
    bridge, computed=price_volume(case["finance"])
    facts=case["observations"]+computed
    sources=validate_sources(case,facts)
    ledger=[verify(c,facts,sources) for c in claims]
    risks=red_team(ledger,pack)
    decision=deliberate(ledger,risks,model)
    def digest(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()
    report=dict(schema=1,company=case["company"],sector=sector,mode=mode,
                model=model,approval="待人工签批",as_of=case["basis"],
                inputs={p.name:digest(p) for p in (path,brief_path,pack_path)},
                source_register=case["sources"],benchmark_lens=pack["lens"],intake=intake,search=findings,ledger=ledger,risks=risks,
                bridge=bridge,payback=payback(case["scenario"]),deliberation=decision,
                handoffs=[["Researcher","外部资料",len(sources)],["Extractor","主张",len(claims)],
                          ["Verifier","核验",len(ledger)],["RedTeam","补件",len(risks)],
                          ["Composer","待审批备忘录",1]])
    report["changes"]=compare_runs(previous,report)
    return case,report

def publish(case,report,destination):
    destination=Path(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    if destination.exists():
        raise FileExistsError("输出目录已存在，请选择新的运行目录："+str(destination))
    stage=Path(tempfile.mkdtemp(prefix=".partial-",dir=destination.parent))
    try:
        sections=pages(case,report)
        for name,body in (("memo.md",markdown(case,sections)),("memo.html",html(case,sections)),("audit.json",dumps(report))):
            (stage/name).write_text(body,"utf-8")
        stage.rename(destination)
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    return destination

def main():
    p=argparse.ArgumentParser(description="芯鉴：由双源材料生成可审计的投委会讨论稿")
    p.add_argument("--case",type=Path,default=ROOT/"cases/unitree/case.json")
    p.add_argument("--mode",choices=["snapshot","live"],default="snapshot",help="归档快照或联网补充候选线索")
    inference=p.add_mutually_exclusive_group()
    inference.add_argument("--model",help="本机 Ollama 模型名或 llama:别名（llama.cpp 端口 18765）")
    inference.add_argument("--replay",action="store_true",help="对相同的宇树编号样本离线复演已归档的模型交接")
    p.add_argument("--raw",type=Path,help="可选自由文本，模型选句或离线逐句保留")
    p.add_argument("--previous",type=Path,help="同一标的上次运行的 audit.json")
    p.add_argument("--out",type=Path,help="新的输出目录")
    a=p.parse_args()
    dest=a.out or ROOT/"runs"/(datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+uuid4().hex[:6])
    try:
        case,report=compile_case(a.case,a.mode,a.model,load(a.previous) if a.previous else None,a.raw)
        if a.replay:
            receipt=load(ROOT/"evidence/local-model.json")["runs"][0]
            report["deliberation"]=replay_receipt(report,receipt)
            report["model"]=receipt["model"]
        report["run_utc"]=datetime.now(timezone.utc).isoformat(timespec="seconds")
        print(publish(case,report,dest))
    except (OSError,ValueError,KeyError,ArithmeticError,TypeError) as exc:
        p.exit(2,"运行中止："+str(exc)+"\n")

if __name__=="__main__":
    main()

