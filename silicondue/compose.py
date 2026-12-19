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
    front = []
    if bridge:
        old, new = financial["periods"]
        front.append(block("kpi","",[
            [f'{new["revenue"]/10000:.2f} 亿',"四足产品收入（人民币）"],
            [f'{new["units"]:,} 台',"四足产品年度销量"],
            [f'{bridge["asp_growth"]:+.2f}%',"同比均价变化"]]))
        direction = "上升" if bridge["unit_growth"]>0 else "下降或持平"
        price = "下降" if bridge["asp_growth"]<0 else "上升或持平"
        front.append(block("call","研究判断",
            f'销量{direction}，品类均价{price}。按整条产品线计算，销量变动对应 {bridge["volume"]/10000:+.2f} 亿元，均价变动对应 {bridge["price"]/10000:+.2f} 亿元。要把品类增长归因于工业巡检客户复购，还需取得分场景、分客户的订单与回款记录。[{financial["source"]}]'))
    else:
        front.append(block("call","研究判断",case["question"]+" 现有材料的适用范围见逐项核验。"))
    front.append(block("table","投委会速览",(["议题","本轮可以采用的判断"],[
        ["投资命题",case["vision"]],["团队与治理",case["team"]+f' [{case["team_source"]}]' if case["team_source"] else case["team"]],
        ["股东与董事会",case["governance"]+(f' [{case["governance_source"]}]' if case["governance_source"] else "")],
        ["交易条件",case["terms"]+(f' [{case["terms_source"]}]' if case["terms_source"] else "")]])))
    front.append(block("text","下一次会议需要解决什么",report["risks"][0]["next"] if report["risks"] else "所有登记命题已核验，负责人仍需确认研究范围与审批结论。"))
    front.append(block("note","资料边界",case["basis"]+" "+case["note"]))
    s.append(("INVESTMENT MEMORANDUM",case["company"]+"："+case["division"],case["question"],front))
    analysis = []
    if bridge:
        old,new = financial["periods"]
        analysis.append(block("table",f'主营业务口径的四足产品 [{financial["source"]}]',(["指标",f'{old["year"]} 年',f'{new["year"]} 年',"变动"],[
            ["销售收入（万元）",f'{old["revenue"]:,.2f}',f'{new["revenue"]:,.2f}',f'{bridge["revenue_growth"]:+.2f}%'],
            ["销量（台）",f'{old["units"]:,}',f'{new["units"]:,}',f'{bridge["unit_growth"]:+.2f}%'],
            ["均价（万元/台）",f'{bridge["asp"][0]:.2f}',f'{bridge["asp"][1]:.2f}',f'{bridge["asp_growth"]:+.2f}%'],
            ["占主营业务收入",f'{old["share"]:.2f}%',f'{new["share"]:.2f}%',f'{bridge["share_change"]:+.2f} 个百分点']])))
        analysis.append(block("bridge","收入变动拆解（亿元）",[
            ["期初收入",old["revenue"]/10000],["销量效应",bridge["volume"]/10000],
            ["均价效应",bridge["price"]/10000],["期末收入",new["revenue"]/10000]]))
        analysis.append(block("note","计算口径","用收入除以销量取得未舍入均价。销量效应按上年均价计算，均价效应按本年销量计算。混合均价同时受型号结构和成交价影响。"))
    if report["payback"]:
        cfg, pb = case["scenario"],report["payback"]
        analysis.append(block("text","客户为何会买第二台？",
            f'设一个站点投入 {cfg["investment"]/10000:g} 万元，每年 {cfg["runs"]} 次任务，每次可节省 {cfg["labor"]} 元，每年另付运维费 {cfg["opex"]/10000:g} 万元。只有实际免去人工并通过验收的任务计入节省。以下均为教学假设，未取得客户报价。'))
        analysis.append(block("table","买方回收期敏感性",(["有效替代率","年度净节省","静态回收期"],[
            [f'{r["rate"]:g}%',f'{r["net"]/10000:.2f} 万元',f'{r["years"]:.2f} 年' if r["years"] is not None else "无法回收"] for r in pb["rows"]])))
        analysis.append(block("scenario",f'{cfg["years"]} 年回本门槛',dict(cfg=cfg,pb=pb)))
    front.append(block("note","市场空间",case["market"]))
    s.append(("ECONOMICS","经营质量与客户回本门槛" if bridge else "商业假设与信息缺口",
              "发行人经营数据与客户侧假设采用两套口径。" if bridge else "核对付费场景与底层假设。",analysis))
    checks = [block("kpi","",[[str(counts[a]),a] for a in (SUPPORTED,CONFLICT,INSUFFICIENT)])]
    checks.append(block("ledger","主张核验底稿",ledger))
    if case["competitors"]:
        checks.append(block("table","竞标时应怎样比",(["平台","公开信息","同场核验要求"],[
            [r[0],r[1]+" ["+r[3]+"]",r[2]] for r in case["competitors"]])))
    checks.append(block("note","核验规则","本赛道核验关注"+"；".join(report["benchmark_lens"])+"。每条主张先匹配指标、范围和单位，再比数值。厂商规格保留其来源属性，客户现场表现另取记录。"))
    s.append(("EVIDENCE REVIEW","哪些主张经得起核验？","原句来自模拟委托书，编号可回查输入与审计记录。",checks))
    end = []
    if report["risks"]:
        end.append(block("table","红队尽调清单",(["责任组","需要取得的原始材料"],[
            [r["owner"]+" / "+r["id"],r["next"]] for r in report["risks"]])))
    end.append(block("sources","外部情报与出处",case["sources"]))
    if report["search"]:
        for group in report["search"]:
            end.append(block("leads",group["service"]+" · "+group["state"],group["results"]))
    model = report["deliberation"]
    end.append(block("note","会议议程",model["mode"]+"。建议讨论顺序为 "+" → ".join(model["agenda"])+"。"+(f'反方提问（待复核） {model["review_id"]}：{model["question"]}' if model["question"] else "")))
    if report["changes"]:
        end.append(block("table","与上次运行的差异",(["主张","变动前","变动后"],[[v["id"],describe(v["before"]),describe(v["after"])] for v in report["changes"]])))
    end.append(block("sign","负责人审批","待人工签署。核对高优先级缺口后，选择补件、进入现场尽调或归档。"))
    s.append(("DILIGENCE & SOURCES","下一轮尽调与签批","客户交付包保留可回访的出处和具体的补件责任。",end))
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
    if k=="kpi":
        return "text","　 /　".join(v+" "+l for v,l in d)
    if k=="bridge":
        return "table",(["项目","亿元"],[[a,f'{n:+.2f}' if i in (1,2) else f'{n:.2f}'] for i,(a,n) in enumerate(d)])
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
            if k=="table":
                cols,rows=d
                for row in [cols,["---"]*len(cols),*rows]:
                    lines.append("| "+" | ".join(str(x).replace("|","\\|") for x in row)+" |")
            elif k=="sources":
                lines.extend(f'- {v["id"]}　'+(f'[{v["name"]}]({v["url"]})' if v["url"] else v["name"])+f'，{v["loc"]}。{v["note"]}' for v in d)
            elif k=="leads":
                lines.extend(f'- 待核验线索 [{v["title"]}]({v["url"]})' for v in d)
            else:
                lines.append(d)
                if k=="sign":
                    lines.append("团队评分 ___ /10　业务评分 ___ /10　处置意见 ______　签批人及日期 ______")
    return "\n".join(lines)+"\n"


def html_block(b):
    e=lambda x:escape(str(x),quote=True)
    k,d=b["kind"],b["data"]
    head="<h3>"+e(b["title"])+"</h3>" if b["title"] else ""
    if k=="kpi":
        return '<div class="kpis">'+''.join('<div><strong>'+e(v)+'</strong><small>'+e(l)+'</small></div>' for v,l in d)+'</div>'
    if k=="scenario":
        cfg=d["cfg"]
        return '<aside>'+head+'<b>'+e(scenario_text(d))+'</b><div class="interactive" data-cost="'+e(cfg["investment"])+'" data-runs="'+e(cfg["runs"])+'" data-labor="'+e(cfg["labor"])+'" data-opex="'+e(cfg["opex"])+'"><label>调整有效替代率 <input type="range" min="0" max="100" value="75"></label><output></output></div></aside>'
    if k=="bridge":
        # Floating columns start at the prior subtotal, so both size and direction are visible.
        cumulative=0
        bars=[]
        scale=max(abs(d[0][1]),abs(d[0][1]+d[1][1]),abs(d[3][1]),0.01)
        for i,(label,v) in enumerate(d):
            base=cumulative if i in (1,2) else 0
            top=base+v
            bars.append(f'<div class="step"><div class="plot"><i class="{"neg" if v<0 else "pos"}" style="bottom:{100*min(base,top)/scale:.3f}%;height:{100*abs(v)/scale:.3f}%"></i></div><b>{v:+.2f}</b><small>{e(label)}</small></div>')
            cumulative=top
        return head+'<div class="bridge">'+''.join(bars)+'</div>'
    if k=="ledger":
        k,d=expanded(b)
    if k=="table":
        cols,rows=d
        def row_html(row, tag):
            return '<tr>'+''.join(f'<{tag}>'+e(cell)+f'</{tag}>' for cell in row)+'</tr>'
        return head+'<table><thead>'+row_html(cols,"th")+'</thead><tbody>'+''.join(row_html(r,"td") for r in rows)+'</tbody></table>'
    if k=="sources":
        items=[]
        for v in d:
            name=e(v["name"])
            if v["url"]:
                name='<a href="'+e(v["url"])+'">'+name+' ↗</a>'
            items.append('<div class="src"><em>'+e(v["id"])+'</em><div><b>'+name+'</b>　<small>'+e(v["loc"])+'</small><p>'+e(v["note"])+'</p></div></div>')
        return head+''.join(items)
    if k=="leads":
        return head+'<ul>'+''.join('<li><a href="'+e(v["url"])+'">'+e(v["title"])+'</a>（待核验）</li>' for v in d)+'</ul>'
    if k=="sign":
        return '<aside>'+head+'<p>'+e(d)+'</p><div class="sign">团队评分 ____ /10　 业务评分 ____ /10　　处置意见 __________<br>签批人 __________________　　日期 __________________</div></aside>'
    if k=="call":
        return '<aside>'+head+'<p>'+e(d)+'</p></aside>'
    return '<div class="'+e(k)+'">'+head+'<p>'+e(d)+'</p></div>'


def html(case, sections):
    style=(Path(__file__).parent/"report.css").read_text("utf-8")
    sections_html=[]
    for n,(tag,title,subtitle,blocks) in enumerate(sections,1):
        sections_html.append(f'<section id="p{n}"><header><b>芯鉴　SiliconDue</b><span>{escape(case["edition"])}　/　IC RESEARCH</span></header><main><div class="over">{escape(tag)}</div><h1>{escape(title)}</h1><div class="sub">{escape(subtitle)}</div>'+
            ''.join(html_block(b) for b in blocks)+f'</main><footer><span>{escape(case["fund"])}　/　投委会讨论稿</span><b>{n:02} / {len(sections):02}</b></footer></section>')
    script="""document.querySelectorAll('.interactive').forEach(box=>{
      const el=box.querySelector('input'), out=box.querySelector('output'), a=box.dataset;
      function refresh(){const v=Number(el.value),net=a.runs*a.labor*v/100-a.opex;
        out.textContent=v+'%　年净节省 '+(net/10000).toFixed(2)+' 万元　'+(net>0?'回收期 '+(a.cost/net).toFixed(2)+' 年':'无法回收');}
      el.addEventListener('input',refresh);refresh();});"""
    return '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+escape(case["company"])+'投资备忘录</title><style>'+style+'</style><body>'+''.join(sections_html)+'<script>'+script+'</script></body></html>'

