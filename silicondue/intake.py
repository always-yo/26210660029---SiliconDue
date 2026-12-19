"""自由文本按原句落档，模型只能挑选句号对应的编号。"""
import re
from .agents import extract

def from_prose(text, contracts, model, chat):
    sentences=[]
    for line in text.splitlines():
        sentences.extend(s.strip() for s in re.findall(r"[^。！？!?]+[。！？!?]?",line) if s.strip())
    if not sentences or len(sentences)>80:
        raise ValueError("自由文本须含 1 至 80 个分句；较长材料请分批审阅")
    numbered={i+1:s for i,s in enumerate(sentences)}
    selected=list(numbered)
    state="逐句保留"
    if model:
        try:
            reply=chat("extractor",numbered,model)
            selected=reply["sentences"]
            if not isinstance(selected,list) or not 1<=len(selected)<=12 or any(type(i) is not int or i not in numbered for i in selected) or len(selected)!=len(set(selected)):
                raise ValueError("分句编号越界")
            state="模型选句"
        except (OSError,KeyError,ValueError,TypeError,IndexError) as exc:
            state="模型故障，逐句保留："+type(exc).__name__
            selected=list(numbered)
    known={c["text"]:c["id"] for c in contracts}
    used=set()
    lines=[]
    for i in selected:
        s=numbered[i]
        key=known.get(s,f"RAW-{i:02}")
        if key in used:
            continue
        used.add(key)
        lines.append(f"- [{key}] {s}")
    claims=extract("\n".join(lines),contracts)
    for claim in claims:
        claim["line"]=next(i for i,s in numbered.items() if s==claim["text"])
    return claims,{"method":state,"all":len(numbered),"selected":selected,"unit":"原文分句序号"}

