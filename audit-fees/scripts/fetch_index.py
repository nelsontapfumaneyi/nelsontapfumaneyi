"""Fetch ZSE/VFEX issuer lists and per-issuer document indexes from the ZSE website API."""
import json, sys, time, urllib.request, pathlib
B = "https://ds88jcmqc11je.cloudfront.net"
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
def get(u):
    for i in range(3):
        try:
            return json.loads(urllib.request.urlopen(u, timeout=60).read())
        except Exception as e:
            err = e; time.sleep(2)
    raise err
allissuers = []
for ex in ["ZSE", "VFEX"]:
    d = get(f"{B}/api/issuers?exchange={ex}&market=equity")
    items = d if isinstance(d, list) else d.get("data", [])
    allissuers += items
    for it in items:
        docs = get(f"{B}/api/issuer-documents?issuer_id={it['id']}&exchange={ex}")
        (out / f"docs_{ex}_{it['id']}.json").write_text(json.dumps(docs))
        time.sleep(0.3)
(out / "issuers.json").write_text(json.dumps(allissuers, indent=1))
print(len(allissuers), "issuers")
