"""将同一份核验台账发布为 Markdown 与自包含 HTML。"""
from collections import Counter
from html import escape
from pathlib import Path

from .agents import SUPPORTED, CONFLICT, INSUFFICIENT


def block(kind, title, data):
    return dict(kind=kind, title=title, data=data)


def pages(case, report):
    s = []
    financial = case["finance"]
    bridge = report["bridge"]
    ledger = report["ledger"]
    counts = Counter(c["status"] for c in ledger)
    findings = []
    if bridge:
        old, new = financial["periods"]
        findings.append(f'{new["year"]} 年四足机器人销售收入 {new["revenue"]/10000:.2f} 亿元，销量 {new["units"]:,} 台，均价同比变动 {bridge["asp_growth"]:+.2f}%。'
                        f'销量变动贡献 {bridge["volume"]/10000:+.2f} 亿元，均价变动贡献 {bridge["price"]/10000:+.2f} 亿元。[{financial["source"]}]')
        findings.append("工业巡检客户的采购情况仍需按终端客户核对。品类销售增长尚无法回答复购问题。")
    else:
        findings.append(case["question"])
    rows = [
        ("资料来源", [case["basis"]+case["note"]]),
        ("投资命题", [case["vision"]]),
        ("团队", [case["team"]+(f' [{case["team_source"]}]' if case["team_source"] else "")]),
        ("业务概况", findings+[case["market"]]),
    ]
    if case["competitors"]:
        comparables = "、".join(p[0] for p in case["competitors"])
        rows.append(("竞争格局", [comparables+"可作为同类平台对照。实地测试需统一路线、负载和电池配置。"]))
    rows.extend([
        ("股东与董事会", [case["governance"]+(f' [{case["governance_source"]}]' if case["governance_source"] else "")]),
        ("重点尽调事项", [r["next"] for r in report["risks"][:2]] or ["核对原始资料及本轮审批范围。"]),
        ("交易条款", [case["terms"]+(f' [{case["terms_source"]}]' if case["terms_source"] else "")]),
    ])
    front = [block("brief", "", rows)]
    s.append(("INVESTMENT MEMORANDUM",case["company"]+"："+case["division"],case["question"],front))
    analysis = []
    if bridge:
        old,new = financial["periods"]
        analysis.append(block("table",f'主营业务口径的四足产品 [{financial["source"]}]',(["指标",f'{old["year"]} 年',f'{new["year"]} 年',"变动"],[
            ["销售收入（万元）",f'{old["revenue"]:,.2f}',f'{new["revenue"]:,.2f}',f'{bridge["revenue_growth"]:+.2f}%'],
            ["销量（台）",f'{old["units"]:,}',f'{new["units"]:,}',f'{bridge["unit_growth"]:+.2f}%'],
            ["均价（万元/台）",f'{bridge["asp"][0]:.2f}',f'{bridge["asp"][1]:.2f}',f'{bridge["asp_growth"]:+.2f}%'],
            ["占主营业务收入",f'{old["share"]:.2f}%',f'{new["share"]:.2f}%',f'{bridge["share_change"]:+.2f} 个百分点']])))
        analysis.append(block("table","收入变动拆解（亿元）",(
            ["上年收入","销量影响","均价影响","本年收入"], [[
                f'{old["revenue"]/10000:.2f}',f'{bridge["volume"]/10000:+.2f}',
                f'{bridge["price"]/10000:+.2f}',f'{new["revenue"]/10000:.2f}']])))
        analysis.append(block("note","计算口径","用收入除以销量取得未舍入均价。销量效应按上年均价计算，均价效应按本年销量计算。混合均价同时受型号结构和成交价影响。"))
    if report["payback"]:
        cfg, pb = case["scenario"],report["payback"]
        analysis.append(block("text","巡检站点的成本假设",
            f'设一个站点投入 {cfg["investment"]/10000:g} 万元，每年 {cfg["runs"]} 次任务，每次可节省 {cfg["labor"]} 元，每年另付运维费 {cfg["opex"]/10000:g} 万元。只有实际免去人工并通过验收的任务计入节省。上述参数仅用于情景测算。'))
        analysis.append(block("table","买方回收期敏感性",(["有效替代率","年度净节省","静态回收期"],[
            [f'{r["rate"]:g}%',f'{r["net"]/10000:.2f} 万元',f'{r["years"]:.2f} 年' if r["years"] is not None else "无法回收"] for r in pb["rows"]])))
        analysis.append(block("scenario",f'{cfg["years"]} 年回本门槛',dict(cfg=cfg,pb=pb)))
    if analysis:
        s.append(("ECONOMICS","销售增长与单站回收期" if bridge else "商业假设与信息缺口",
              "销售数据取自发行人披露，单站回收期按假设采购成本测算。" if bridge else "核对付费场景与底层假设。",analysis))
    summary = "，".join(f"{counts[state]} 项{state}" for state in (SUPPORTED,CONFLICT,INSUFFICIENT))
    checks = [block("text","",f"共 {len(ledger)} 项，{summary}。")]
    checks.append(block("ledger","主张核验底稿",ledger))
    if case["competitors"]:
        checks.append(block("table","同类巡检平台",(["平台","公开信息","同场核验要求"],[
            [r[0],r[1]+" ["+r[3]+"]",r[2]] for r in case["competitors"]])))
    checks.append(block("note","核验规则","对标条件包括"+"；".join(report["benchmark_lens"])+"。不同工况的观测单独列示。"))
    s.append(("EVIDENCE REVIEW","技术与商业主张核验","编号对应研究委托书中的原句。",checks))
    end = []
    if report["risks"]:
        end.append(block("table","尽调分工",(["责任组","需要取得的原始材料"],[
            [r["owner"]+" / "+r["id"],r["next"]] for r in report["risks"]])))
    end.append(block("sources","资料索引",case["sources"]))
    if report["search"]:
        for group in report["search"]:
            end.append(block("leads",group["service"]+" · "+group["state"],group["results"]))
    model = report["deliberation"]
    end.append(block("note","会议议程","、".join(model["agenda"])+"。"+(f'优先核实 {model["review_id"]}。{model["question"]}' if model["question"] else "")))
    if report["changes"]:
        end.append(block("table","与上次运行的差异",(["主张","变动前","变动后"],[[v["id"],describe(v["before"]),describe(v["after"])] for v in report["changes"]])))
    end.append(block("note","审批状态","本报告供立项讨论。投资评级与交易审批由投委会另行决定。"))
    s.append(("DILIGENCE & SOURCES","尽调安排与参考资料","",end))
    return s


def describe(entry):
    return entry["status"]+" "+",".join(entry["refs"]) if entry else "无此项"


def ledger_row(c):
    refs = "、".join(c["observed"]) or "无同口径证据"
    if c["related"]:
        refs += "；相关但口径不同："+"、".join(c["related"])
    return [c["id"], c["text"], c["status"], refs]


def scenario_text(data):
    cfg, pb = data["cfg"],data["pb"]
    return (f'有效替代率须达到 {pb["threshold"]:.2f}%。门槛 =（初始投入 ÷ 目标年限 + 年运维费）÷（年任务数 × 每次可节省金额）。'
            '用实际排班和接管日志复核这一比例。模型忽略税、残值和资金时间价值。')


def expanded(b):
    k,d=b["kind"],b["data"]
    if k=="ledger":
        return "table",(["ID","原始主张","结论","证据"],[ledger_row(c) for c in d])
    if k=="scenario":
        return "text",scenario_text(d)
    return k,d


def markdown(case, sections):
    lines = [f'# {case["company"]}投资备忘录',case["edition"]+"　"+case["fund"]]
    for _,title,sub,blocks in sections:
        lines.extend(["","## "+title,sub])
        for b in blocks:
            k,d=expanded(b)
            if b["title"]:
                lines.extend(["","### "+b["title"]])
            if k=="brief":
                for label, paragraphs in d:
                    lines.extend(["", "### "+label, "", "\n\n".join(paragraphs)])
            elif k=="table":
                cols,rows=d
                for row in [cols,["---"]*len(cols),*rows]:
                    lines.append("| "+" | ".join(str(x).replace("|","\\|") for x in row)+" |")
            elif k=="sources":
                lines.extend(f'- {v["id"]}　'+(f'[{v["name"]}]({v["url"]})' if v["url"] else v["name"])+f'，{v["loc"]}。{v["note"]}' for v in d)
            elif k=="leads":
                lines.extend(f'- 待核验线索 [{v["title"]}]({v["url"]})' for v in d)
            else:
                lines.append(d)
    return "\n".join(lines)+"\n"


def html_block(b):
    e=lambda x:escape(str(x),quote=True)
    k,d=b["kind"],b["data"]
    head="<h3>"+e(b["title"])+"</h3>" if b["title"] else ""
    if k=="brief":
        rows = (f'<tr><th scope="row">{e(label)}</th><td>'+
                ''.join(f'<p>{e(p)}</p>' for p in paragraphs)+'</td></tr>'
                for label, paragraphs in d)
        return '<table class="brief"><tbody>'+''.join(rows)+'</tbody></table>'
    if k=="scenario":
        cfg=d["cfg"]
        return '<aside>'+head+'<b>'+e(scenario_text(d))+'</b><div class="interactive" data-cost="'+e(cfg["investment"])+'" data-runs="'+e(cfg["runs"])+'" data-labor="'+e(cfg["labor"])+'" data-opex="'+e(cfg["opex"])+'"><label>调整有效替代率 <input type="range" min="0" max="100" value="75"></label><output></output></div></aside>'
    table_class = ""
    if k=="ledger":
        table_class = ' class="ledger"'
        k,d=expanded(b)
    if k=="table":
        cols,rows=d
        def row_html(row, tag):
            return '<tr>'+''.join(f'<{tag}>'+e(cell)+f'</{tag}>' for cell in row)+'</tr>'
        if cols[-1] in ("变动","本年收入","静态回收期"):
            table_class = ' class="numbers"'
        elif cols[0]=="责任组":
            table_class = ' class="assignments"'
        return head+'<table'+table_class+'><thead>'+row_html(cols,"th")+'</thead><tbody>'+''.join(row_html(r,"td") for r in rows)+'</tbody></table>'
    if k=="sources":
        items=[]
        for v in d:
            name=e(v["name"])
            if v["url"]:
                name='<a href="'+e(v["url"])+'">'+name+'</a>'
            items.append('<div class="src"><em>'+e(v["id"])+'</em><div><b>'+name+'</b>　<small>'+e(v["loc"])+'</small><p>'+e(v["note"])+'</p></div></div>')
        return head+''.join(items)
    if k=="leads":
        return head+'<ul>'+''.join('<li><a href="'+e(v["url"])+'">'+e(v["title"])+'</a>（待核验）</li>' for v in d)+'</ul>'
    return '<div class="'+e(k)+'">'+head+'<p>'+e(d)+'</p></div>'


def html(case, sections):
    style=(Path(__file__).parent/"report.css").read_text("utf-8")
    sections_html=[]
    for n,(_,title,subtitle,blocks) in enumerate(sections,1):
        heading = f'<h1>{escape(title)}</h1>' if n==1 else f'<h2>{escape(title)}</h2>'
        description = f'<p class="sub">{escape(subtitle)}</p>' if subtitle else ""
        sections_html.append(f'<section id="p{n}"><header><span>投资备忘录</span><span>{escape(case["company"])}　{escape(case["edition"])}</span></header><main>{heading}{description}'+
            ''.join(html_block(b) for b in blocks)+f'</main><footer><span>{escape(case["fund"])}　投委会讨论稿</span><span>{n} / {len(sections)}</span></footer></section>')
    script="""document.querySelectorAll('.interactive').forEach(box=>{
      const el=box.querySelector('input'), out=box.querySelector('output'), a=box.dataset;
      function refresh(){const v=Number(el.value),net=a.runs*a.labor*v/100-a.opex;
        out.textContent=v+'%　年净节省 '+(net/10000).toFixed(2)+' 万元　'+(net>0?'回收期 '+(a.cost/net).toFixed(2)+' 年':'无法回收');}
      el.addEventListener('input',refresh);refresh();});"""
    return '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+escape(case["company"])+'投资备忘录</title><style>'+style+'</style><body>'+''.join(sections_html)+'<script>'+script+'</script></body></html>'

