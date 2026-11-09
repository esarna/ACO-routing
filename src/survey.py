from pathlib import Path
import networkx as nx
import pandas as pd

RAW = Path("data/raw")
rows = []
for f in sorted(RAW.glob("*.graphml")):
    try:
        G = nx.read_graphml(f)
    except Exception as e:
        rows.append({"name": f.stem, "error": str(e)})
        continue
    n = G.number_of_nodes()
    missing = sum(
        1 for _, d in G.nodes(data=True)
        if "Latitude" not in d or "Longitude" not in d
    )
    hyper = sum(1 for _, d in G.nodes(data=True) if d.get("hyperedge"))
    H = nx.Graph(G)
    H.remove_edges_from(nx.selfloop_edges(H))
    rows.append({
        "name": f.stem,
        "nodes": n,
        "edges": H.number_of_edges(),
        "missing_coords": missing,
        "missing_frac": round(missing / n, 3) if n else None,
        "hyperedges": hyper,
        "connected": nx.is_connected(H) if n else False,
    })

df = pd.DataFrame(rows)
df.to_csv("data/survey.csv", index=False)

ok = df[(df.missing_frac <= 0.05) & (df.hyperedges == 0) & (df.connected)]
for label, lo, hi in [("mala", 10, 20), ("srednia", 30, 60), ("duza", 100, 200)]:
    print(f"\n== {label} ({lo}-{hi} wezlow) ==")
    print(ok[(ok.nodes >= lo) & (ok.nodes <= hi)].to_string(index=False))