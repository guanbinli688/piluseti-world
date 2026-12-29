"""Piluseti 世界

  python run.py serve              本机运行，浏览器打开 http://localhost:8000 （同一 Wi-Fi 的手机也能看）
  python run.py build              追上当前时间并导出静态网页到 site/ （GitHub Actions 用这个）

现实 5 分钟 = 游戏 1 个月。
"""
import argparse
import functools
import gzip
import http.server
import json
import os
import pickle
import shutil
import threading
import time

from pw import engine as E

ROOT = os.path.dirname(os.path.abspath(__file__))
PERIOD = 300          # 一个游戏月对应的现实秒数
WARMUP = 36           # 开局先演 3 年，一打开就有历史
MAX_CATCHUP = 900     # 停更太久时最多补这么多个月，更早的时间视为世界暂停


def load(path, seed):
    if os.path.exists(path):
        with gzip.open(path, "rb") as f:
            return pickle.load(f)
    print("创建新世界：1 万人…")
    return E.create(seed=seed, now=time.time() - WARMUP * PERIOD)


def save(S, path):
    with gzip.open(path + ".tmp", "wb", compresslevel=5) as f:
        pickle.dump(S, f, protocol=4)
    os.replace(path + ".tmp", path)


def advance(S):
    due = int((time.time() - S["t0"]) // PERIOD) + 1
    if due - S["m"] > MAX_CATCHUP:
        S["t0"] += (due - S["m"] - MAX_CATCHUP) * PERIOD
        due = S["m"] + MAX_CATCHUP
    n = 0
    while S["m"] < due:
        E.step(S)
        n += 1
    return n


def dump(path, obj):
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(path + ".tmp", path)


def export(S, out, ahead):
    """人物、国家、企业是“现在”的快照；日报和 K 线多算一段未来，网页按时钟逐步放出"""
    os.makedirs(os.path.join(out, "data", "c"), exist_ok=True)
    shutil.copy(os.path.join(ROOT, "web", "index.html"), os.path.join(out, "index.html"))
    P, F, price = S["P"], S["F"], S["market"]["price"]

    def worth(p):
        return p["cash"] + p["coin"] * price - p["debt"]

    by_country = {c: [] for c in E.CODES}
    for p in P.values():
        by_country[p["c"]].append(p)
    firms = {c: [] for c in E.CODES}
    for f in F.values():
        owner = P.get(f["own"])
        firms[f["c"]].append([f["id"], f["n"], f["s"], len(f["staff"]), round(f["rev"]), round(f["profit"]),
                              round(f["cash"]), f["own"] if owner else 0, owner["n"] if owner else "",
                              (S["m"] - f["born"]) // 12])
    countries = []
    for code in E.CODES:
        C, v = S["C"][code], E.CN[code]
        st, gov, war = C["stats"], C["gov"], E.war_of(S, code)
        countries.append({"code": code, "name": v["name"], **{k: st[k] for k in ("grade", "growth", "unemp", "infl", "people", "wage", "mood")},
                          "approval": round(C["approval"]), "war": war["stage"] if war else ""})
        rel = sorted(((S["rel"][E.rel_key(code, x)][0], x) for x in E.CODES if x != code and E.CN[x]["weight"] >= 4))
        foe = war and (war["b"] if war["a"] == code else war["a"])
        dump(os.path.join(out, "data", "c", code + ".json"), {
            "gov": {"leader": gov["leader"], "party": gov["party"], "stance": gov["stance"], "left": max(0, gov["next"] - S["m"])},
            "rate": C["rate"], "debt": round(C["debt"]), "price": round(C["price"], 2), "unrest": C["unrest"],
            "budget": C["budget"], "hist": [h[1:] for h in C["hist"]],
            "friends": [[E.cname(x), round(s)] for s, x in rel[-4:][::-1]], "foes": [[E.cname(x), round(s)] for s, x in rel[:4]],
            "war": {"with": E.cname(foe), "stage": war["stage"], "months": war["months"], "dead": war["dead"]} if war else None,
            "tariff": [E.cname(x) for x in C["tariff"]],
            "shocks": [s["kind"] for s in C["shock"]],
            "firms": sorted(firms[code], key=lambda f: -f[3]),
            "people": [{"id": p["id"], "n": p["n"], "sex": p["sex"], "age": p["age"] // 12, "job": p["job"],
                        "edu": p["edu"], "emp": F[p["emp"]]["n"] if p["emp"] > 0 and p["emp"] in F else ("政府" if p["emp"] < 0 else ""),
                        "cash": round(p["cash"]), "coin": round(p["coin"], 1), "debt": round(p["debt"]), "w": round(worth(p)),
                        "health": round(p["health"]), "mood": round(p["mood"]), "goal": p["goal"] if p["age"] >= 192 else "",
                        "house": p["house"], "sp": p["sp"], "par": [i for i in p["par"] if i in P], "kids": [i for i in p["kids"] if i in P],
                        "fr": [i for i in p["fr"] if i in P], "inc": p["inc"], "out": p["out"],
                        "tr": [round(p[k] * 100) for k in ("risk", "thrift", "amb", "warm")], "log": p["log"]}
                       for p in by_country[code]]})
    # 名册：搜索和跨国找人用
    dump(os.path.join(out, "data", "index.json"), {str(p["id"]): [p["n"], p["c"]] for p in P.values()})
    rich = sorted(P.values(), key=lambda p: -worth(p))[:50]
    big = sorted(F.values(), key=lambda f: -f["rev"])[:40]

    future = pickle.loads(pickle.dumps(S, protocol=4))
    for _ in range(ahead):
        E.step(future)
    candles = [c for c in future["candles"] if c[0] > S["m"] + ahead - 600]
    dump(os.path.join(out, "data", "news.json"), {"papers": future["papers"][-(120 + ahead):], "candles": candles})
    dump(os.path.join(out, "data", "meta.json"), {
        "t0": S["t0"], "period": PERIOD, "m": S["m"], "until": S["m"] + ahead, "pop": len(P), "nfirms": len(F),
        "countries": countries,
        "rich": [[p["id"], p["n"], E.cname(p["c"]), p["job"], round(worth(p))] for p in rich],
        "firms": [[f["n"], E.cname(f["c"]), f["s"], len(f["staff"]), round(f["rev"]), f["c"]] for f in big],
        "wars": [{"a": E.cname(w["a"]), "b": E.cname(w["b"]), "stage": w["stage"], "months": w["months"], "dead": w["dead"]} for w in S["wars"].values()],
        "world": {"oil": round(S["world"]["oil"], 2), "food": round(S["world"]["food"], 2), "temp": S["world"]["temp"],
                  "pandemic": bool(S["world"]["pandemic"]), "tech": S["world"].get("techname", "") if S["world"]["tech"] else ""}})


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("serve", "build"))
    ap.add_argument("--state", default=os.path.join(ROOT, "state.pkl.gz"))
    ap.add_argument("--out", default=os.path.join(ROOT, "site"))
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--ahead", type=int, default=None)
    ap.add_argument("--seed", type=int, default=None)
    a = ap.parse_args()
    seed = a.seed if a.seed is not None else int(time.time())
    S = load(a.state, seed)
    ahead = a.ahead if a.ahead is not None else (72 if a.cmd == "build" else 2)
    t = time.time()
    n = advance(S)
    save(S, a.state)
    export(S, a.out, ahead)
    print(f"推进 {n} 个月，现在是第 {S['m']} 个月，人口 {len(S['P'])}，币价 {S['market']['price']:.1f}，用时 {time.time() - t:.0f} 秒")
    if a.cmd == "build":
        return
    handler = functools.partial(Quiet, directory=a.out)
    server = http.server.ThreadingHTTPServer(("0.0.0.0", a.port), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"打开 http://localhost:{a.port} （Ctrl+C 退出）")
    try:
        while True:
            time.sleep(5)
            if advance(S):
                save(S, a.state)
                export(S, a.out, ahead)
    except KeyboardInterrupt:
        print("已保存，再见")


if __name__ == "__main__":
    main()
