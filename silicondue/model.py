"""可选本地模型，同一工作流中的两个相互依赖的模型角色。"""
import json
from pathlib import Path
from urllib.request import Request, urlopen

def local_chat(role, data, model):
    prompt = (Path(__file__).resolve().parents[1]/"prompts"/(role+".txt")).read_text("utf-8")
    if model.startswith("llama:"):
        alias=model.split(":",1)[1]
        if role=="extractor":
            schema={"sentences":{"type":"array","items":{"type":"integer","enum":list(data)},"minItems":1,"maxItems":min(12,len(data))}}
        elif role=="reviewer":
            choices=[r["id"] for r in data if r["status"]!="有据支持"]
            schema={"id":{"type":"string","enum":choices},"question":{"type":"string"}}
        else:
            schema={"agenda":{"type":"array","items":{"type":"string","enum":[r["id"] for r in data["claims"]]},"minItems":1,"maxItems":3}}
        form={"type":"object","properties":schema,"required":list(schema),"additionalProperties":False}
        messages=[{"role":"system","content":prompt},{"role":"user","content":json.dumps(data,ensure_ascii=False)}]
        payload=dict(model=alias,messages=messages,max_tokens=160,temperature=0,
                     response_format={"type":"json_schema","json_schema":{"name":role,"schema":form}})
        req=Request("http://127.0.0.1:18765/v1/chat/completions",data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
        with urlopen(req,timeout=90) as res:
            return json.loads(json.load(res)["choices"][0]["message"]["content"])
    body = dict(model=model,stream=False,format="json",options={"temperature":0},
                messages=[{"role":"system","content":prompt},{"role":"user","content":json.dumps(data,ensure_ascii=False)}])
    req = Request("http://127.0.0.1:11434/api/chat",data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
    with urlopen(req,timeout=90) as res:
        return json.loads(json.load(res)["message"]["content"])

def deliberate(ledger, risks, model=None, chat=local_chat):
    ids = [c["id"] for c in ledger]
    default = list(dict.fromkeys([r["id"] for r in risks[:1]] + ids))[:3]
    result = dict(mode="规则回放",agenda=default,question=None,review_id=None,events=[])
    if not model:
        return result
    result["mode"] = "本地模型"
    compact = [{k:c[k] for k in ("id","text","status","next")} for c in ledger]
    try:
        if risks:
            reply = chat("reviewer",compact,model)
            key, question = reply["id"],reply["question"]
            if key not in {c["id"] for c in risks} or not isinstance(question,str) or not 2<=len(question)<=90 or question[-1] not in "？?":
                raise ValueError("反方输出越界")
            result.update(review_id=key,question=question)
            result["events"].append("reviewer:accepted")
        reply = chat("editor",dict(claims=compact,review=result["question"]),model)
        order = reply["agenda"]
        if not isinstance(order,list) or not 1<=len(order)<=3 or len(set(order))!=len(order) or any(k not in ids for k in order):
            raise ValueError("编辑输出越界")
        result["agenda"] = order
        result["events"].append("editor:accepted")
    except (OSError,KeyError,ValueError,TypeError,IndexError) as exc:
        result.update(mode="模型故障，规则回放",agenda=default,question=None,review_id=None)
        result["events"].append("fallback:"+type(exc).__name__)
    return result

def replay_receipt(report, receipt):
    """仅对同输入、同台账顺序的已接受记录复演，同时重跑输出合同检查。"""
    ids=[c["id"] for c in report["ledger"]]
    if report["inputs"]!=receipt["inputs"] or ids!=receipt["chosen_claims"]:
        raise ValueError("输入版本或台账已变，请重新运行模型")
    trace=receipt["deliberation"]
    if trace["mode"]!="本地模型" or "editor:accepted" not in trace["events"]:
        raise ValueError("记录中没有完整的模型交接")
    def recorded(role, data, model):
        if role=="reviewer":
            return {"id":trace["review_id"],"question":trace["question"]}
        return {"agenda":trace["agenda"]}
    result=deliberate(report["ledger"],report["risks"],receipt["model"],recorded)
    if result["mode"]!="本地模型":
        raise ValueError("已存记录未通过当前模型输出合同")
    result["mode"]="已归档的真实模型输出（离线复演）"
    return result

