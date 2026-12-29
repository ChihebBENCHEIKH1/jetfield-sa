"""Render a schematic from the offline traffic test trace."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


parser = argparse.ArgumentParser()
parser.add_argument("trace", type=Path)
parser.add_argument("out", type=Path)
args = parser.parse_args()
trace = json.loads(args.trace.read_text())

bg, ink, muted = "#101822", "#edf3f4", "#9eaeb8"
arrival, taxi, departure = "#f2b962", "#6fd8ca", "#c9c1ff"
phases = {entry["name"]: entry["points"] for entry in trace["phases"]}
fig, ax = plt.subplots(figsize=(11.5, 5.7), facecolor=bg, dpi=150)
ax.set_facecolor(bg)
fig.subplots_adjust(top=0.77, left=0.09, right=0.955, bottom=0.17)

north = phases["Landing roll"][0][1]
south = phases["Takeoff roll"][0][1]
for name, y in (("North runway", north), ("South runway", south)):
    ax.hlines(y, 1396, 2090, linewidth=16, color="#273545", capstyle="round", zorder=1)
    ax.hlines(y, 1400, 2086, linewidth=0.9, color="#8e9ca9", linestyle=(0, (7, 7)), zorder=2)
    ax.text(2111, y, name, color=muted, fontsize=9, va="center")

connector_x = phases["Hold short"][0][0]
ax.vlines(connector_x, south, north, linewidth=15, color="#273545", zorder=1)

groups = (
    (("Final approach", "Landing roll"), arrival),
    (("Runway exit", "Taxi", "Hold short", "Line-up"), taxi),
    (("Takeoff roll", "Climb-out"), departure),
)
for names, color in groups:
    track = [point for name in names for point in phases[name]]
    xx, yy, _zz = zip(*track)
    ax.plot(xx, yy, color=color, linewidth=2.8, zorder=3)
    end = track[len(track) * 2 // 3]
    start = track[len(track) * 2 // 3 - 2]
    ax.annotate("", xy=end[:2], xytext=start[:2],
                arrowprops={"arrowstyle": "-|>", "color": color, "lw": 2, "mutation_scale": 16})

for entry, label in zip(trace["parked"], ("Vela", "Orion")):
    x, y, _ = entry["pos"]
    ax.scatter(x, y, s=43, color="#f3d477", edgecolor=bg, linewidth=1.3, zorder=5)
    ax.text(x, y+10, label, ha="center", color=ink, fontsize=9)

ax.scatter(connector_x, phases["Hold short"][0][1], s=32, color=taxi, edgecolor=bg, zorder=5)
ax.annotate("Hold short", xy=phases["Hold short"][0][:2], xytext=(1910, -2552),
            color=ink, fontsize=9, arrowprops={"color": taxi, "arrowstyle": "-", "lw": 0.9})

ax.set_xlim(1080, 2250)
ax.set_ylim(-2630, -2394)
ax.set_xlabel("World X", color=muted, fontsize=9)
ax.set_ylabel("World Y", color=muted, fontsize=9)
ax.tick_params(colors=muted, labelsize=8, length=0)
ax.set_axisbelow(True)
ax.grid(alpha=0.17, color="#8398a6")
for spine in ax.spines.values():
    spine.set_visible(False)

fig.text(0.09, 0.91, "Jetfield  /  Los Santos International", color=ink, fontsize=21, weight="bold")
fig.text(0.09, 0.85, "Scripted traffic route and apron parking", color=muted, fontsize=11)
legend = [
    Line2D([0], [0], color=_color, linewidth=3, label=label)
    for _color, label in ((arrival, "Arrival"), (taxi, "Taxi"), (departure, "Departure"))
]
fig.legend(handles=legend, loc="lower left", bbox_to_anchor=(0.09, 0.025), ncol=3,
           frameon=False, labelcolor=ink, fontsize=9, borderaxespad=0)
fig.text(0.952, 0.039, "Offline script trace", color=muted, ha="right", fontsize=8)
fig.savefig(args.out, facecolor=bg)
