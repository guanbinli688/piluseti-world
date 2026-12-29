"""Piluseti 世界：引擎。一步 = 一个月。
状态全部是普通的 dict / list，随机数发生器存在状态里，所以同一份状态算出的未来总是一样。
世界里的政府、政党、领导人、公司、事件全是虚构的；现实数据只用来定开局（收入、财富、物价结构）。
"""
import json
import math
import os
import random

DATA = json.load(open(os.path.join(os.path.dirname(__file__), "data.json"), encoding="utf-8"))
CN = DATA["countries"]
CODES = list(CN)
NAMES = DATA["names"]

SECTORS = ["农业", "制造", "建筑", "服务", "运输", "能源", "科技", "金融"]
# 行业: [(职位, 最低学历, 工资倍数)]
ROLES = {
    "农业": [("农民", 0, .6), ("农技员", 1, .9)],
    "制造": [("工人", 0, .85), ("技术员", 1, 1.1), ("工程师", 2, 1.6)],
    "建筑": [("建筑工人", 0, .9), ("施工主管", 1, 1.2), ("建筑师", 2, 1.6)],
    "服务": [("店员", 0, .7), ("厨师", 0, .85), ("门店经理", 1, 1.15), ("会计", 2, 1.3)],
    "运输": [("司机", 0, .85), ("快递员", 0, .75), ("调度员", 1, 1.0)],
    "能源": [("矿工", 0, 1.1), ("能源工程师", 2, 1.7)],
    "科技": [("测试员", 1, 1.1), ("程序员", 2, 1.9), ("研究员", 3, 2.3)],
    "金融": [("柜员", 1, 1.0), ("客户经理", 2, 1.5), ("分析师", 2, 1.9)],
}
PUBLIC = [("公务员", 2, 1.1, .30), ("教师", 2, .95, .25), ("护士", 1, 1.0, .18), ("医生", 2, 2.1, .12), ("军人", 0, .9, .15)]
SECTOR_MIX = {   # 发达 / 中等 / 低收入 的就业结构
    "old": (2, 15, 7, 30, 8, 3, 8, 7), "rich": (2, 15, 7, 30, 8, 3, 9, 7),
    "mid": (16, 24, 9, 24, 8, 4, 4, 3), "young": (36, 14, 9, 24, 8, 3, 2, 2),
}
AGE_MIX = {   # 0-17, 18-29, 30-44, 45-59, 60-74, 75-90
    "young": (.38, .24, .19, .12, .055, .015), "mid": (.23, .17, .23, .20, .13, .04),
    "rich": (.19, .15, .21, .21, .17, .07), "old": (.12, .11, .19, .22, .22, .14),
}
AGE_BANDS = ((0, 18), (18, 30), (30, 45), (45, 60), (60, 75), (75, 91))
FERT = {"young": 1.7, "mid": 1.0, "rich": .85, "old": .65}
EDU_DIST = {"young": (.50, .34, .13, .03), "mid": (.30, .42, .23, .05), "rich": (.10, .45, .33, .12), "old": (.08, .47, .34, .11)}
EDU_NAME = ("初中及以下", "高中/职校", "本科", "研究生")
OIL_STATES = ("SA", "IR", "IQ", "RU", "AE", "QA", "US", "VE")
NO_WAR = ("TW", "HK")   # 不模拟涉及这两地的战争
STANCES = {
    # 税率加减, 福利倍数, 国防倍数, 公共建设倍数, 关税倾向, 对外强硬
    "增长派": (-.02, .90, 1.0, 1.25, 0, 0),
    "福利派": (.025, 1.20, .90, 1.0, 0, -1),
    "强硬派": (0.0, .95, 1.35, 1.0, 1, 2),
    "改革派": (-.005, 1.0, 1.0, 1.1, -1, 0),
}
PARTY_A = ("民生", "进步", "联合", "自由", "国民", "劳动", "革新", "公民", "团结", "未来")
PARTY_B = ("党", "联盟", "阵线")
FIRM_A = ("远山", "蓝湾", "恒星", "青松", "白鹭", "金桥", "云帆", "北辰", "绿洲", "海岳", "晨光", "长河", "红杉", "极光", "磐石", "鲸落", "麦田", "灯塔", "星河", "竹间")
FIRM_B = {"农业": "农场", "制造": "制造", "建筑": "建设", "服务": "商贸", "运输": "物流", "能源": "能源", "科技": "科技", "金融": "资本"}
GOALS = ("买房", "创业", "移民", "供子女读书", "发财", "安稳度日")
BASE_PRICE = 400.0


def profile(code):
    return CN[code]["ages"]


def surname_first(code):
    return CN[code]["pool"] in ("CN", "JP")


def make_name(rng, code, family=None):
    first, last = (x.split() for x in NAMES[CN[code]["pool"]])
    fam = family or rng.choice(last)
    given = rng.choice(first)
    if CN[code]["pool"] == "CN" and rng.random() < .65:
        given += rng.choice(first)
    if surname_first(code):
        return fam + given, fam
    if not family and rng.random() < .25:
        given = f"{given} {rng.choice('ABCDEFGHJKLMNPRSTVW')}."
    return f"{given} {fam}", fam


def rel_key(a, b):
    return a + "|" + b if a < b else b + "|" + a


def clamp(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


# ================================================================ 创世
def new_person(S, code, age_months, family=None, sex=None):
    rng = S["rng"]
    pid = S["next"]
    S["next"] += 1
    name, fam = make_name(rng, code, family)
    p = {"id": pid, "n": name, "fam": fam, "c": code, "sex": sex or rng.choice("男女"), "age": age_months,
         "edu": 0, "job": "儿童", "emp": 0, "mult": 1.0, "skill": math.exp(rng.gauss(0, .32)),
         "risk": rng.random(), "thrift": rng.random(), "amb": rng.random(), "warm": rng.random(),
         "cash": 0.0, "coin": 0.0, "cost": 0.0, "debt": 0.0, "health": clamp(rng.gauss(88 - max(0, age_months / 12 - 40) * .7, 8), 30, 100),
         "mood": clamp(rng.gauss(62, 10), 20, 95), "sp": 0, "par": [], "kids": [], "fr": [], "goal": "安稳度日",
         "scar": 0.0, "idle": 0, "house": False, "log": [], "inc": 0, "out": {}}
    S["P"][pid] = p
    return p


def pick_goal(rng, p):
    w = [2.0 if not p["house"] else 0, p["amb"] ** 2 * 2.5, .25 + (1 - p["warm"]) * .3,
         1.8 if p["kids"] else 0, p["risk"] ** 2 * 2, .6 + p["thrift"]]
    return rng.choices(GOALS, w)[0]


def diary(S, p, text):
    p["log"].append((S["m"], text))
    del p["log"][:-14]


def new_firm(S, code, sector, owner=0, cash=0.0, prod=None):
    rng = S["rng"]
    fid = S["nextf"]
    S["nextf"] += 1
    first = NAMES[CN[code]["pool"]][1].split()
    stem = rng.choice(FIRM_A) if rng.random() < .65 else rng.choice(first)
    f = {"id": fid, "n": f"{stem}{FIRM_B[sector]}", "c": code, "s": sector, "own": owner, "cash": cash,
         "prod": prod or math.exp(rng.gauss(0, .18)), "staff": [], "rev": 0.0, "profit": 0.0, "born": S["m"], "bad": 0,
         "target": 0}
    S["F"][fid] = f
    return f


def set_job(S, p, firm=None, public=None):
    """给人安排工作。firm: 公司；public: PUBLIC 里的一项"""
    leave_job(S, p)
    if firm:
        roles = [r for r in ROLES[firm["s"]] if r[1] <= p["edu"]] or ROLES[firm["s"]][:1]
        best = max(r[2] for r in roles)
        role = S["rng"].choices(roles, [1 + (r[2] == best) for r in roles])[0]
        p["job"], p["mult"], p["emp"] = role[0], role[2], firm["id"]
        firm["staff"].append(p["id"])
    else:
        p["job"], p["mult"], p["emp"] = public[0], public[2], -1
    p["idle"] = 0


def leave_job(S, p):
    if p["emp"] > 0:
        f = S["F"].get(p["emp"])
        if f and p["id"] in f["staff"]:
            f["staff"].remove(p["id"])
    p["emp"] = 0


def create(seed=1, population=10000, now=0.0):
    rng = random.Random(seed)
    S = {"v": 1, "rng": rng, "m": 0, "t0": now, "next": 1, "nextf": 1, "P": {}, "F": {}, "C": {}, "rel": {}, "wars": {},
         "papers": [], "candles": [], "world": {"oil": 1.0, "food": 1.0, "temp": 1.4, "enso": 0.0, "pandemic": 0, "tech": 0},
         "popgoal": population}
    for i, a in enumerate(CODES):
        for b in CODES[i + 1:]:
            base = DATA["relations"].get(rel_key(a, b), 12)
            S["rel"][rel_key(a, b)] = [float(base), float(clamp(base * .95 + 2, -85, 85))]   # [当前, 长期]
    floor = min(90, population // len(CODES))
    counts = {c: floor for c in CODES}
    for c in rng.choices(CODES, [CN[c]["weight"] for c in CODES], k=population - floor * len(CODES)):
        counts[c] += 1
    for code, n in counts.items():
        _populate(S, code, n)
    wealth = sum(p["cash"] + p["coin"] * BASE_PRICE for p in S["P"].values())
    held = sum(p["coin"] for p in S["P"].values())
    S["market"] = {"price": BASE_PRICE, "pool": held * 1.0, "ma": BASE_PRICE, "fair": BASE_PRICE, "mood": 0.0,
                   "supply": held * 2.0, "wealth0": wealth}
    for code in CODES:
        _new_government(S, code, first=True)
    return S


def _populate(S, code, n):
    rng, v = S["rng"], CN[code]
    prof = profile(code)
    group = []
    for _ in range(n):
        lo, hi = AGE_BANDS[rng.choices(range(6), AGE_MIX[prof])[0]]
        group.append(new_person(S, code, rng.randrange(lo * 12, hi * 12)))
    adults = [p for p in group if p["age"] >= 18 * 12]
    for p in adults:
        p["edu"] = rng.choices((0, 1, 2, 3), EDU_DIST[prof])[0]
    # 结婚
    men = sorted((p for p in adults if p["sex"] == "男" and p["age"] >= 22 * 12), key=lambda p: p["age"] + rng.gauss(0, 36))
    women = sorted((p for p in adults if p["sex"] == "女" and p["age"] >= 21 * 12), key=lambda p: p["age"] + rng.gauss(0, 36))
    for a, b in zip(men, women):
        if abs(a["age"] - b["age"]) < 12 * 10 and rng.random() < (.35 if a["age"] < 30 * 12 else .72):
            a["sp"], b["sp"] = b["id"], a["id"]
            if not surname_first(code):   # 夫妻同姓
                b["n"] = b["n"].rsplit(" ", 1)[0] + " " + a["fam"]
                b["fam"] = a["fam"]
    # 孩子（含成年子女）认父母
    mothers = [p for p in adults if p["sex"] == "女" and p["sp"]]
    for kid in sorted(group, key=lambda p: p["age"]):
        if kid["age"] > 40 * 12:
            continue
        pool = [m for m in mothers if 20 * 12 <= m["age"] - kid["age"] <= 38 * 12 and len(m["kids"]) < 4 and m["id"] != kid["sp"]]
        if not pool or (kid["age"] >= 18 * 12 and rng.random() < .35):
            continue
        mom = rng.choice(pool)
        dad = S["P"][mom["sp"]]
        if dad["id"] == kid["id"]:
            continue
        kid["par"] = [dad["id"], mom["id"]]
        for x in (dad, mom):
            x["kids"].append(kid["id"])
        fam = dad["fam"]
        kid["n"] = make_name(rng, code, fam)[0]
        kid["fam"] = fam
    # 公司
    working = [p for p in adults if p["age"] < v["retire"] * 12]
    rng.shuffle(working)
    n_students = 0
    jobs = []
    for p in working:
        if p["age"] < 23 * 12 and rng.random() < {"young": .2, "mid": .4}.get(prof, .55):
            p["job"], p["edu"] = "大学生", 1
            n_students += 1
        else:
            jobs.append(p)
    n_public = int(len(jobs) * .13)
    public, private = jobs[:n_public], jobs[n_public:]
    for p in public:
        options = [r for r in PUBLIC if r[1] <= p["edu"]] or [PUBLIC[-1]]
        set_job(S, p, public=rng.choices(options, [r[3] for r in options])[0])
    idle = int(len(private) * v["unemployment"] / 100)
    for p in private[:idle]:
        p["job"], p["idle"] = "待业", rng.randint(1, 8)
    private = private[idle:]
    mix = SECTOR_MIX[prof]
    firms = {}
    for i, sector in enumerate(SECTORS):
        size = len(private) * mix[i] / sum(mix)
        firms[sector] = [new_firm(S, code, sector) for _ in range(max(1, round(size / 11)))]
    for p in private:
        sector = rng.choices(SECTORS, mix)[0]
        if p["edu"] >= 2 and rng.random() < .35:
            sector = rng.choice(("科技", "金融", "制造", "服务"))
        set_job(S, p, firm=rng.choice(firms[sector]))
    # 财富：按本国分布抽，再按年龄和收入排座次
    mean, median = v["wealth_mean"], v["wealth_median"]
    sigma = math.sqrt(2 * math.log(mean / median))
    draws = sorted(min(3e6, median * math.exp(rng.gauss(0, sigma))) * .8 for _ in adults)
    ranked = sorted(adults, key=lambda p: p["skill"] * p["mult"] * min(1.0, (p["age"] / 12 - 15) / 30) * math.exp(rng.gauss(0, .8)))
    for p, w in zip(ranked, draws):
        p["house"] = rng.random() < clamp(w / (median * 1.5), .02, .9) * .7
        share = clamp(p["risk"] * .5 * (1.2 - p["age"] / 1200), 0, .6) if w > median * .3 else 0
        p["coin"], p["cash"], p["cost"] = w * share / BASE_PRICE, w * (1 - share), BASE_PRICE
    for f in [x for fs in firms.values() for x in fs]:
        if f["staff"]:
            boss = max((S["P"][i] for i in f["staff"]), key=lambda p: p["cash"])
            if boss["amb"] > .5 or rng.random() < .3:
                f["own"] = boss["id"]
                diary(S, boss, f"经营着{f['n']}")
        payroll = sum(v["salary"] * S["P"][i]["mult"] * S["P"][i]["skill"] for i in f["staff"])
        f["cash"], f["target"], f["rev"] = payroll * 6, len(f["staff"]), payroll / .72
    for p in group:
        if p["age"] >= v["retire"] * 12:
            p["job"] = "退休"
        elif p["age"] >= 18 * 12 and p["job"] == "儿童":
            p["job"] = "待业"
        elif 6 * 12 <= p["age"] < 18 * 12:
            p["job"] = "中小学生"
        if p["age"] >= 16 * 12:
            p["goal"] = pick_goal(rng, p)
            p["fr"] = [x["id"] for x in rng.sample(adults, min(3, len(adults))) if x["id"] != p["id"]]
    S["C"][code] = {"price": 1.0, "wage": 1.0, "rate": float(v["rate"]), "debt": float(v["debt"]), "infl": v["inflation"],
                    "conf": 1.0, "approval": 58.0, "unrest": 0, "tariff": {}, "shock": [], "demand0": None, "rev0": {},
                    "gdp0": None, "hist": [], "budget": {}, "stats": {}, "other0": None}


# ================================================================ 新闻收集
def news(S, weight, section, text, code=None):
    S["buf"].append((weight, section, text, code))


def cname(code):
    return CN[code]["name"]


def _new_government(S, code, first=False, stance=None):
    rng = S["rng"]
    C = S["C"][code]
    stance = stance or rng.choice(list(STANCES))
    party = rng.choice(PARTY_A) + rng.choice(PARTY_B)
    leader = make_name(rng, code)[0]
    old = C.get("gov")
    C["gov"] = {"stance": stance, "party": party, "leader": leader, "since": S["m"],
                "next": S["m"] + (rng.randint(6, 48) if first else 48)}
    if not first and old:
        news(S, 6, "国际", f"{cname(code)}换届：{leader}领导的{party}（{stance}）上台，接替{old['leader']}", code)


# ================================================================ 一个月
def step(S):
    S["m"] += 1
    S["buf"] = []
    S["orders"] = []
    _nature(S)
    _diplomacy(S)
    members = {c: [] for c in CODES}
    for p in S["P"].values():
        members[p["c"]].append(p)
    firms = {c: [] for c in CODES}
    for f in S["F"].values():
        firms[f["c"]].append(f)
    for code in CODES:
        _country_month(S, code, members[code], firms[code])
    _life(S, members)
    _market(S)
    _newspaper(S)
    del S["buf"], S["orders"]


# ---------------------------------------------------------------- 自然与灾害
RISKS = {
    "地震": ("JP ID CN MX TR IR CL TW PH PK IT NZ AF US PE".split(), .012),
    "台风": ("JP CN US MX PH VN TW HK KR BD CU IN MM".split(), .016),
    "洪水": ("IN CN ID NG BR PK BD VN TH ET PE DE NL".split(), .014),
    "干旱": ("AU ZA IN ID BR KE ET IR ES MA AF AR".split(), .012),
    "热浪": ("IN FR US CN GB PK SA EG ES IT IQ AE QA DZ".split(), .010),
    "山火": ("US CA AU GR ES PT CL RU TR".split(), .012),
}


def _nature(S):
    rng, W = S["rng"], S["world"]
    W["enso"] = clamp(W["enso"] * .92 + rng.gauss(0, .25), -2.2, 2.6)
    W["temp"] = round(1.4 + S["m"] * .0022 + .05 * W["enso"], 2)
    heat = 1 + max(0, W["temp"] - 1.4) * 2 + max(0, abs(W["enso"]) - .6) * .35
    month = (S["m"] - 1) % 12 + 1
    for kind, (where, prob) in RISKS.items():
        for code in where:
            season = 1.0
            if kind == "台风":
                season = 1.9 if 6 <= month <= 10 else .25
            if kind in ("热浪", "山火"):
                summer = (month in (12, 1, 2)) if code in ("AU", "CL", "AR", "NZ", "ZA") else (6 <= month <= 9)
                season = 2.2 if summer else .2
            if rng.random() < prob * season * (1 if kind == "地震" else heat) * .55:
                size = rng.choices((1, 2, 3), (7, 3, 1))[0]
                S["C"][code]["shock"].append({"kind": kind, "left": 2 + size * 2, "size": size, "new": True})
    if W["pandemic"]:
        W["pandemic"] -= 1
        if not W["pandemic"]:
            news(S, 7, "头条", "疫情宣布结束，各地店铺陆续重开")
    elif rng.random() < .0025:
        W["pandemic"] = rng.randint(8, 20)
        news(S, 10, "头条", "一种新型传染病正在多国扩散，各国收紧聚集活动")
    if W["tech"]:
        W["tech"] -= 1
        if not W["tech"]:
            if rng.random() < .45:
                news(S, 8, "市场", "科技热潮退去，多家公司承认盈利不及预期")
                S["market"]["mood"] -= .6
                for f in S["F"].values():
                    if f["s"] == "科技":
                        f["prod"] *= .75
            else:
                news(S, 4, "经济", "新技术进入普及期，不再是话题中心")
    elif rng.random() < .012:
        W["tech"] = rng.randint(14, 36)
        W["techname"] = rng.choice(("通用机器人", "新型电池", "基因疗法", "核聚变示范堆", "智能助理", "太空制造"))
        news(S, 8, "头条", f"{W['techname']}取得突破，资本涌入科技行业")
        S["market"]["mood"] += .4
    busy = sum(1 for w in S["wars"].values() if w["stage"] == "交战" and (w["a"] in OIL_STATES or w["b"] in OIL_STATES))
    W["oil"] = clamp(.9 * W["oil"] + .1 * (1 + .35 * busy) + rng.gauss(0, .025), .6, 2.3)
    drought = sum(s["size"] for C in S["C"].values() for s in C["shock"] if s["kind"] in ("干旱", "洪水"))
    W["food"] = clamp(.92 * W["food"] + .08 * (1 + .25 * (W["oil"] - 1) + min(.3, drought * .012)) + rng.gauss(0, .01), .8, 1.9)


# ---------------------------------------------------------------- 外交、关税、战争
def _diplomacy(S):
    rng, rel = S["rng"], S["rel"]
    hawk = {c: STANCES[S["C"][c]["gov"]["stance"]][5] for c in CODES}
    for key, v in rel.items():
        if rng.random() < .12:
            a, b = key.split("|")
            v[0] = clamp(v[0] + (v[1] - v[0]) * .08 + rng.gauss(0, 3.0) - (hawk[a] + hawk[b]) * .25, -100, 100)
    majors = [c for c in CODES if CN[c]["weight"] >= 4]
    for code in CODES:
        C = S["C"][code]
        lean = STANCES[C["gov"]["stance"]][4]
        if lean > 0 and rng.random() < .03:
            worst = min((x for x in majors if x != code), key=lambda x: rel[rel_key(code, x)][0] + rng.gauss(0, 25))
            if not C["tariff"].get(worst):
                C["tariff"][worst] = 1
                other = S["C"][worst]["tariff"]
                rel[rel_key(code, worst)][0] -= 10
                news(S, 5, "国际", f"{cname(code)}{C['gov']['leader']}政府宣布对{cname(worst)}商品加征关税", code)
                if rng.random() < .7:
                    other[code] = 1
                    news(S, 5, "国际", f"{cname(worst)}宣布对等反制，两国出口商叫苦", worst)
        for partner in list(C["tariff"]):
            if rng.random() < (.12 if lean < 0 else .008 if lean > 0 else .035):
                del C["tariff"][partner]
                S["C"][partner]["tariff"].pop(code, None)
                rel[rel_key(code, partner)][0] = min(100, rel[rel_key(code, partner)][0] + 12)
                news(S, 4, "国际", f"{cname(code)}与{cname(partner)}谈判达成，关税取消", code)
    # 战争的酝酿、爆发和收场
    at_war = {x for w in S["wars"].values() for x in (w["a"], w["b"])}
    for key, v in rel.items():
        if v[0] < -55 and key not in S["wars"] and rng.random() < .006:
            a, b = key.split("|")
            if a in at_war or b in at_war or a in NO_WAR or b in NO_WAR or len(S["wars"]) >= 4:
                continue
            S["wars"][key] = {"a": a, "b": b, "stage": "对峙", "months": 0, "dead": 0}
            at_war |= {a, b}
            news(S, 9, "头条", f"{cname(a)}与{cname(b)}边境紧张，双方增兵对峙", a)
    for key, w in list(S["wars"].items()):
        a, b = w["a"], w["b"]
        w["months"] += 1
        both = f"{cname(a)}与{cname(b)}"
        if w["stage"] == "对峙":
            r = rng.random()
            if r < .07:
                w["stage"], w["months"] = "交战", 0
                news(S, 10, "头条", f"{both}爆发武装冲突", a)
                S["market"]["mood"] -= .5
            elif r > .84:
                del S["wars"][key]
                rel[key][0] += 15
                news(S, 6, "国际", f"经多方斡旋，{both}撤军，对峙解除", a)
        elif w["stage"] == "交战":
            rel[key][0] = -95
            if rng.random() < .015 + w["months"] * .007:
                w["stage"], w["months"] = "重建", 0
                rel[key][0] = -55
                news(S, 9, "头条", f"{both}达成停火，累计{w['dead']}名本世界军人丧生", a)
                S["market"]["mood"] += .35
            elif w["months"] % 3 == 0:
                news(S, 6, "国际", rng.choice((f"{both}战事进入第{w['months']}个月，前线胶着", f"{both}冲突持续，平民开始外逃", f"联合调停未果，{both}继续交火")), a)
        elif w["months"] >= 12:
            del S["wars"][key]
            news(S, 3, "国际", f"{both}战后重建告一段落", a)


def war_of(S, code):
    for w in S["wars"].values():
        if code in (w["a"], w["b"]):
            return w
    return None


# ---------------------------------------------------------------- 经济与政府
BASKET_TO_SECTOR = {"食品": (("农业", .55), ("服务", .45)), "住房": (("建筑", .55), ("金融", .45)),
                    "衣着": (("制造", 1.0),), "日用": (("制造", .7), ("服务", .3)), "交通": (("运输", .6), ("能源", .4)),
                    "通讯": (("科技", 1.0),), "娱乐": (("服务", 1.0),), "医疗": (("服务", .5), ("制造", .5)),
                    "教育": (("服务", 1.0),)}


def _spend(S, p, income, kids_cost):
    """这个月想花多少，分到各项。返回 {类别: 金额}"""
    v, C, W = CN[p["c"]], S["C"][p["c"]], S["world"]
    base = v["salary"] * C["price"]
    floor = base * (.30 if p["job"] in ("大学生", "退休") else .38)
    save = clamp(v["save"] + (p["thrift"] - .5) * .35 + (.1 if p["goal"] in ("买房", "创业", "移民") else 0), 0, .6)
    want = floor + max(0, income - floor) * (1 - save) + max(0, p["cash"]) * .003 * (1.2 - p["thrift"])
    want *= clamp(.85 + p["mood"] / 400 + (C["conf"] - 1) * .5, .7, 1.15)
    food = v["food"] * W["food"] * (.6 + .4 * min(1, floor * 2.4 / max(want, 1)))
    house = v["house"] * (.45 if p["house"] else 1.0)
    rest = max(.15, 1 - v["food"] - v["house"])
    out = {"食品": want * food, "住房": want * house, "衣着": want * rest * .14, "日用": want * rest * .17,
           "交通": want * rest * .30 * W["oil"] ** .6, "通讯": want * rest * .09, "娱乐": want * rest * .22, "医疗": want * rest * .08}
    if (S["m"] - 1) % 12 + 1 in [int(k) for k in v["festivals"]]:
        out["娱乐"] *= 1.7
        out["衣着"] *= 1.8
        out["食品"] *= 1.2
    if kids_cost:
        out["育儿"] = kids_cost
    if p["job"] == "大学生":
        out["教育"] = base * v["tuition"]
    if W["pandemic"]:
        out["娱乐"] *= .5
        out["交通"] *= .7
    return out


def _find_money(S, p, short):
    """钱不够时：卖币 → 配偶 → 子女/父母 → 朋友 → 银行。返回还缺多少"""
    price = S["market"]["price"]
    if p["coin"] * price > 1:
        value = min(short * 1.05, p["coin"] * price)
        S["orders"].append((p["id"], -value))
        short -= value * .97
        if short <= 0:
            return 0
    family = [p["sp"]] + p["kids"] + p["par"]
    for i, pid in enumerate(family + p["fr"]):
        q = S["P"].get(pid)
        if not q or q["id"] == p["id"] or q["age"] < 216:
            continue
        spare = q["cash"] - CN[q["c"]]["salary"] * 6
        is_friend = i >= len(family)
        if spare > 0 and (not is_friend or q["warm"] > .7):
            give = min(short, spare * (.3 if is_friend else .5))
            q["cash"] -= give
            p["cash"] += give
            short -= give
            if give > CN[p["c"]]["salary"] * .5 and S["rng"].random() < .15:
                diary(S, p, f"手头紧，{q['n']}接济了一笔")
            if short <= 0:
                return 0
    limit = CN[p["c"]]["salary"] * (30 if p["house"] else 8)
    loan = max(0, min(short, limit - p["debt"]))
    p["debt"] += loan
    p["cash"] += loan
    return short - loan


def _country_month(S, code, people, firms):
    rng, v, C, W = S["rng"], CN[code], S["C"][code], S["world"]
    gov = C["gov"]
    tax_adj, welfare, mil, build, _, _ = STANCES[gov["stance"]]
    war = war_of(S, code)
    fighting = war and war["stage"] == "交战"
    base = v["salary"] * C["price"]
    wage_base = v["salary"] * C["wage"]

    # 灾害和长期冲击
    sector_hit = {s: 1.0 for s in SECTORS}
    relief_need = 0.0
    for s in C["shock"]:
        kind, size = s["kind"], s["size"]
        if kind in ("干旱", "洪水", "热浪"):
            sector_hit["农业"] *= 1 - .08 * size
        if kind in ("地震", "台风", "洪水", "山火"):
            sector_hit["运输"] *= 1 - .03 * size
            sector_hit["服务"] *= 1 - .025 * size
        if s.pop("new", False):
            victims = rng.sample(people, int(len(people) * min(.3, .035 * size * rng.uniform(.5, 1.6))))
            dead = 0
            for p in victims:
                loss = base * rng.uniform(.4, 2.5) * size * (.6 if p["house"] else .3)
                loss = min(loss, max(0, p["cash"]) * .6)
                p["cash"] -= loss
                p["health"] -= rng.uniform(0, 7 * size)
                p["mood"] -= 5 * size
                relief_need += loss * .5
                p["cash"] += loss * .5
                if size >= 2 and rng.random() < .012 * size:
                    p["health"] = 0
                    dead += 1
                elif size >= 2 and rng.random() < .2:
                    diary(S, p, f"家里遭了{kind}，损失惨重")
            for f in rng.sample(firms, int(len(firms) * min(.5, .08 * size))):
                f["cash"] -= f["rev"] * size * .5
            word = ("", "一场", "一场严重的", "一场特大")[size]
            news(S, 3 + size * 2, "社会", f"{cname(code)}遭遇{word}{kind}，约{len(victims)}人受灾" + (f"，{dead}人遇难" if dead else ""), code)
        s["left"] -= 1
    C["shock"] = [s for s in C["shock"] if s["left"] > 0]
    if W["pandemic"]:
        sector_hit["服务"] *= .82
        sector_hit["运输"] *= .85

    gov_rev = {"所得税": 0.0, "消费税": 0.0, "企业税": 0.0, "遗产税": C.pop("estate", 0.0), "关税": 0.0}
    gov_exp = {"养老金": 0.0, "失业救济": 0.0, "公务员与军人工资": 0.0, "国防装备": 0.0, "公共建设": 0.0, "救灾": relief_need, "利息": 0.0}
    sector_demand = {s: 0.0 for s in SECTORS}
    itax = clamp(v["itax"] + tax_adj + (.03 if C["debt"] > v["debt"] + 25 else 0), 0, .45)
    spent_total = 0.0
    jobless, workers = [], 0

    # ---- 每个成年人的收支
    for p in people:
        if p["age"] < 216:
            continue
        income = 0.0
        job = p["job"]
        if job == "退休":
            pension = v["salary"] * C["price"] * v["pension"] * welfare * clamp(p["skill"] * max(.7, p["mult"]), .5, 2.5)
            income += pension
            gov_exp["养老金"] += pension
        elif p["emp"] == -1:
            gross = wage_base * p["mult"] * p["skill"]
            gov_exp["公务员与军人工资"] += gross
            income += gross * (1 - itax)
            gov_rev["所得税"] += gross * itax
            workers += 1
        elif p["emp"] > 0:
            f = S["F"].get(p["emp"])
            if f:
                gross = wage_base * p["mult"] * p["skill"] * clamp(.85 + f["prod"] * .15, .8, 1.25)
                f["profit"] -= gross
                t = clamp(itax * clamp(math.sqrt(p["mult"] * p["skill"]), .6, 1.8), 0, .45)
                income += gross * (1 - t)
                gov_rev["所得税"] += gross * t
                workers += 1
        elif job in ("待业",):
            jobless.append(p)
            p["idle"] += 1
            if p["idle"] <= 12:
                benefit = wage_base * v["benefit"] * welfare
                income += benefit
                gov_exp["失业救济"] += benefit
        elif job == "大学生":
            par = [S["P"][i] for i in p["par"] if i in S["P"]]
            need = base * (.4 + v["tuition"])
            for x in par:
                give = min(need / max(1, len(par)), max(0, x["cash"]) * .1)
                x["cash"] -= give
                income += give
            income += base * .15
        income += max(0, p["cash"]) * max(0, C["rate"] - 1.5) / 1200 * (p["cash"] < 2e6)
        kids = sum(1 for i in p["kids"] if i in S["P"] and S["P"][i]["age"] < 216)
        share = .5 if p["sp"] in S["P"] else 1.0
        repay = min(p["debt"], base * .025)
        pay = p["debt"] * (C["rate"] + 2) / 1200 + repay
        kid_cost = min(base * .12 * kids * share, max(income, base * .3) * .35)
        out = _spend(S, p, max(0.0, income - pay - kid_cost), kid_cost)      # 先还贷、养孩子，剩下的才花
        if pay > 0:
            out["还贷"] = pay
            p["debt"] -= repay
        total = sum(out.values())
        p["cash"] += income - total
        if p["cash"] < 0:
            short = -p["cash"]
            p["cash"] = 0.0
            left = _find_money(S, p, short)
            p["cash"] = max(0.0, p["cash"] - short)
            if left > 0:
                cut = min(1.0, left / max(total, 1))
                for k in out:
                    if k != "还贷":
                        out[k] *= 1 - cut * .8
                p["mood"] -= 6 * cut
                p["health"] -= 1.5 * cut
                if cut > .3 and rng.random() < .05:
                    diary(S, p, "入不敷出，只能节衣缩食")
        p["inc"], p["out"] = round(income), {k: round(x) for k, x in out.items() if x >= 1}
        vat = v["vat"] / (1 + v["vat"])
        for k, x in out.items():
            if k in BASKET_TO_SECTOR:
                gov_rev["消费税"] += x * vat
                for sector, part in BASKET_TO_SECTOR[k]:
                    sector_demand[sector] += x * part * (1 - vat)
                spent_total += x
        # 情绪向“生活是否过得去”靠拢
        comfort = 45 + min(30, p["cash"] / base * 1.5) + (8 if p["sp"] else 0) + (p["health"] - 70) * .2
        comfort -= 18 if p["job"] == "待业" else 0
        comfort -= min(15, p["debt"] / base * .6)
        comfort -= 12 if fighting else 0
        p["mood"] = clamp(p["mood"] + (comfort - p["mood"]) * .12 + rng.gauss(0, 2), 0, 100)

    # ---- 政府开支、投资、出口
    adults_n = max(1, sum(1 for p in people if p["age"] >= 216))
    gdp_unit = len(people) * v["salary"] * C["wage"]
    rel_all = [S["rel"][rel_key(code, x)][0] for x in CODES if x != code and CN[x]["weight"] >= 4]
    trade = clamp(1 + sum(rel_all) / len(rel_all) / 500 - .06 * len(C["tariff"]), .7, 1.2)
    gov_exp["国防装备"] = gdp_unit * v["defense"] / 100 * mil * (2.2 if fighting else 1.3 if war else 1.0)
    slump = max(0.0, 1 - C["conf"])
    gov_exp["公共建设"] = gdp_unit * .05 * build * (1 + slump * 3) * (1.5 if war and war["stage"] == "重建" else 1.0)
    invest = gdp_unit * .14 * C["conf"] * clamp(1 - (C["rate"] - v["rate"]) * .04, .7, 1.3)
    export = gdp_unit * .12 * trade * (1 + rng.gauss(0, .02))
    for sector, part in (("建筑", .6), ("制造", .15), ("科技", .25)):
        sector_demand[sector] += gov_exp["公共建设"] * part
    for sector, part in (("制造", .6), ("科技", .4)):
        sector_demand[sector] += gov_exp["国防装备"] * part
    for sector, part in (("建筑", .35), ("制造", .35), ("科技", .2), ("金融", .1)):
        sector_demand[sector] += invest * part
    for sector, part in (("制造", .5), ("农业", .15), ("能源", .15 * W["oil"] ** 2 * (3 if code in OIL_STATES else 1)), ("科技", .1), ("服务", .1)):
        sector_demand[sector] += export * part
    if W["tech"]:
        sector_demand["科技"] *= 1.25

    # ---- 公司：收入、招人、裁员、倒闭、分红
    if C["demand0"] is None:
        C["demand0"] = {s: max(1.0, sector_demand[s] / C["price"]) for s in SECTORS}
        for s in SECTORS:
            C["rev0"][s] = sum(f["rev"] for f in firms if f["s"] == s) or wage_base * 5
    by_sector = {s: [f for f in firms if f["s"] == s] for s in SECTORS}
    openings = []
    for s, group in by_sector.items():
        if not group:
            continue
        market = C["rev0"][s] * C["price"] * clamp(sector_demand[s] / C["price"] / C["demand0"][s], .5, 1.6) * sector_hit[s]
        weights = [f["prod"] * (len(f["staff"]) + 1.5) for f in group]
        total_w = sum(weights)
        for f, w in zip(group, weights):
            rev = market * w / total_w
            payroll = -f["profit"]
            tax = max(0, rev - payroll) * clamp(.22 + tax_adj, .05, .4)
            gov_rev["企业税"] += tax
            f["rev"] = rev
            f["profit"] = rev - payroll - tax - rev * .1
            f["cash"] += f["profit"]
            f["prod"] = clamp(f["prod"] * math.exp(rng.gauss(0, .025)), .5, 2.0)
            hc = len(f["staff"])
            unit = wage_base * (payroll / hc / wage_base if hc else 1.2)
            want = rev * .72 / max(unit, 1)
            f["target"] = round(.7 * f["target"] + .3 * want) if f["target"] else max(1, round(want))
            if f["profit"] < 0:
                f["bad"] += 1
            else:
                f["bad"] = 0
            for pid in [i for i in f["staff"] if rng.random() < .007 and i != f["own"]]:   # 正常流动：辞职、合同到期
                q = S["P"][pid]
                leave_job(S, q)
                q["job"], q["idle"] = "待业", 0
            hc = len(f["staff"])
            fire = 0
            if hc > f["target"] * 1.12 + 1 and (f["bad"] >= 2 or f["cash"] < payroll * 3):
                fire = max(1, int((hc - f["target"]) * .4))
            for pid in rng.sample(f["staff"], min(fire, hc)):
                p = S["P"][pid]
                leave_job(S, p)
                p["job"], p["idle"] = "待业", 0
                p["mood"] -= 14
                diary(S, p, f"被{f['n']}裁员")
            if fire >= 4:
                news(S, 2 + fire // 3, "经济", f"{cname(code)}{f['n']}裁员{fire}人", code)
            if f["cash"] < -max(payroll, wage_base) * 2.5:
                _bankrupt(S, f)
                continue
            if f["cash"] > payroll * 9 + wage_base * 10:
                extra = (f["cash"] - payroll * 9) * .08
                f["cash"] -= extra
                owner = S["P"].get(f["own"])
                if owner:
                    owner["cash"] += extra * .7
                    gov_rev["所得税"] += extra * .3
                elif f["staff"]:      # 没有个人老板的公司：发年终奖
                    for pid in f["staff"]:
                        S["P"][pid]["cash"] += extra * .7 / len(f["staff"])
                    gov_rev["所得税"] += extra * .3
            if len(f["staff"]) < f["target"] and f["cash"] > -payroll:
                openings += [f] * min(4, f["target"] - len(f["staff"]))

    # ---- 找工作、跳槽、当兵
    rng.shuffle(openings)
    jobless.sort(key=lambda p: -(p["skill"] + p["edu"] * .3 + rng.random()))
    if openings:
        for p in jobless:
            if not openings:
                break
            if rng.random() < .22 + p["amb"] * .25 - (p["idle"] > 18) * .15:
                f = openings.pop()
                long_idle = p["idle"]
                set_job(S, p, firm=f)
                if long_idle >= 6:
                    diary(S, p, f"找了{long_idle}个月工作后，进了{f['n']}当{p['job']}")
                    p["mood"] += 12
        movers = [p for p in people if p["emp"] > 0 and p["amb"] > .8 and rng.random() < .03]
        for p in movers:
            if openings and openings[-1]["prod"] > S["F"][p["emp"]]["prod"] + .08:
                old, f = S["F"][p["emp"]]["n"], openings.pop()
                set_job(S, p, firm=f)
                diary(S, p, f"从{old}跳槽到{f['n']}")
    want_public = int(adults_n * (.085 + (.012 if fighting else 0)))
    public_n = sum(1 for p in people if p["emp"] == -1)
    if public_n < want_public:
        for p in [x for x in jobless if x["job"] == "待业"][:want_public - public_n]:
            if fighting and p["age"] < 35 * 12 and rng.random() < .6:
                set_job(S, p, public=PUBLIC[-1])
                diary(S, p, "应征入伍")
            elif rng.random() < .25:
                options = [r for r in PUBLIC if r[1] <= p["edu"]] or [PUBLIC[-1]]
                set_job(S, p, public=rng.choices(options, [r[3] for r in options])[0])
                diary(S, p, f"成为{p['job']}")
    # 需求旺、人手紧时会有新公司冒出来
    for s in SECTORS:
        ratio = sector_demand[s] / C["price"] / C["demand0"][s]
        room = len(firms) < len(people) / 10
        if (room and rng.random() < .01 * max(0, ratio - .9) * 3) or (not by_sector[s] and rng.random() < .1):
            f = new_firm(S, code, s, cash=wage_base * 20)
            f["target"] = 3

    # ---- 战场
    if fighting:
        for p in [x for x in people if x["job"] == "军人"]:
            if rng.random() < .006:
                p["health"] = 0
                war["dead"] += 1
        for p in rng.sample(people, len(people) // 80):
            p["health"] -= rng.uniform(3, 15)

    # ---- 预算、央行、物价、信心、民意
    unemp = len(jobless) / max(1, workers + len(jobless)) * 100
    if C["gdp0"] is None:
        C["gdp0"] = C["gdp1"] = max(1.0, (spent_total + invest + export + gov_exp["公共建设"]) / C["price"])
        income_total = sum(gov_rev.values())
        C["other0"] = (income_total - sum(gov_exp.values())) / max(1.0, gdp_unit) + v["debt"] * .0001
    gov_rev["其他税费"] = max(0.0, -C["other0"]) * gdp_unit
    gov_exp["行政与民生"] = max(0.0, C["other0"]) * gdp_unit
    gdp = (spent_total + invest + export + gov_exp["公共建设"]) / C["price"]
    C["gdp0"] += (gdp - C["gdp0"]) * .03        # 潜在产出跟着实际慢慢走，过热不会永远算过热
    for s in SECTORS:
        C["demand0"][s] += (max(1.0, sector_demand[s] / C["price"]) - C["demand0"][s]) * .01
    gov_exp["利息"] = C["debt"] / 100 * gdp_unit * C["rate"] / 1200 * .5
    deficit = sum(gov_exp.values()) - sum(gov_rev.values())
    C["debt"] = clamp(C["debt"] + deficit / max(gdp_unit, 1) / 12 * 30 - (C["debt"] - v["debt"]) * .04, 0, 320)

    stats = C["stats"]
    prev_gdp = C["hist"][-12][0] if len(C["hist"]) >= 12 else (C["hist"][0][0] if C["hist"] else gdp)
    growth = (gdp / max(prev_gdp, 1) - 1) * 100
    gap = gdp / C["gdp0"] - 1
    infl = clamp(v["inflation"] + gap * 14 + (W["oil"] - 1) * 6 + (W["food"] - 1) * v["food"] * 14 + (4 if fighting else 0), -3, 45)
    C["infl"] = .85 * C["infl"] + .15 * infl
    C["price"] *= 1 + (C["infl"] - v["inflation"]) / 1200
    C["wage"] += (C["price"] - C["wage"]) * .08
    C["rate"] = round(clamp(C["rate"] + (v["rate"] + .8 * (C["infl"] - v["inflation"]) - max(0, unemp - v["unemployment"]) * .15 - C["rate"]) * .1, 0, 60), 2)
    conf = 1 - max(0, unemp - v["unemployment"]) * .012 - max(0, C["infl"] - v["inflation"]) * .008 - (.15 if fighting else 0) - (.08 if C["unrest"] else 0)
    conf += rng.gauss(0, .05) + (.05 if W["tech"] else 0)
    C["conf"] = clamp(.88 * C["conf"] + .12 * conf + rng.gauss(0, .012), .55, 1.3)
    mood = sum(p["mood"] for p in people if p["age"] >= 216) / adults_n
    C["approval"] = clamp(C["approval"] * .85 + .15 * (mood - max(0, C["infl"] - v["inflation"]) * 1.5 - max(0, unemp - v["unemployment"])) + rng.gauss(0, 1.5), 5, 95)
    if C["unrest"]:
        C["unrest"] -= 1
        if not C["unrest"]:
            choice = rng.choice(("发放一次性补贴", "下调消费税征收", "承诺增加就业岗位"))
            news(S, 4, "社会", f"{cname(code)}{gov['leader']}政府{choice}，抗议逐渐平息", code)
            C["debt"] += 1.5
            C["approval"] += 8
            for p in people:
                p["cash"] += base * .15 if p["age"] >= 216 else 0
    elif C["approval"] < 42 and rng.random() < .06:
        C["unrest"] = rng.randint(2, 5)
        why = "物价太高" if C["infl"] > v["inflation"] + 2 else "工作难找" if unemp > v["unemployment"] + 2 else "生活不如意"
        news(S, 6, "社会", f"{cname(code)}多个城市爆发抗议，民众不满{why}", code)
    if S["m"] >= gov["next"]:
        if C["approval"] + rng.gauss(0, 8) >= 50:
            gov["next"] += 48
            news(S, 4, "国际", f"{cname(code)}大选：{gov['leader']}连任，支持率{C['approval']:.0f}%", code)
        else:
            _new_government(S, code, stance=rng.choice([x for x in STANCES if x != gov["stance"]]))
            C["approval"] = 62.0

    change = gdp / stats.get("gdp", gdp) - 1 if stats.get("gdp") else 0.0
    score = growth * .5 + .5 - max(0, unemp - v["unemployment"]) * .4 - max(0, C["infl"] - v["inflation"]) * .25 + (C["conf"] - 1) * 8
    grade = "很好" if score >= 1.2 else "向好" if score >= -.3 else "不好" if score >= -2.2 else "很不好"
    if stats.get("grade") and grade == "很不好" and stats["grade"] != "很不好":
        news(S, 4, "经济", f"{cname(code)}经济明显恶化：失业率{unemp:.1f}%，通胀{C['infl']:.1f}%", code)
    elif stats.get("grade") in ("很不好", "不好") and grade == "很好":
        news(S, 4, "经济", f"{cname(code)}经济强劲回升，企业重新招工", code)
    C["stats"] = {"gdp": gdp, "growth": round(growth, 1), "unemp": round(unemp, 1), "infl": round(C["infl"], 1),
                  "grade": grade, "people": len(people), "change": round(change * 100, 1),
                  "wage": round(wage_base), "mood": round(mood)}
    C["budget"] = {"收入": {k: round(x) for k, x in gov_rev.items() if x >= 1}, "支出": {k: round(x) for k, x in gov_exp.items() if x >= 1}}
    C["hist"] = (C["hist"] + [[gdp, round(growth, 1), round(unemp, 1), round(C["infl"], 1)]])[-60:]


def _bankrupt(S, f):
    n = len(f["staff"])
    for pid in list(f["staff"]):
        p = S["P"][pid]
        leave_job(S, p)
        p["job"], p["idle"] = "待业", 0
        p["mood"] -= 16
        diary(S, p, f"{f['n']}倒闭，丢了工作")
    owner = S["P"].get(f["own"])
    if owner:
        owner["mood"] -= 25
        owner["scar"] = min(1, owner["scar"] + .4)
        diary(S, owner, f"创办的{f['n']}倒闭了")
        if owner["job"] == "企业主":
            owner["job"] = "待业"
            owner["mult"] = 1.0
    if n >= 8 or (owner and n >= 3):
        news(S, 3 + n // 6, "经济", f"{cname(f['c'])}{f['n']}（{f['s']}）倒闭，{n}人失业", f["c"])
    del S["F"][f["id"]]


# ---------------------------------------------------------------- 人生
def _life(S, members):
    rng, P = S["rng"], S["P"]
    crowd = len(P) / S["popgoal"]
    singles = {c: {"男": [], "女": []} for c in CODES}
    dead = []
    for p in list(P.values()):
        code = p["c"]
        v, C = CN[code], S["C"][code]
        p["age"] += 1
        years = p["age"] / 12
        base = v["salary"] * C["price"]
        # 健康与生死
        p["health"] += rng.gauss(0, 1) + (.5 if years < 40 else -.08 - max(0, years - 65) * .016)
        if S["world"]["pandemic"] and rng.random() < .004 + max(0, years - 60) * .0006:
            p["health"] -= rng.uniform(10, 40)
        if rng.random() < .004 + max(0, years - 45) * .0003:
            bill = base * rng.uniform(1, 8) * v["oop"]
            p["health"] -= rng.uniform(4, 18)
            if p["age"] >= 216:
                paid = min(p["cash"], bill)
                p["cash"] -= paid
                if bill > paid:
                    p["debt"] += bill - paid
                if bill > base * 2.5:
                    diary(S, p, f"生了场大病，自付{bill:,.0f}美元")
        p["health"] = min(100, p["health"])
        hazard = .00006 + max(0, years - 55) ** 2.3 / 2.2e6 + (max(0, 30 - p["health"]) / 600)
        if p["health"] <= 0 or rng.random() < hazard or years > 105:
            dead.append(p)
            continue
        # 成长阶段
        if p["age"] == 72:
            p["job"] = "中小学生"
        elif p["age"] == 216:
            _come_of_age(S, p)
        elif p["job"] == "大学生" and p["age"] >= 22 * 12 and rng.random() < .15:
            p["edu"] = 3 if rng.random() < .12 else 2
            p["job"], p["idle"] = "待业", 0
            diary(S, p, f"大学毕业（{EDU_NAME[p['edu']]}）")
        elif years >= v["retire"] and p["job"] not in ("退休", "企业主"):
            leave_job(S, p)
            diary(S, p, f"从{p['job']}岗位退休")
            p["job"] = "退休"
        if p["age"] < 216:
            continue
        if not p["sp"] and 21 <= years <= 48:
            singles[code][p["sex"]].append(p)
        _decide(S, p, base, members)
        p["scar"] *= .985
    for p in dead:
        _death(S, p)
    # 结婚与离婚、生育
    for code, group in singles.items():
        men, women = group["男"], group["女"]
        rng.shuffle(women)
        for w in women:
            if not men or rng.random() > .003 + w["mood"] / 14000:
                continue
            pool = rng.sample(men, min(6, len(men)))
            m = min(pool, key=lambda x: abs(x["age"] - w["age"]) / 12 + abs(x["edu"] - w["edu"]) * 2 + rng.random() * 6)
            if abs(m["age"] - w["age"]) > 144 or m["id"] in w["par"] + w["kids"] or set(m["par"]) & set(w["par"]):
                continue
            men.remove(m)
            m["sp"], w["sp"] = w["id"], m["id"]
            for a, b in ((m, w), (w, m)):
                a["mood"] += 12
                diary(S, a, f"和{b['n']}结婚")
    for w in list(P.values()):
        if w["sex"] != "女" or not w["sp"]:
            continue
        h = P.get(w["sp"])
        if not h:
            w["sp"] = 0
            continue
        v, C = CN[w["c"]], S["C"][w["c"]]
        if w["mood"] + h["mood"] < 60 and rng.random() < .006:
            w["sp"] = h["sp"] = 0
            diary(S, w, f"和{h['n']}离婚")
            diary(S, h, f"和{w['n']}离婚")
        elif 240 <= w["age"] <= 504 and len(w["kids"]) < 5:
            prob = .0135 * FERT[profile(w["c"])] * (.4 + (w["mood"] + h["mood"]) / 160) / (1 + len(w["kids"]) * .7)
            if rng.random() < prob / max(.6, crowd) ** 4:
                baby = new_person(S, w["c"], 0, family=h["fam"])
                baby["par"] = [h["id"], w["id"]]
                baby["health"] = 100.0
                for x in (w, h):
                    x["kids"].append(baby["id"])
                    x["mood"] += 8
                    diary(S, x, f"孩子{baby['n']}出生")
                    if x["goal"] == "安稳度日" and rng.random() < .5:
                        x["goal"] = "供子女读书"


def _come_of_age(S, p):
    rng = S["rng"]
    v = CN[p["c"]]
    par = [S["P"][i] for i in p["par"] if i in S["P"]]
    money = sum(x["cash"] for x in par)
    p["edu"] = 1 if rng.random() < {"young": .45, "mid": .75}.get(profile(p["c"]), .92) else 0
    smart = sum(x["edu"] for x in par) / max(1, len(par) * 3)
    p["goal"] = pick_goal(rng, p)
    p["fr"] = [x["id"] for x in par[:1]]
    afford = money > v["salary"] * v["tuition"] * 40 or v["tuition"] < .05
    if p["edu"] and rng.random() < (.55 if afford else .12) * (.6 + smart + p["amb"] * .5):
        p["job"] = "大学生"
        diary(S, p, "考上大学")
    else:
        p["job"], p["idle"] = "待业", 0
        diary(S, p, "成年，开始找工作")


def _decide(S, p, base, members):
    """人生大事由性格、目标和处境决定"""
    rng = S["rng"]
    code, v = p["c"], CN[p["c"]]
    price = S["market"]["price"]
    if rng.random() < .012:
        pool = members[code]
        q = rng.choice(pool)
        if q["age"] >= 216 and q["id"] != p["id"] and q["id"] not in p["fr"] and q["id"] in S["P"]:
            p["fr"] = (p["fr"] + [q["id"]])[-5:]
    if p["goal"] == "买房" and not p["house"]:
        down = base * 10
        if p["cash"] > down * 1.2 and rng.random() < .08:
            p["cash"] -= down
            p["debt"] += base * 16
            p["house"] = True
            sp = S["P"].get(p["sp"])
            if sp:
                sp["house"] = True
            p["mood"] += 15
            diary(S, p, "付首付买了房")
            p["goal"] = pick_goal(rng, p)
    elif p["goal"] == "创业" and p["job"] != "企业主" and p["age"] < 660 and len(S["F"]) < S["popgoal"] / 9:
        need = base * 14
        if p["cash"] > need and rng.random() < .012 * (.5 + p["amb"]) * S["C"][code]["conf"] ** 3:
            old = S["F"].get(p["emp"])
            sector = old["s"] if old else rng.choice(("服务", "服务", "科技", "制造", "运输"))
            f = new_firm(S, code, sector, owner=p["id"], cash=need * .8, prod=math.exp(rng.gauss((p["skill"] - 1) * .2, .22)))
            p["cash"] -= need * .8
            set_job(S, p, firm=f)
            p["job"], p["mult"] = "企业主", 1.6
            f["target"] = 3
            diary(S, p, f"拿出积蓄创办了{f['n']}")
    elif p["goal"] == "移民" and (p["job"] == "待业" or p["mood"] < 45) and p["cash"] > base * 6 and rng.random() < .025:
        friendly = [x for x in CODES if x != code and CN[x]["salary"] > v["salary"] * 1.4 and S["rel"][rel_key(code, x)][0] > -10 and not war_of(S, x)]
        if friendly:
            to = rng.choices(friendly, [CN[x]["weight"] * CN[x]["salary"] ** .5 for x in friendly])[0]
            _move(S, p, to, "移民")
            p["goal"] = pick_goal(rng, p)
    elif p["goal"] in ("发财", "供子女读书", "安稳度日") and rng.random() < .004:
        p["goal"] = pick_goal(rng, p)
    w = war_of(S, code)
    if w and w["stage"] == "交战" and p["job"] != "军人" and p["cash"] > base * 4 and rng.random() < .006:
        friendly = [x for x in CODES if S["rel"].get(rel_key(code, x), [0])[0] > 25 and x != code and not war_of(S, x)]
        if friendly:
            _move(S, p, rng.choice(friendly), "为躲避战火")

    # ---- 买币卖币
    attention = .05 + p["risk"] * .2 + (.2 if p["goal"] == "发财" else 0)
    if rng.random() > attention:
        return
    M = S["market"]
    worth = p["cash"] + p["coin"] * price
    spare = worth - base * (3 + p["thrift"] * 8)
    trend = price / M["ma"] - 1
    value_gap = M["fair"] / price - 1
    friends = [S["P"].get(i) for i in p["fr"]]
    hype = sum(1 for q in friends if q and q["coin"] * price > q["cash"] * .3) / max(1, len(friends))
    target = p["risk"] * .5 * (1.2 - p["age"] / 1200) + (p["risk"] - .5) * clamp(trend, -.5, .5) * 1.5 + (p["thrift"] - .3) * clamp(value_gap, -1, 1) * .8 \
        + M["mood"] * .1 * (.5 + p["risk"]) + (hype - .3) * .06 - p["scar"] * .4
    if p["coin"] and p["cost"] and price < p["cost"] * .7 and rng.random() < .25 * (1 - p["risk"]):
        target = 0.0       # 扛不住，割肉
        if p["coin"] * price > base:
            p["scar"] = min(1, p["scar"] + .5)
            diary(S, p, f"币价大跌，在{price:,.0f}割肉离场")
    target = clamp(target, 0, .85)
    gap = max(0, spare) * target - p["coin"] * price
    value = clamp(gap * (.2 + p["risk"] * .3), -p["coin"] * price, max(0, p["cash"] - base * 1.5))
    if abs(value) > base * .05:
        S["orders"].append((p["id"], value))


def _move(S, p, to, why):
    """搬到另一个国家，配偶和未成年孩子一起走"""
    group = [p]
    sp = S["P"].get(p["sp"])
    if sp:
        group.append(sp)
    group += [S["P"][i] for i in p["kids"] if i in S["P"] and S["P"][i]["age"] < 216]
    frm = p["c"]
    for x in group:
        leave_job(S, x)
        x["c"] = to
        x["house"] = False
        x["fr"] = []
        if x["job"] not in ("退休", "儿童", "中小学生", "大学生"):
            x["job"], x["idle"] = "待业", 0
        diary(S, x, f"{why}，从{cname(frm)}搬到{cname(to)}")
    if S["rng"].random() < .04:
        news(S, 3, "人物", f"{p['n']}{why}，带着全家从{cname(frm)}到{cname(to)}重新开始", to)


def _death(S, p):
    P = S["P"]
    if p["id"] not in P:
        return
    code = p["c"]
    leave_job(S, p)
    price = S["market"]["price"]
    estate = p["cash"] + p["coin"] * price - p["debt"]
    heirs = []
    sp = P.get(p["sp"])
    if sp:
        sp["sp"] = 0
        sp["mood"] -= 25
        diary(S, sp, f"{p['n']}去世")
        heirs.append(sp)
    kids = [P[i] for i in p["kids"] if i in P]
    heirs += kids
    for k in kids:
        k["mood"] -= 12
        diary(S, k, f"{'父亲' if p['sex'] == '男' else '母亲'}{p['n']}去世")
    for i in p["par"]:
        if i in P:
            P[i]["kids"] = [x for x in P[i]["kids"] if x != p["id"]]
            P[i]["mood"] -= 20
            heirs = heirs or [P[i]]
    tax = .15 if estate > CN[code]["salary"] * 200 else .03
    if heirs and estate > 0:
        weights = [2 if h is sp else 1 for h in heirs]
        S["C"][code]["estate"] = S["C"][code].get("estate", 0) + max(0, p["cash"] - p["debt"]) * tax
        for h, w in zip(heirs, weights):
            h["cash"] += max(0, p["cash"] - p["debt"]) * (1 - tax) * w / sum(weights)
            h["coin"] += p["coin"] * w / sum(weights)
            h["cost"] = h["cost"] or price
            if estate * w / sum(weights) > CN[code]["salary"] * 20:
                diary(S, h, f"继承了{p['n']}的遗产")
    else:
        S["market"]["pool"] += p["coin"]
    for f in S["F"].values():
        if f["own"] == p["id"]:
            adult = [k for k in kids if k["age"] >= 216]
            f["own"] = adult[0]["id"] if adult else 0
            if adult:
                diary(S, adult[0], f"接手了家里的{f['n']}")
                news(S, 2, "人物", f"{f['n']}创办人{p['n']}去世，{adult[0]['n']}接班", code)
    if estate > 2.5e6:
        news(S, 4, "人物", f"{cname(code)}富豪{p['n']}去世，享年{p['age'] // 12}岁", code)
    elif p["age"] >= 101 * 12:
        news(S, 3, "人物", f"{cname(code)}百岁老人{p['n']}辞世", code)
    del P[p["id"]]


# ---------------------------------------------------------------- 币市
def _market(S):
    """价格由这个月所有人的买单卖单一笔笔推出来，分 5 段形成 5 根 K 线"""
    rng, M, P = S["rng"], S["market"], S["P"]
    orders = S["orders"]
    rng.shuffle(orders)
    held = sum(p["coin"] for p in P.values())
    depth = max(1.0, (held * M["price"] + .02 * M["wealth0"]) * .17)
    M["mood"] = clamp(M["mood"] * .9 + rng.gauss(0, .16) + (.02 if S["world"]["tech"] else 0), -1, 1)
    size = max(1, len(orders) // 5 + 1)
    for i in range(5):
        o = h = low = M["price"]
        volume = 0.0
        batch = orders[i * size:(i + 1) * size]
        for j in range(0, len(batch), 25):
            net = 0.0
            price = M["price"]
            for pid, value in batch[j:j + 25]:
                p = P.get(pid)
                if not p:
                    continue
                qty = value / price
                if qty > 0:
                    qty = min(qty, max(0, p["cash"]) / price, max(0, M["pool"]))
                    if qty > 0:
                        p["cost"] = (p["cost"] * p["coin"] + qty * price) / (p["coin"] + qty)
                else:
                    qty = -min(-qty, p["coin"])
                p["coin"] += qty
                p["cash"] -= qty * price
                M["pool"] -= qty
                net += qty * price
                volume += abs(qty)
            M["price"] = max(1.0, price * math.exp(clamp(net / depth, -.04, .04) + rng.gauss(0, .009)))
            h, low = max(h, M["price"]), min(low, M["price"])
        M["price"] *= math.exp(rng.gauss(0, .009))
        h, low = max(h, M["price"]), min(low, M["price"])
        S["candles"].append((S["m"], i, round(o, 2), round(h, 2), round(low, 2), round(M["price"], 2), round(volume)))
    del S["candles"][:-3000]
    M["ma"] += (M["price"] - M["ma"]) * .12
    # “合理价”跟着世界经济走
    gdp = [(C["stats"]["gdp"] / C["gdp1"], CN[c]["weight"]) for c, C in S["C"].items() if C.get("gdp1")]
    level = sum(g * w for g, w in gdp) / sum(w for _, w in gdp)
    rate = sum((S["C"][c]["rate"] - CN[c]["rate"]) * CN[c]["weight"] for c in CODES) / sum(CN[c]["weight"] for c in CODES)
    target = BASE_PRICE * level ** 2 * math.exp(-rate * .08) * (1.2 if S["world"]["tech"] else 1.0) * (.85 if S["wars"] else 1.0)
    M["fair"] += (target - M["fair"]) * .05 + rng.gauss(0, 3)
    M["fair"] = clamp(M["fair"], 120, 1600)


# ---------------------------------------------------------------- 日报
def _newspaper(S):
    rng, M = S["rng"], S["market"]
    candles = [c for c in S["candles"] if c[0] == S["m"]]
    first, last = candles[0][2], candles[-1][5]
    change = (last / first - 1) * 100
    if change > 12:
        line = rng.choice(("币价暴涨", "买盘汹涌，币价急升", "市场情绪高涨"))
    elif change > 3:
        line = rng.choice(("币价走高", "买方占优", "币价稳步回升"))
    elif change < -12:
        line = rng.choice(("币价崩跌，恐慌蔓延", "抛售潮来袭", "币价重挫"))
    elif change < -3:
        line = rng.choice(("币价回落", "卖压偏重", "市场转冷"))
    else:
        line = rng.choice(("币价窄幅震荡", "市场观望", "成交平淡"))
    news(S, 7 if abs(change) > 12 else 3, "市场", f"{line}，本月收于{last:,.1f}（{change:+.1f}%）")
    # 特写：挑一位本月经历了大事的人
    keys = ("创办", "倒闭", "割肉", "买了房", "考上大学", "找了", "入伍", "继承", "接手", "大病")
    stars = [p for p in S["P"].values() if p["log"] and p["log"][-1][0] == S["m"] and any(k in p["log"][-1][1] for k in keys)]
    for p in rng.sample(stars, min(2, len(stars))):
        family = "已婚" if p["sp"] else "单身"
        kids = f"，{len(p['kids'])}个孩子" if p["kids"] else ""
        news(S, 2, "人物", f"{cname(p['c'])}{p['age'] // 12}岁的{p['n']}（{family}{kids}，想{p['goal']}）：{p['log'][-1][1]}")
    items = sorted(S["buf"], key=lambda x: (-x[0], rng.random()))
    quota = {"头条": 2, "国际": 5, "经济": 5, "社会": 5, "市场": 2, "人物": 4}
    picked, used = [], {k: 0 for k in quota}
    head = items[0]
    for w, section, text, code in items[1:]:
        if used[section] < quota[section]:
            used[section] += 1
            picked.append((section, text, code))
    year, month = (S["m"] - 1) // 12 + 1, (S["m"] - 1) % 12 + 1
    S["papers"].append({"m": S["m"], "date": f"第{year}年{month}月", "head": head[2], "items": picked,
                        "price": round(last, 1), "change": round(change, 1), "pop": len(S["P"])})
    del S["papers"][:-240]
