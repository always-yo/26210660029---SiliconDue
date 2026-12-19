"""证据编译与核验。主张、出处与可比条件独立建模。"""
import operator
import re
from urllib.parse import urlsplit

from .metrics import dec

SUPPORTED = "有据支持"
CONFLICT = "与证据冲突"
INSUFFICIENT = "证据不足"
OPS = {">":operator.gt, ">=":operator.ge, "<":operator.lt, "<=":operator.le, "=":operator.eq}

def unique(records, field):
    values = [r[field] for r in records]
    if len(values) != len(set(values)):
        raise ValueError("重复字段 " + field)
    return {r[field]:r for r in records}

def extract(brief, contracts):
    catalog = unique(contracts,"id")
    claims = []
    for n, line in enumerate(brief.splitlines(),1):
        if not line.strip().startswith("- "):
            continue
        m = re.fullmatch(r"- \[([A-Za-z0-9_-]+)\]\s+(.+)",line.strip())
        if not m:
            raise ValueError(f"第 {n} 行主张缺少 [ID]")
        key, wording = m.groups()
        known = catalog.get(key)
        if known and known["text"] == wording:
            claims.append(dict(known, line=n, bound_contract=True))
        else:
            claims.append(dict(id=key,text=wording,line=n,bound_contract=False,metric="unmapped",
                               impact="尚待定义检验口径",owner="研究组",next="将原句拆成可检验命题并登记口径。"))
    if not claims:
        raise ValueError("至少需要一条带 ID 的主张")
    unique(claims,"id")
    return claims

def validate_sources(case, facts):
    sources = unique(case["sources"], "id")
    for s in sources.values():
        if not s["loc"].strip() or not s["note"].strip():
            raise ValueError("来源缺少定位或摘要")
        if s["kind"] != "合成记录" and urlsplit(s["url"]).scheme != "https":
            raise ValueError("公开来源须提供 HTTPS 原始链接")
    refs = [f["source"] for f in facts]
    refs.extend(case[x] for x in ("team_source","governance_source","terms_source") if case[x])
    refs.extend(row[3] for row in case["competitors"])
    for ref in refs:
        if ref not in sources:
            raise ValueError(f"未知来源 {ref}")
    for f in facts:
        dec(f["value"])
        if sources[f["source"]]["kind"] == "合成记录" and not case.get("synthetic", False):
            raise ValueError("合成观测只能用于明确标记的教学测试案例")
        if f["bound"] not in ("exact","gt"):
            raise ValueError("未知观测边界")
    return sources

def implication(fact, claim):
    value, target = dec(fact["value"]), dec(claim["value"])
    op = claim["op"]
    if op not in OPS:
        raise ValueError(f"未知比较符 {op}")
    if fact["bound"] == "exact":
        return OPS[op](value,target)
    # 已知 x > value：可推出某些下界，也可排除某些上界。
    if value >= target:
        return op in (">",">=")
    return None

def verify(claim, facts, sources):
    candidates = [f for f in facts if f["metric"] == claim["metric"]]
    comparable = [f for f in candidates if claim["bound_contract"] and
                  (f["scope"],f["unit"])==(claim["scope"],claim["unit"])]
    refs = list(dict.fromkeys(f["source"] for f in comparable))
    outcomes = {implication(f,claim) for f in comparable} - {None}
    if outcomes == {True}:
        state, why = SUPPORTED, "同口径证据满足命题。"
    elif outcomes == {False}:
        state, why = CONFLICT, "同口径数值或事实与命题相反。"
    elif len(outcomes)>1:
        state, why = CONFLICT, "同口径来源给出相反结果，交人工复核。"
    else:
        state = INSUFFICIENT
        why = ("有相关观测，型号、工况、期间或数值边界不足以支持原句。" if candidates
               else "证据库缺少可比记录。")
    notes = [sources[r]["kind"] for r in refs]
    if notes:
        why += " 来源属性：" + "、".join(dict.fromkeys(notes)) + "。"
    readings=[]
    for f in comparable:
        n=dec(f["value"])
        reading=("是" if n==1 else "否") if f["unit"]=="是/否" else (">" if f["bound"]=="gt" else "")+f"{n:,.2f} "+f["unit"]
        readings.append(f["source"]+" · "+reading)
    return dict(claim,status=state,reason=why,refs=refs,observed=readings,
                related=list(dict.fromkeys(f["source"] for f in candidates if f not in comparable)))

def red_team(ledger,pack):
    priority = {name:n for n,name in enumerate(pack["priority"])}
    open_items = [c for c in ledger if c["status"]!=SUPPORTED]
    return sorted(open_items,key=lambda c:(priority.get(c["metric"],999),c["id"]))

def compare_runs(previous, current):
    if not previous:
        return []
    if (previous["company"],previous["sector"])!=(current["company"],current["sector"]):
        raise ValueError("只能对比同标的、同赛道的版本")
    old, new = [unique(d["ledger"],"id") for d in (previous,current)]
    changes = []
    for key in sorted(old.keys()|new.keys()):
        def snapshot(claim):
            return {k:claim.get(k) for k in ("text","status","refs","related","observed")} if claim else None
        before, after = snapshot(old.get(key)), snapshot(new.get(key))
        if before != after:
            changes.append(dict(id=key,before=before,after=after))
    return changes

