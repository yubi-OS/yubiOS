"""Rate-distortion support points and observed decisions on the same 16 directions."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from q47_model import D, load
from q47_data import N


def plot():
    a = load(D / "information.json")
    r = load(D / "results.json")["primary"]
    plt.rcParams.update(
        {
            "svg.fonttype": "none",
            "svg.hashsalt": "SSM47",
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "text.color": "#19314d",
            "axes.labelcolor": "#19314d",
            "axes.edgecolor": "#a9b9c9",
        }
    )
    fig, ax = plt.subplots(
        1, 2, figsize=(11, 5.4), gridspec_kw={"width_ratios": [1.4, 1]}
    )
    fig.subplots_adjust(top=0.76, bottom=0.23, wspace=0.38, left=0.08, right=0.95)
    fig.text(
        0.055,
        0.91,
        "SSM   /   Q47     •     Primary panel",
        fontsize=11,
        color="#206e79",
        weight="bold",
    )
    fig.text(
        0.055,
        0.825,
        "Semantic cost and delivery under the same check budget",
        fontsize=17,
        weight="bold",
    )
    values = list(a["rateDistortion"].values())
    x = [v["distortion"] for v in values]
    y = [v["bits"] for v in values]
    colors = ["#164f82", "#bc552f"]
    ax[0].plot(x, y, ".-", color="#56877f", label="Finite reference")
    for j, name in enumerate(("passive", "selected")):
        z = a["primary"]["post"]["information"][name]
        for head, style in zip(("native", "phase"), ("o", "x")):
            ax[0].scatter(
                z[head]["distortion"],
                z[head]["bits"][-1],
                color=colors[j],
                marker=style,
                s=60,
                label=name.capitalize() + " · " + head,
                zorder=5,
            )
    ax[0].set(
        xlabel="Mean loss (reversal 1, other event 2)",
        ylabel="Mutual information (bits)",
        xlim=(-0.08, 2),
        ylim=(-0.1, 4.24),
    )
    ax[0].legend(loc="upper right", frameon=False, fontsize=9)
    a1 = ax[1]
    for j, name in enumerate(("passive", "selected")):
        for k, arm in enumerate(("fixed", "uniform")):
            count = r["arms"][arm]["strata"]["paid"]["joint"][name]
            rate = count / (N * 96) * 100
            pos = 1 - k + 0.15 - 0.3 * j
            a1.barh(pos, rate, height=0.24, color=colors[j])
            a1.text(rate + 1, pos, f"{rate:.2f}%", va="center", fontsize=9)
    a1.set(
        yticks=[0, 1],
        yticklabels=["Uniform", "Gap"],
        xlabel="Joint deliveries per 100 inputs",
        xlim=(0, 50),
    )
    for axis in ax:
        axis.spines[["right", "top"]].set_visible(False)
        axis.tick_params(colors="#4b6175")
        axis.grid(axis="x", color="#e5eaf0")
        axis.set_axisbelow(True)
    fixed = r["arms"]["fixed"]
    fig.text(
        0.055,
        0.075,
        f"Left   •   Equal-weight eligible directions. Reader points can overlap. Right   •   48 checks per 96 inputs, with silence counted as failure.",
        fontsize=9,
    )
    fig.text(
        0.055,
        0.032,
        f"Gap order   /   {fixed['checks']:,} checks, {fixed['bytesSum'][2]:,} passive vs {fixed['bytesSum'][1]:,} selected UTF-8 bytes. Each positive returns 4,096 bytes.",
        fontsize=9,
    )
    fig.savefig(D / "cost.svg", metadata={"Date": None})
    out = D / "cost.svg"
    out.write_text(
        "\n".join(line.rstrip() for line in out.read_text().splitlines()) + "\n"
    )


if __name__ == "__main__":
    plot()
