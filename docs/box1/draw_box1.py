# SPDX-License-Identifier: LicenseRef-PolyForm-Noncommercial-1.0.0
# Draws the BOX1 box-and-cable diagram (docs/BOX1_BOXES_AND_CABLES.md).
# Usage: python3 docs/box1/draw_box1.py   (writes box1_cables.svg and .png here)
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from matplotlib.lines import Line2D

HERE = os.path.dirname(os.path.abspath(__file__))

ETH = "#1f5fbf"
CAN = "#d9730d"
PWR = "#c0392b"
RF = "#555555"
AIR = "#2e8b57"
DCAN = "#7d3c98"

fig, ax = plt.subplots(figsize=(15, 10.2))
ax.set_xlim(0, 15)
ax.set_ylim(-1.0, 9.4)
ax.axis("off")


def box(x, y, w, h, text, lane2=False, opt=False, fs=9):
    style = "round,pad=0.02,rounding_size=0.08"
    ls = "--" if (lane2 or opt) else "-"
    face = "#eef3fb" if lane2 else ("#f7f7f7" if opt else "#ffffff")
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=style, ls=ls, lw=1.4,
                                ec="#222222", fc=face, zorder=3))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, zorder=4)


def cable(xs, ys, color, label=None, lx=None, ly=None, dashed=False, lw=2.2, ha="center"):
    ax.plot(xs, ys, color=color, lw=lw, ls=(0, (5, 3)) if dashed else "-",
            zorder=2, solid_capstyle="round")
    if label:
        ax.text(lx, ly, label, fontsize=7.6, color=color, ha=ha, va="center", zorder=5,
                bbox=dict(fc="white", ec="none", pad=0.6))


def term(x, y):
    ax.add_patch(plt.Rectangle((x - 0.09, y - 0.09), 0.18, 0.18, fc="black", zorder=4))


# Regions
ax.add_patch(plt.Rectangle((0.2, 0.3), 2.1, 8.6, fc="#fbf3e9", ec="none", zorder=0))
ax.text(1.25, 8.65, "FORWARD OF\nFIREWALL", ha="center", fontsize=8.5, color="#8a5a2b")
ax.plot([2.3, 2.3], [0.3, 8.9], color="#8a5a2b", lw=3, zorder=1)
ax.add_patch(plt.Rectangle((2.6, 4.6), 7.2, 4.3, fc="#f4f6f8", ec="#999999", lw=0.8, zorder=0))
ax.text(2.75, 8.65, "PANEL", fontsize=8.5, color="#555555")
ax.text(5.2, 4.2, "BEHIND PANEL / AFT", fontsize=8.5, color="#555555")

# Boxes
box(0.45, 5.6, 1.6, 1.0, "E1 engine\nnode(s)\nCAN-FIX")
box(3.0, 6.9, 2.3, 1.5, "D1 DISPLAY BOX\nlane 1: computer,\ngateway, pyEfis,\nPSU, fan, knob*", fs=8.5)
box(6.8, 6.9, 2.3, 1.5, "D2 DISPLAY BOX\nlane 2 (two-lane IFR)\nsame box", lane2=True, fs=8.5)
box(5.5, 4.75, 1.2, 0.75, "A audio\nbox", fs=8.5)
box(3.0, 1.6, 2.3, 1.3, "S1 SENSOR BOX\nattitude, air data,\nGPS rx (BOX5)", fs=8.5)
box(6.8, 1.6, 2.3, 1.3, "S2 SENSOR BOX\ndifferent sensors\n(two-lane IFR)", lane2=True, fs=8.5)
box(12.8, 5.7, 1.6, 0.9, "M magnetometer\npuck (remote)", fs=8)
box(10.3, 7.4, 2.4, 1.3, "BREAKERS +\nGROUND BLOCK\nMAIN bus / ESS bus\n(CERT13f)", fs=8)
box(10.45, 6.5, 1.5, 0.7, "K remote knob\n(option R)", opt=True, fs=8)
box(10.3, 1.4, 1.8, 0.9, "AP servo 1\n(DroneCAN)", opt=True, fs=8)
box(12.6, 1.4, 1.8, 0.9, "AP servo 2\n(DroneCAN)", opt=True, fs=8)
box(10.7, 2.95, 1.6, 0.7, "AP disconnect\n(servo power)", opt=True, fs=7.5)

# GPS antennas and pitot-static
ax.plot([2.9], [3.55], marker="^", ms=12, color=RF, zorder=4)
ax.text(2.75, 3.85, "GPS ant", fontsize=7.5, color=RF, ha="center")
cable([2.9, 2.9, 3.4], [3.5, 2.9, 2.9], RF, "R1 coax 2", 2.55, 3.1, ha="center", lw=1.6)
ax.plot([9.6], [3.55], marker="^", ms=12, color=RF, zorder=4, alpha=0.6)
cable([9.6, 9.6, 9.1], [3.5, 2.6, 2.6], RF, "R2 2", 9.9, 3.1, dashed=True, lw=1.6)
for dx in (0.0, 0.35, 0.7):
    ax.plot([3.75 + dx, 3.75 + dx], [0.55, 1.6], color=AIR, lw=1.6, ls=":", zorder=2)
ax.text(4.1, 0.42, "N1 pitot / static / AOA (tubes)", fontsize=7.5, color=AIR, ha="center")
for dx in (0.0, 0.35, 0.7):
    ax.plot([7.55 + dx, 7.55 + dx], [0.55, 1.6], color=AIR, lw=1.6, ls=":", zorder=2, alpha=0.6)
ax.text(7.9, 0.42, "N2 (tubes, lane 2)", fontsize=7.5, color=AIR, ha="center")

# Lane links (Ethernet + sensor-box power)
cable([3.7, 3.7], [6.9, 2.9], ETH, "L1 Ethernet +\nsensor power  8", 3.7, 3.35)
cable([7.5, 7.5], [6.9, 2.9], ETH, "L2  8", 7.5, 3.95, dashed=True)
# Crosslink
cable([5.3, 6.8], [7.9, 7.9], ETH, "X1 crosslink\nEthernet 8", 6.05, 8.25, dashed=True)

# CAN-FIX trunk
TY = 6.15
term(0.6, 5.35)
cable([1.25, 1.25, 0.6], [5.6, 5.35, 5.35], CAN, lw=1.6)
cable([2.05, 2.3], [6.1, 6.1], CAN, "C1 5", 2.15, 6.45, lw=2.2)
ax.add_patch(plt.Rectangle((2.22, 5.98), 0.16, 0.24, fc=CAN, ec="black", zorder=4))
ax.text(2.3, 5.72, "bulkhead", fontsize=6.5, ha="center")
cable([2.38, 2.8, 2.8], [6.1, 6.1, TY], CAN)
cable([2.8, 12.8], [TY, TY], CAN)
ax.text(2.95, TY - 0.25, "C2 trunk 5", fontsize=7.6, color=CAN)
ax.text(10.0, TY - 0.25, "C5 trunk 5", fontsize=7.6, color=CAN)
term(14.65, TY)
cable([14.4, 14.65], [TY, TY], CAN, lw=1.6)
for tx, top, lab, dashed in ((4.5, 6.9, "C3 5", False), (8.3, 6.9, "C6 5", True),
                             (6.1, 5.5, "C4 5", False)):
    ax.plot([tx], [TY], marker="s", ms=6, color=CAN, zorder=4)
    yy = (TY + top) / 2
    cable([tx, tx], [TY, top] if top > TY else [TY, top], CAN, lab, tx + 0.32, yy + 0.05,
          dashed=dashed, ha="left")
# Power tee on the trunk
ax.plot([9.6], [TY], marker="s", ms=6, color=PWR, zorder=4)
cable([9.6, 9.6, 10.3], [TY, 7.75, 7.75], PWR, "CP trunk\npower 2 (h2)", 9.62, 6.75, lw=1.6, ha="left")
# Split-V+ tee ahead of C5, puck power from the ESS bus (two-lane)
ax.plot([12.35], [TY], marker="D", ms=7, color=PWR, zorder=4)
cable([12.35, 12.35, 12.7], [TY, 7.55, 7.55], PWR, None, dashed=True, lw=1.6)
ax.text(12.45, 6.95, "PM ESS 2 (h2)\nsplit-V+ tee", fontsize=7.2, color=PWR, ha="left")
# Remote knob drop
ax.plot([11.2], [TY], marker="s", ms=6, color=CAN, zorder=4)
cable([11.2, 11.2], [TY, 6.5], CAN, lw=1.8, dashed=True)
ax.text(11.3, 5.85, "K1 5 (option R)", fontsize=7.4, color=CAN)

# Power feeds
cable([10.3, 9.95, 9.95, 5.3], [8.45, 8.45, 8.75, 8.75], PWR, "P2 ESS  2 (h2)", 8.0, 8.75,
      dashed=True, lw=1.6)
cable([10.3, 9.8, 9.8, 4.15, 4.15], [8.6, 8.6, 9.1, 9.1, 8.4], PWR, "P1 MAIN 2 (h2)", 6.9, 9.1,
      lw=1.6)
cable([10.3, 10.05, 10.05, 6.7], [7.5, 7.5, 5.1, 5.1], PWR, "PA 2 (h2)", 8.0, 5.1, lw=1.6)

# Autopilot servo bus (private DroneCAN, from S1)
cable([5.3, 5.8, 5.8, 9.8, 9.8, 10.3], [1.85, 1.85, 1.05, 1.05, 1.85, 1.85], DCAN, "V1 servo bus 5 (from S1)", 9.0, 1.05, dashed=True)
cable([12.1, 12.6], [1.85, 1.85], DCAN, "V2 5", 12.35, 2.1, dashed=True)
term(14.6, 1.85)
cable([14.4, 14.6], [1.85, 1.85], DCAN, lw=1.6, dashed=True)
cable([11.5, 11.5], [2.95, 2.3], PWR, "VP 2 (h4)", 11.95, 2.62, dashed=True, lw=1.6)
cable([11.5, 11.5, 12.7], [3.65, 4.3, 4.3], PWR, None, dashed=True, lw=1.6)
ax.text(12.75, 4.3, "to AP breaker", fontsize=7, color=PWR, va="center")

# Legend
handles = [
    Line2D([], [], color=ETH, lw=2.2, label="Ethernet (M12 X-coded, 8 conductors)"),
    Line2D([], [], color=CAN, lw=2.2, label="CAN-FIX trunk / drop (M12 A-coded, 5: V+ V- H L shield)"),
    Line2D([], [], color=DCAN, lw=2.2, label="Autopilot servo bus, DroneCAN, own bus (M12 A-coded 5)"),
    Line2D([], [], color=PWR, lw=1.6, label="Power feed (M12 T-coded, 2; flying leads at breaker)"),
    Line2D([], [], color=RF, lw=1.6, label="GPS coax"),
    Line2D([], [], color=AIR, lw=1.6, ls=":", label="Pitot / static / AOA tubing"),
    Line2D([], [], color="black", marker="s", ls="none", label="120 Ohm terminator (harness part)"),
    Line2D([], [], color="#333333", lw=1.4, ls="--", label="Dashed: two-lane IFR addition, or option"),
]
ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.0, 0.0), fontsize=7.6,
          frameon=True, ncol=2)
ax.text(14.9, -0.55, "Number on a cable = conductors.  (hN) = hand-made terminations.\n"
        "* knob on the display front (option F) or remote (option R).",
        fontsize=7.6, ha="right", va="center")
ax.set_title("BOX1: boxes and cables. Day VFR solid; two-lane IFR additions dashed", fontsize=11)

fig.tight_layout()
fig.savefig(os.path.join(HERE, "box1_cables.svg"))
fig.savefig(os.path.join(HERE, "box1_cables.png"), dpi=110)
print("wrote box1_cables.svg and box1_cables.png")
