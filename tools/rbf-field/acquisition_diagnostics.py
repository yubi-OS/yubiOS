"""Exploratory Q19 decomposition. Error enrichment and repairability are separate."""
import argparse
from scipy.stats import hypergeom
from acquisition import BUDGET, POLICIES, load, write, Path


def describe(rows):
    eligible = [r for r in rows if r["fused"]]
    misses = [r for r in eligible if r["shared"]]
    repairs = sum(r["fused"][0] == r["label"] for r in misses)
    result = {}
    for key in POLICIES:
        chosen = [r for r in eligible if r["ranks"][key] <= BUDGET]
        shared = [r for r in chosen if r["shared"]]
        recovered = sum(r["fused"][0] == r["label"] for r in shared)
        result[key] = dict(requests=len(chosen), chars=sum(r["chars"] for r in chosen),
            description_fields=sum("description" in r["fields"] for r in chosen),
            shared_found=len(shared), recovered=recovered,
            shared_outside=len(misses)-len(shared), recovered_outside=repairs-recovered,
            shared_count_upper_p=float(hypergeom.sf(len(shared)-1,len(eligible),len(misses),len(chosen))),
            recovered_given_shared_upper_p=float(hypergeom.sf(recovered-1,len(misses),repairs,len(shared))))
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("replay", type=Path)
    folder = p.parse_args().replay
    write(folder / "diagnostics.json", describe(load(folder / "readings.json")))
