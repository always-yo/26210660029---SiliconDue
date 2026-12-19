"""确定性计算。基本财务单位为万元，巡检回收期模型的货币单位为元。"""
from decimal import Decimal, ROUND_HALF_UP

def dec(value):
    number = Decimal(str(value))
    if not number.is_finite():
        raise ValueError("数值必须为有限数")
    return number

def rounded(value, digits=2):
    return float(value.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP))

def price_volume(finance):
    if not finance:
        return None, []
    previous, current = finance["periods"]
    if current["year"] != previous["year"] + 1:
        raise ValueError("同比必须使用相邻完整年度")
    r0, r1 = [dec(p["revenue"]) for p in (previous, current)]
    q0, q1 = [dec(p["units"]) for p in (previous, current)]
    if min(r0, r1, q0, q1) <= 0 or any(q != int(q) for q in (q0, q1)):
        raise ValueError("价量桥要求正收入与正整数销量")
    a0, a1 = r0 / q0, r1 / q1
    volume, price = (q1-q0)*a0, (a1-a0)*q1
    if abs(volume + price - (r1-r0)) > dec("0.000001"):
        raise ArithmeticError("价量桥未勾稽")
    growth = (a1/a0-1)*100
    bridge = dict(revenue_growth=rounded((r1/r0-1)*100), asp_growth=rounded(growth),
                  unit_growth=rounded((q1/q0-1)*100), volume=rounded(volume),
                  price=rounded(price), net=rounded(r1-r0), asp=[rounded(a0),rounded(a1)],
                  share_change=rounded(dec(current["share"])-dec(previous["share"])))
    def fact(metric, value, unit):
        return dict(source=finance["source"], metric=metric, scope=finance["scope"],
                    unit=unit, value=str(value), bound="exact")
    return bridge, [fact("quad_revenue", r1, "万元"), fact("asp_growth", growth, "%")]

def payback(config):
    if not config:
        return None
    cost, runs, labor, opex, years = [dec(config[k]) for k in
                                      ("investment", "runs", "labor", "opex", "years")]
    if min(cost, runs, labor, years) <= 0 or opex < 0:
        raise ValueError("回收期模型参数越界")
    gross = runs * labor
    rows = []
    for v in config["utilization"]:
        u = dec(v)
        if not 0 <= u <= 1:
            raise ValueError("有效替代率须在 0 和 1 之间")
        net = gross*u-opex
        rows.append(dict(rate=rounded(100*u,1), net=rounded(net), years=rounded(cost/net) if net>0 else None))
    return dict(threshold=rounded(100*(cost/years+opex)/gross,2), rows=rows)

