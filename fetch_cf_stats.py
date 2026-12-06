"""拉取 Cloudflare Web Analytics 数据，写进 /stats/ 的趋势区。

凭据在仓库根目录 .env.cloudflare（已 gitignore）：
  CF_ACCOUNT_ID / CF_API_TOKEN / CF_HOST

为什么按 requestHost 过滤而不是 siteTag：这个账号的 RUM 站点是用
token 方式注册的，site_info 管理接口不接受该令牌，但 GraphQL 按
requestHost 过滤完全可用。

拿不到凭据、接口为空时写 ok=false：页面显示占位卡片，绝不编造数字。
"""
import json, os, sys, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone

ROOT = "/home/box/work/borling-blog"
ENV_FILE = os.path.join(ROOT, ".env.cloudflare")
OUT = "/tmp/cf_stats.json"
API = "https://api.cloudflare.com/client/v4/graphql"
DAYS = 30


def load_env():
    if not os.path.exists(ENV_FILE):
        return {}
    env = {}
    for line in open(ENV_FILE, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    return env


def gql(token, query, variables):
    payload = json.dumps({"query": query, "variables": variables}).encode()
    req = urllib.request.Request(API, data=payload, method="POST", headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    })
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.loads(r.read())


def fetch(acc, token, host, days=DAYS):
    """按 7 天分段查询再合并。

    rumPageloadEventsAdaptiveGroups 用 requestHost 过滤时，窗口超过约 8 天
    会整体返回空（实测 8 天有数据、10 天归零）。分段规避，每段 ≤7 天。
    """
    end = datetime.now(timezone.utc).date()
    total_start = end - timedelta(days=days - 1)

    Q = """
    query($acct: String!, $from: Date, $to: Date, $host: String) {
      viewer {
        accounts(filter: {accountTag: $acct}) {
          daily: rumPageloadEventsAdaptiveGroups(
            filter: {date_geq: $from, date_leq: $to, requestHost: $host}
            limit: 400
          ) { count sum { visits } dimensions { date } }

          paths: rumPageloadEventsAdaptiveGroups(
            filter: {date_geq: $from, date_leq: $to, requestHost: $host}
            limit: 20
          ) { count dimensions { requestPath } }

          refs: rumPageloadEventsAdaptiveGroups(
            filter: {date_geq: $from, date_leq: $to, requestHost: $host}
            limit: 20
          ) { count dimensions { refererHost } }

          countries: rumPageloadEventsAdaptiveGroups(
            filter: {date_geq: $from, date_leq: $to, requestHost: $host}
            limit: 20
          ) { count dimensions { countryName } }
        }
      }
    }
    """

    daily_map, paths_c, refs_c, ctry_c = {}, {}, {}, {}
    seg_start = total_start
    segs = 0
    while seg_start <= end:
        seg_end = min(seg_start + timedelta(days=6), end)  # 含首尾共 7 天
        segs += 1
        d = gql(token, Q, {"acct": acc, "from": str(seg_start),
                           "to": str(seg_end), "host": host})
        if d.get("errors"):
            raise RuntimeError(json.dumps(d["errors"], ensure_ascii=False)[:200])
        accs = ((d.get("data") or {}).get("viewer") or {}).get("accounts") or []
        if not accs:
            raise RuntimeError("no account in response")
        b = accs[0]
        for r in b.get("daily") or []:
            k = r["dimensions"]["date"]
            daily_map[k] = {"views": r["count"],
                            "visits": ((r.get("sum") or {}).get("visits") or 0)}
        for r in b.get("paths") or []:
            p = r["dimensions"]["requestPath"] or "/"
            paths_c[p] = paths_c.get(p, 0) + r["count"]
        for r in b.get("refs") or []:
            h = r["dimensions"]["refererHost"] or "直接访问"
            refs_c[h] = refs_c.get(h, 0) + r["count"]
        for r in b.get("countries") or []:
            n = r["dimensions"]["countryName"] or "未知"
            ctry_c[n] = ctry_c.get(n, 0) + r["count"]
        seg_start = seg_end + timedelta(days=1)

    daily = []
    cur = total_start
    while cur <= end:
        k = str(cur)
        v = daily_map.get(k)
        daily.append({"date": k,
                      "views": v["views"] if v else 0,
                      "visits": v["visits"] if v else 0})
        cur += timedelta(days=1)

    paths = [{"path": k, "views": v}
             for k, v in sorted(paths_c.items(), key=lambda x: -x[1])[:10]]
    refs = [{"host": k, "views": v}
            for k, v in sorted(refs_c.items(), key=lambda x: -x[1])[:8]]
    countries = [{"name": k, "views": v}
                 for k, v in sorted(ctry_c.items(), key=lambda x: -x[1])[:8]]

    body = {"daily": daily, "paths": paths, "refs": refs, "countries": countries}
    return body, total_start, end


def main():
    env = load_env()
    acc, token = env.get("CF_ACCOUNT_ID"), env.get("CF_API_TOKEN")
    host = env.get("CF_HOST") or "borling.daydayupup.com"
    if not (acc and token):
        print("未配置 Cloudflare 凭据，跳过趋势数据")
        json.dump({"ok": False, "reason": "no_credentials"}, open(OUT, "w"))
        return 0

    try:
        body, start, end = fetch(acc, token, host)
    except urllib.error.HTTPError as e:
        print("接口报错", e.code, e.read()[:200].decode("utf-8", "ignore"))
        json.dump({"ok": False, "reason": f"http_{e.code}"}, open(OUT, "w"))
        return 0
    except Exception as e:
        print("拉取失败:", e)
        json.dump({"ok": False, "reason": str(e)[:100]}, open(OUT, "w"))
        return 0

    daily = body["daily"]
    paths = body["paths"]
    refs = body["refs"]
    countries = body["countries"]

    total_views = sum(d["views"] for d in daily)
    total_visits = sum(d["visits"] for d in daily)

    if total_views == 0:
        print(f"近 {DAYS} 天 {host} 暂无浏览数据（beacon 刚接入，需要等真实访问）")
        json.dump({"ok": False, "reason": "no_data", "host": host,
                   "checked": str(end)}, open(OUT, "w"))
        return 0

    out = {"ok": True, "host": host, "daily": daily, "paths": paths,
           "refs": refs, "countries": countries,
           "total_views": total_views, "total_visits": total_visits,
           "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
    json.dump(out, open(OUT, "w"), ensure_ascii=False, indent=1)
    print(f"OK  {host} 近 {len(daily)} 天：浏览 {total_views}，访问 {total_visits}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
