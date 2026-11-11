from pathlib import Path

import networkx as nx
import pandas as pd

from src.config import MAX_MISSING_COORDS_FRAC

RAW = Path("data/raw")
SIZES = [("mala", 10, 20), ("srednia", 30, 60), ("duza", 100, 200)]


def survey(raw_dir=RAW):
    rows = []
    for f in sorted(Path(raw_dir).glob("*.graphml")):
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
    return pd.DataFrame(rows)


if __name__ == "__main__":
    df = survey()
    df.to_csv("data/survey.csv", index=False)

    ok = df[(df.missing_frac <= MAX_MISSING_COORDS_FRAC) & (df.hyperedges == 0) & (df.connected)]
    for label, lo, hi in SIZES:
        print(f"\n== {label} ({lo}-{hi} wezlow) ==")
        print(ok[(ok.nodes >= lo) & (ok.nodes <= hi)].to_string(index=False))
