"""外部检索只使用已公开的标的查询词。检索命中仅进入线索队列。"""
import json
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree
from concurrent.futures import ThreadPoolExecutor

def read_url(url):
    with urlopen(Request(url, headers={"User-Agent":"SiliconDue-Course/1.0"}), timeout=6) as response:
        return response.read(1_000_000)

def search_web(query, pack, fetch=read_url):
    services = {
        "Crossref": "https://api.crossref.org/works?" + urlencode(
            {"query.bibliographic":query + " " + pack["search"], "rows":3, "select":"title,URL"}),
        "Bing News RSS": "https://www.bing.com/news/search?" + urlencode({"q":query, "format":"rss"})}
    def search(item):
        service, url = item
        try:
            raw = fetch(url)
            if service == "Crossref":
                hits = [(r["title"][0],r["URL"]) for r in json.loads(raw)["message"]["items"] if r.get("title")]
            else:
                hits = [(r.findtext("title"),r.findtext("link")) for r in ElementTree.fromstring(raw).findall(".//item")[:3]]
            results = [{"title":t,"url":u,"service":service} for t,u in hits if t and u and urlsplit(u).scheme in ("https","http")]
            return {"service":service,"state":"有候选" if results else "无候选","results":results}
        except (OSError, ValueError, KeyError, TypeError, ElementTree.ParseError) as exc:
            return {"service":service,"state":"不可用，保留快照","error":type(exc).__name__,"results":[]}
    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(search,services.items()))

