"""
Step 3 (optional) - comparison chart from caspian_simulation.csv -> caspian_comparison.png.

Fixes vs. the previous version
  * paths relative to this file,
  * explicit x positions + set_xticks (no categorical-axis / set_xticklabels warning, and
    stations with NaN values keep their slot instead of silently disappearing),
  * stations without wave data are annotated "no wave data" instead of showing an empty bar,
  * plt.show() only on an interactive backend (no hang/warning on headless machines).
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from caspian_config import PLOT_PNG, SIM_CSV

if not SIM_CSV.exists():
    raise FileNotFoundError(f"{SIM_CSV} not found - run simulate_caspian.py first.")

df = pd.read_csv(SIM_CSV)
labels = [s.replace(" (", "\n(") for s in df["Station"]]
x = np.arange(len(df))
width = 0.35

fig, axes = plt.subplots(2, 2, figsize=(14, 9))
fig.suptitle(
    "Caspian Coastline Simulation Summary (ERA5)",
    fontsize=15,
    fontweight="bold",
    y=0.98
)


def style(ax, title, ylabel, zero_line=False):
    ax.set_title(title, fontsize=10, pad=10)
    ax.set_ylabel(ylabel, fontsize=9)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=15, ha="right", fontsize=8)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    if zero_line:
        ax.axhline(0, color="black", linewidth=0.8)


def bar_with_nan_marks(ax, col):
    vals = pd.to_numeric(df[col], errors="coerce").to_numpy(dtype=float)
    ax.bar(x, np.nan_to_num(vals, nan=0.0), width=0.6)
    for xi, v in zip(x, vals):
        if np.isnan(v):
            ax.annotate("no wave data", (xi, 0), ha="center", va="bottom", fontsize=8, color="crimson")


# 1. Mean & max wind
ax = axes[0, 0]
ax.bar(x - width / 2, df["Mean_Wind_ms"], width=width, label="Mean Wind (m/s)")
ax.bar(x + width / 2, df["Max_Wind_ms"], width=width, label="Max hourly Wind (m/s)")
ax.set_ylim(0, float(df["Max_Wind_ms"].max()) * 1.25)
ax.legend(loc="upper left", ncol=2, fontsize=8)
style(ax, "Wind Speed by Station", "m/s")

# 2. Breaking wave height
bar_with_nan_marks(axes[0, 1], "Hb_est_m")
style(axes[0, 1], "Estimated Breaking Wave Height (Hb)\n(offshore Hs capped)", "m")

# 3. Longshore current
bar_with_nan_marks(axes[1, 0], "Longshore_Vel_ms")
style(axes[1, 0], "Longshore Current Velocity\n(+ = drift to left facing sea)", "m/s", zero_line=True)

# 4. Sediment transport
bar_with_nan_marks(axes[1, 1], "Sediment_Q_m3_yr")
style(axes[1, 1], "Annual Longshore Sediment Transport\n(CERC estimate using period-mean inputs)", "m^3 / yr", zero_line=True)

plt.tight_layout(rect=[0.02, 0.04, 0.98, 0.94])
plt.savefig(PLOT_PNG, dpi=200, bbox_inches="tight")
print(f"Chart saved to {PLOT_PNG}")

if "agg" not in plt.get_backend().lower():
    plt.show()
plt.close(fig)
