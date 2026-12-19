"""AUR-056d Figure 3 (revision): example forecast map redrawn from the final results package with a plain-language
title, a full-width overview panel (d), and no pipeline jargon in the figure (details are in the caption).

Data: example_map in <PACKAGE>/b8_input.json (the window chosen by the pre-run, label-blind rule).
Nothing is recomputed; the plotted values are the package values.
No coastline or border layer: no offline basemap is available on this machine and the kit runs without network.
Needs matplotlib (not in the render venv). Run with the results-package venv (read-only use):
  /Users/leo/Aurora_Prepublication/AUR-054-real/.venv/bin/python -B make_figure3.py [PACKAGE_DIR]
Writes figures/figure_3_example_map.pdf (vector frame, raster-free patches) and .png (600 dpi).
"""
import json
import sys
from math import cos, radians
from pathlib import Path

import matplotlib as mpl

mpl.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import PatchCollection  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

HERE = Path(__file__).resolve().parent
mpl.rcParams.update({
    'font.family': 'DejaVu Sans', 'font.size': 8, 'axes.labelsize': 8, 'axes.titlesize': 8.5, 'xtick.labelsize': 7.5,
    'ytick.labelsize': 7.5, 'legend.fontsize': 8, 'axes.spines.top': False, 'axes.spines.right': False,
    'pdf.fonttype': 42, 'pdf.compression': 6, 'savefig.facecolor': 'white', 'svg.hashsalt': 'aur056d', 'path.simplify': False})


def zoom_box(cells):
    """Same label-blind rule as the package figure: 5th-95th percentile of cell centres, padded 2 degrees, >= 12 degrees."""
    def span(vals):
        v = sorted(vals)
        lo, hi = v[int(0.05 * (len(v) - 1))] - 2, v[int(round(0.95 * (len(v) - 1)))] + 2
        if hi - lo < 12:
            mid = (hi + lo) / 2
            lo, hi = mid - 6, mid + 6
        return lo, hi
    return (span([c['lon_floor'] + c['cell_deg'] / 2 for c in cells]),
            span([c['lat_floor'] + c['cell_deg'] / 2 for c in cells]))


def main(pkg_dir):
    em = json.loads((Path(pkg_dir) / 'b8_input.json').read_text())['example_map']
    cells = em['cells']
    cmap, norm = mpl.colormaps['cividis'], mpl.colors.Normalize(0, 1)
    out_col = {1: '#0072B2', 0: '#E69F00'}
    (x0, x1), (y0, y1) = zoom_box(cells)
    fig = plt.figure(figsize=(7.0, 6.6))
    top = {1: (0.075, 0.655, 0.255, 0.235), 2: (0.385, 0.655, 0.255, 0.235), 3: (0.695, 0.655, 0.255, 0.235)}

    def draw(ax, colours, lw):
        patches = [Rectangle((c['lon_floor'], c['lat_floor']), c['cell_deg'], c['cell_deg']) for c in cells]
        ax.add_collection(PatchCollection(patches, facecolors=colours, edgecolors='#333333', linewidths=lw))
        ax.grid(color='#E1E7EB', lw=0.5)

    for k, (key, name) in enumerate((('p_history', 'History-aware model'), ('p_latest', 'Latest-only model')), start=1):
        ax = fig.add_axes(top[k])
        draw(ax, [cmap(norm(c[key])) for c in cells], 0.3)
        ax.set(xlim=(x0, x1), ylim=(y0, y1))
        ax.set_aspect(1.0 / cos(radians((y0 + y1) / 2)), adjustable='box')
        ax.set_title(f'({"ab"[k - 1]}) {name}', loc='left')
        ax.set_xlabel('Longitude (°E)')
        if k == 1:
            ax.set_ylabel('Latitude (°N)')
    ax = fig.add_axes(top[3])
    draw(ax, [out_col[c['outcome']] for c in cells], 0.3)
    ax.set(xlim=(x0, x1), ylim=(y0, y1))
    ax.set_aspect(1.0 / cos(radians((y0 + y1) / 2)), adjustable='box')
    ax.set_title('(c) What observers reported', loc='left')
    ax.set_xlabel('Longitude (°E)')
    handles = [Rectangle((0, 0), 1, 1, facecolor=out_col[v], edgecolor='#333333', lw=0.3) for v in (1, 0)]
    ax.legend(handles, ['Aurora seen', 'Not seen'], loc='upper center', bbox_to_anchor=(0.5, -0.2), ncols=2,
              frameon=False, fontsize=8)
    cax = fig.add_axes((0.075, 0.565, 0.565, 0.016))
    fig.colorbar(mpl.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax, orientation='horizontal',
                 label='Forecast probability that the aurora is reported seen')
    lats = [c['lat_floor'] for c in cells]
    lons = [c['lon_floor'] for c in cells]
    ax = fig.add_axes((0.075, 0.065, 0.875, 0.38))
    draw(ax, [cmap(norm(c['p_history'])) for c in cells], 0.25)
    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, edgecolor='#CC0000', lw=1.0, ls='--'))
    ax.set(xlim=(min(lons) - 4, max(lons) + 5), ylim=(min(lats) - 4, max(lats) + 5))
    ax.set_aspect(1.0 / cos(radians((min(lats) + max(lats)) / 2)), adjustable='datalim')
    ax.set_title('(d) Every cell with a report in this half-hour (history-aware model); dashed box = area shown in (a)–(c)',
                 loc='left')
    ax.set_xlabel('Longitude (°E)')
    ax.set_ylabel('Latitude (°N)')
    fig.text(0.075, 0.985, 'Forecasts issued one hour ahead and what observers reported,\n'
             'one half-hour during the May 2024 geomagnetic storm (development data)',
             fontsize=9.5, weight='bold', ha='left', va='top')
    stem = HERE / 'figures' / 'figure_3_example_map'
    fig.savefig(f'{stem}.pdf', metadata={'Title': 'Example forecast map (development data)', 'Creator': 'AUR-056d make_figure3.py',
                                         'Producer': f'matplotlib {mpl.__version__}', 'CreationDate': None, 'ModDate': None})
    fig.savefig(f'{stem}.png', dpi=600, metadata={'Title': 'Example forecast map (development data)', 'Software': None})
    plt.close(fig)
    print('figure 3 written:', stem, 'cells', len(cells), 'window', em['window_start_utc'])


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else (HERE / 'PACKAGE').read_text().strip())
