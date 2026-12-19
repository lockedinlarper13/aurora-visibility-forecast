"""Figures (runbook B8 item 2) as vector PDF and 600-dpi PNG, with per-value trace records.

Every plotted or annotated number is returned as a trace record (output, locator, Num).
"""
import textwrap
from math import cos, radians

import matplotlib as mpl

mpl.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import PatchCollection  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from .schema import LEADS, MODELS, sensitivity_label  # noqa: E402
from .tables import MODEL_NAME, Num  # noqa: E402

# Okabe-Ito colour-blind-safe palette; cividis colormap for probability maps.
COL = {'history': '#0072B2', 'latest': '#D55E00', 'summary': '#000000', 'grey': '#666666'}
MARK = {'history': 'o', 'latest': 's'}
mpl.rcParams.update({
    'font.family': 'DejaVu Sans', 'font.size': 8, 'axes.labelsize': 8, 'axes.titlesize': 8.5,
    'xtick.labelsize': 8, 'ytick.labelsize': 8, 'legend.fontsize': 8,
    'axes.spines.top': False, 'axes.spines.right': False, 'pdf.fonttype': 42,
    'pdf.compression': 6, 'savefig.facecolor': 'white', 'svg.hashsalt': 'aur054',
    'path.simplify': False})
WIDTH_IN = 7.0  # two-column print width; fonts are >= 8 pt at this size


def _stamp(fig, scope, banner=None):
    """Watermark and footer. SYNTHETIC outputs carry a large diagonal stamp; TEST builds of a real but
    incomplete run (AUR-054-real) carry a footer naming the analyses not in that run."""
    if banner and scope != 'SYNTHETIC':
        fig.text(0.01, 0.005, textwrap.fill(banner, 150), fontsize=7, color='#B00020', ha='left', va='bottom')
    if scope == 'SYNTHETIC':
        fig.text(0.5, 0.5, 'SYNTHETIC FIXTURE\nNOT RESULTS', fontsize=34, color='#B00020', alpha=0.16,
                 ha='center', va='center', rotation=28, weight='bold', zorder=1000)
        fig.text(0.01, 0.005, 'SYNTHETIC fixture output: invented values that test rendering only; '
                 'not observations, forecasts or results.', fontsize=8, color='#B00020', ha='left', va='bottom')


def save(fig, outdir, stem, title, scope):
    meta_pdf = {'Title': title, 'Subject': f'{scope} AUR-054 output', 'Creator': 'AUR-054 aur054.figures',
                'Producer': f'matplotlib {mpl.__version__}', 'CreationDate': None, 'ModDate': None}
    fig.savefig(outdir / f'{stem}.pdf', metadata=meta_pdf)
    fig.savefig(outdir / f'{stem}.png', dpi=600,
                metadata={'Title': title, 'Description': f'{scope} AUR-054 output', 'Software': None})
    plt.close(fig)
    return [f'{stem}.pdf', f'{stem}.png']


def fig1_reliability(r, outdir, prefix, scope, banner=None):
    stem = prefix + 'fig1_reliability'
    trace = []
    # Fixed layouts only: constrained layout produced last-digit coordinate jitter between in-process rebuilds.
    fig, axes = plt.subplots(2, 3, figsize=(WIDTH_IN, 5.2))
    fig.subplots_adjust(left=0.08, right=0.985, bottom=0.12, top=0.95, wspace=0.42, hspace=0.42)
    for k, lead in enumerate(LEADS):
        ax = axes.flat[k]
        ax.plot([0, 1], [0, 1], color=COL['grey'], lw=0.8, ls=':', label='Perfect reliability')
        for m in MODELS:
            bins = r['by_lead'][lead]['reliability'][m]
            xs, ys = [], []
            for i, b in enumerate(bins):
                base = f'by_lead.{lead}.reliability.{m}[{i}]'
                xs.append(b['mean_probability'])
                ys.append(b['observed_rate'])
                trace.append((stem, f'panel={k + 1};lead={lead};series={m};bin={b["bin"]};x',
                              Num(b['mean_probability'], 'prob', f'{base}.mean_probability', 'bin mean probability')))
                trace.append((stem, f'panel={k + 1};lead={lead};series={m};bin={b["bin"]};y',
                              Num(b['observed_rate'], 'prob', f'{base}.observed_rate', 'bin observed rate')))
            ax.plot(xs, ys, marker=MARK[m], ms=3.5, lw=1.0, color=COL[m], label=MODEL_NAME[m])
        n = r['by_lead'][lead]['brier']['n']
        trace.append((stem, f'panel={k + 1};lead={lead};annotation=n',
                      Num(n, 'count', f'by_lead.{lead}.brier.n', 'jointly scored rows (panel annotation)')))
        ax.set_title(f'({"abcde"[k]}) Lead {lead} min, n = {n}', loc='left')
        ax.set(xlim=(0, 1), ylim=(0, 1), xlabel='Mean forecast probability', ylabel='Observed frequency')
        ax.set_aspect('equal')
        ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0], ['0', '0.25', '0.5', '0.75', '1'])
        ax.grid(color='#E1E7EB', lw=0.6)
    leg = axes.flat[5]
    leg.axis('off')
    h, lab = axes.flat[0].get_legend_handles_labels()
    leg.legend(h, lab, loc='center', frameon=False,
               title='Ten equal-count bins of\ncalibrated probability on\njointly scored rows')
    _stamp(fig, scope, banner)
    return save(fig, outdir, stem, 'Reliability diagrams by lead', scope), trace


def fig2_paired_differences(r, outdir, prefix, scope, banner=None):
    stem = prefix + 'fig2_paired_differences'
    trace = []
    fig, ax = plt.subplots(figsize=(WIDTH_IN, 3.3))
    fig.subplots_adjust(left=0.15, right=0.985, bottom=0.25, top=0.9)
    xs = list(range(len(LEADS))) + [len(LEADS) + 0.6]
    labels = [f'{l} min' for l in LEADS] + ['Equal-weight\nsummary']
    for x, lead in zip(xs, LEADS):
        d = r['by_lead'][lead]['brier']['delta']
        iv = r['lead_intervals'][lead]['interval_95']
        trace.append((stem, f'lead={lead};point', Num(d, 'delta', f'by_lead.{lead}.brier.delta', 'paired difference')))
        if d is not None:
            ax.plot([x], [d], marker='o', color=COL['history'], ms=5, zorder=3)
        if iv:
            ax.vlines(x, iv[0], iv[1], color=COL['history'], lw=1.6)
            for j, v in enumerate(iv):
                trace.append((stem, f'lead={lead};interval[{j}]',
                              Num(v, 'delta', f'lead_intervals.{lead}.interval_95[{j}]', 'per-lead 95% interval end')))
    p = r['primary']
    trace.append((stem, 'summary;point', Num(p['estimate'], 'delta', 'primary.estimate', 'primary summary')))
    if p['estimate'] is not None:
        ax.plot([xs[-1]], [p['estimate']], marker='D', color=COL['summary'], ms=6, zorder=3)
    if p['interval_95']:
        ax.vlines(xs[-1], *p['interval_95'], color=COL['summary'], lw=2.0)
        for j, v in enumerate(p['interval_95']):
            trace.append((stem, f'summary;interval[{j}]',
                          Num(v, 'delta', f'primary.interval_95[{j}]', 'primary 95% interval end')))
    ax.axhline(0, color=COL['grey'], lw=0.8)
    ax.axvline(len(LEADS) - 0.2, color='#CCCCCC', lw=0.6, ls='--')
    ax.set_xticks(xs, labels)
    ax.set_ylabel('Brier difference\n(history-aware minus latest-only)')
    ax.set_xlabel('Lead time')
    ax.set_title('Below zero favours the history-aware model. Bars: 95% block-bootstrap percentile intervals.',
                 loc='left', fontsize=8, color=COL['grey'])
    ax.grid(axis='y', color='#E1E7EB', lw=0.6)
    _stamp(fig, scope, banner)
    return save(fig, outdir, stem, 'Paired Brier differences by lead', scope), trace


def _zoom_box(cells):
    """Label-blind zoom box from cell positions only: 5th-95th percentile of cell centres, padded 2 degrees,
    at least 12 degrees on each side. Cells outside the box are still drawn in the overview panel (d)."""
    def span(vals):
        v = sorted(vals)
        lo, hi = v[int(0.05 * (len(v) - 1))], v[int(round(0.95 * (len(v) - 1)))]
        lo, hi = lo - 2, hi + 2
        if hi - lo < 12:
            mid = (hi + lo) / 2
            lo, hi = mid - 6, mid + 6
        return lo, hi
    return (span([c['lon_floor'] + c['cell_deg'] / 2 for c in cells] or [0]),
            span([c['lat_floor'] + c['cell_deg'] / 2 for c in cells] or [0]))


def fig3_example_map(r, outdir, prefix, scope, banner=None):
    """AUR-054-real layout: (a, b) model probabilities and (c) reported outcomes in a label-blind zoom box;
    (d) every cell at full extent (history-aware probability) with the zoom box outlined."""
    stem = prefix + 'fig3_example_map_development_data'
    em = r['example_map']
    trace = []
    cells = em['cells']
    fig = plt.figure(figsize=(WIDTH_IN, 6.9))
    cmap, norm = mpl.colormaps['cividis'], mpl.colors.Normalize(0, 1)
    (x0, x1), (y0, y1) = _zoom_box(cells)
    lats = [c['lat_floor'] for c in cells] or [0]
    lons = [c['lon_floor'] for c in cells] or [0]
    boxes = {1: (0.08, 0.545, 0.36, 0.34), 2: (0.52, 0.545, 0.36, 0.34),
             3: (0.08, 0.14, 0.36, 0.34), 4: (0.52, 0.14, 0.36, 0.34)}
    out_col = {1: '#0072B2', 0: '#E69F00', None: '#DDDDDD'}

    def panel(k, values, colour_of, title, full):
        ax = fig.add_axes(boxes[k])
        patches, colours = [], []
        for c, v in zip(cells, values):
            patches.append(Rectangle((c['lon_floor'], c['lat_floor']), c['cell_deg'], c['cell_deg']))
            colours.append(colour_of(v))
        ax.add_collection(PatchCollection(patches, facecolors=colours, edgecolors='#333333',
                                          linewidths=0.15 if full else 0.3))
        if full:
            ax.set(xlim=(min(lons) - 3, max(lons) + 4), ylim=(min(lats) - 3, max(lats) + 4))
            ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, edgecolor='#CC0000', lw=0.8, ls='--'))
            mid = (min(lats) + max(lats)) / 2
        else:
            ax.set(xlim=(x0, x1), ylim=(y0, y1))
            mid = (y0 + y1) / 2
        ax.set_aspect(1.0 / max(0.2, cos(radians(mid))), adjustable='box')
        ax.set_title(title, loc='left')
        ax.set_xlabel('Longitude (deg E)')
        ax.set_ylabel('Latitude (deg N)')
        ax.grid(color='#E1E7EB', lw=0.5)
        return ax

    prob_colour = lambda p: '#DDDDDD' if p is None else cmap(norm(p))
    for k, m in enumerate(MODELS, start=1):
        vals = []
        for i, c in enumerate(cells):
            vals.append(c[f'p_{m}'])
            trace.append((stem, f'panel={k};model={m};cell=({c["lat_floor"]},{c["lon_floor"]})',
                          Num(c[f'p_{m}'], 'prob', f'example_map.cells[{i}].p_{m}', 'cell forecast probability')))
        panel(k, vals, prob_colour, f'({"ab"[k - 1]}) {MODEL_NAME[m]} model, zoomed', False)
    outs = []
    for i, c in enumerate(cells):
        outs.append(c.get('outcome'))
        trace.append((stem, f'panel=3;outcome;cell=({c["lat_floor"]},{c["lon_floor"]})',
                      Num(c.get('outcome'), 'count', f'example_map.cells[{i}].outcome', 'reported outcome (1 seen, 0 not seen)')))
    ax3 = panel(3, outs, lambda o: out_col[o], '(c) Reported outcome, zoomed', False)
    handles = [Rectangle((0, 0), 1, 1, facecolor=out_col[1], edgecolor='#333333', lw=0.3),
               Rectangle((0, 0), 1, 1, facecolor=out_col[0], edgecolor='#333333', lw=0.3)]
    ax3.legend(handles, ['Aurora reported seen', 'Reported not seen'], loc='upper center',
               bbox_to_anchor=(0.5, -0.19), ncols=2, frameon=False, fontsize=8)
    vals = []
    for i, c in enumerate(cells):
        vals.append(c['p_history'])
        trace.append((stem, f'panel=4;model=history;overview;cell=({c["lat_floor"]},{c["lon_floor"]})',
                      Num(c['p_history'], 'prob', f'example_map.cells[{i}].p_history', 'cell forecast probability (overview)')))
    panel(4, vals, prob_colour, '(d) All cells, history-aware; dashed box = zoom', True)
    sm = mpl.cm.ScalarMappable(norm=norm, cmap=cmap)
    fig.colorbar(sm, cax=fig.add_axes((0.92, 0.545, 0.018, 0.34)), label='Calibrated probability')
    sub = (f'Lead {em["lead"]} min; issued {em["issue_time_utc"]}; 30-min window starting '
           f'{em["window_start_utc"]}; only 1-degree cell-windows with at least one report are drawn; '
           f'no coastline layer')
    if em.get('selection_rule'):
        sub += f'. Window rule: {em["selection_rule"]}'
    fig.text(0.01, 0.995, textwrap.fill(f'DEVELOPMENT DATA - example storm night {em["date_label"]}', 110) + '\n'
             + textwrap.fill(sub, 104), fontsize=8, ha='left', va='top')
    _stamp(fig, scope, banner)
    return save(fig, outdir, stem, 'Example forecast map (development data)', scope), trace


def figS1_sensitivities(r, outdir, prefix, scope, banner=None):
    stem = prefix + 'figS1_sensitivity_forest'
    trace = []
    policy = r['meta']['primary_cloud_policy']
    items = [('P', 'Primary analysis', r['primary'], 'primary'),
             ('I', 'Secondary: all-five-lead intersection', r['intersection_summary']['primary'],
              'intersection_summary.primary')]
    items += [(s['id'], sensitivity_label(s['id'], policy), s['primary'], f'sensitivities[{i}].primary')
              for i, s in enumerate(r['sensitivities'])]
    items += [(s['id'], s['label'] + ' (post hoc)', s['primary'], f'post_hoc[{i}].primary')
              for i, s in enumerate(r.get('post_hoc', []))]
    height = 0.42 * len(items) + 1.4
    fig, ax = plt.subplots(figsize=(WIDTH_IN, height))
    fig.subplots_adjust(left=0.46, right=0.97, bottom=1.0 / height, top=1 - 0.15 / height)
    for y, (sid, label, p, base) in enumerate(reversed(items)):
        colour = COL['summary'] if sid == 'P' else COL['history']
        if p is None or p['estimate'] is None:
            reason = 'not in this run' if p is None else f'undefined: {p["undefined_reason"]}'
            ax.text(0.5, y, reason, transform=ax.get_yaxis_transform(), ha='center', va='center',
                    fontsize=8, color=COL['grey'], style='italic')
            continue
        trace.append((stem, f'row={sid};point', Num(p['estimate'], 'delta', f'{base}.estimate', 'estimate')))
        ax.plot([p['estimate']], [y], marker='D' if sid == 'P' else 'o', color=colour, ms=4.5, zorder=3)
        if p['interval_95']:
            ax.hlines(y, *p['interval_95'], color=colour, lw=1.4)
            for j, v in enumerate(p['interval_95']):
                trace.append((stem, f'row={sid};interval[{j}]',
                              Num(v, 'delta', f'{base}.interval_95[{j}]', 'interval end')))
    ax.set_yticks(range(len(items)), [textwrap.fill(f'{sid}  {label}', 52) for sid, label, _, _ in reversed(items)])
    ax.set_ylim(-0.7, len(items) - 0.3)
    ax.axvline(0, color=COL['grey'], lw=0.8)
    ax.set_xlabel('Equal-weight mean paired Brier difference\n(negative favours history-aware)')
    ax.grid(axis='x', color='#E1E7EB', lw=0.6)
    _stamp(fig, scope, banner)
    return save(fig, outdir, stem, 'Sensitivity analyses', scope), trace


ALL_FIGURES = (fig1_reliability, fig2_paired_differences, fig3_example_map, figS1_sensitivities)
