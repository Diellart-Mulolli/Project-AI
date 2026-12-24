"""Detyra 3: MiniMax and Alpha-Beta Pruning on a chess endgame.

    python3 problems/chess_endgame/chess_endgame.py                     # both sides, both algorithms, depth 3
    python3 problems/chess_endgame/chess_endgame.py --depth 4 --side black
    python3 problems/chess_endgame/chess_endgame.py --algorithm alphabeta --ordered --depth 5
    python3 problems/chess_endgame/chess_endgame.py --experiment        # the comparison table, depths 1-4
"""
import argparse
import csv
import io
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

from game.board import ASSIGNMENT_FEN, in_check, line_san, parse_fen, show, to_fen, with_side  # noqa: E402
from game.evaluation import ELEMENTS, breakdown, evaluate  # noqa: E402
from search.minimax import ALGORITHMS, mate_in, measure, search  # noqa: E402

RESULTS = os.path.join(HERE, "results")
SIDES = {"white": True, "black": False}
# the two algorithms of the assignment, and the extra: Alpha-Beta that tries captures first
VARIANTS = (("MiniMax", "minimax", False), ("Alpha-Beta", "alphabeta", False),
            ("Alpha-Beta + ordering", "alphabeta", True))
COLORS = {"MiniMax": "#64748b", "Alpha-Beta": "#8b5cf6", "Alpha-Beta + ordering": "#f59e0b"}


def numbered(pos, moves):
    """1. Qxd5 f6 2. Kf3, or 1... Qxd4 2. Kg3 when Black begins."""
    out, number = [], pos.fullmove
    for i, text in enumerate(line_san(pos, moves)):
        white = pos.white == (i % 2 == 0)
        if white:
            out.append(f"{number}.")
        elif i == 0:
            out.append(f"{number}...")
        out.append(text)
        number += not white
    return " ".join(out)


def score_text(score):
    plies = mate_in(score)
    if plies is not None:
        return f"mate in {plies} plies for {'White' if score > 0 else 'Black'}"
    who = "equal" if score == 0 else "better for White" if score > 0 else "better for Black"
    return f"{score / 100:+.2f} pawns ({who})"


def report(pos, results):
    b = breakdown(pos.board)
    print(f"{'White' if pos.white else 'Black'} to move: {to_fen(pos)}")
    print(f"Evaluation before any move: {evaluate(pos.board):+d} centipawns ("
          + ", ".join(f"{name.replace('_', ' ')} {value:+d}" for name, value in zip(ELEMENTS, b)) + ")\n")
    for name, r in results:
        moves = line_san(pos, r.pv)
        print(f"  {name}, depth {r.depth}")
        print(f"    Best move            {moves[0] if moves else 'none: the game is over'}")
        print(f"    Evaluation score     {score_text(r.score)}")
        print(f"    Principal variation  {numbered(pos, r.pv) or '-'}")
        print(f"    Nodes explored       {r.nodes:,} ({r.leaves:,} leaves, {r.cutoffs:,} cut-offs)")
        print(f"    Execution time       {r.seconds * 1000:,.1f} ms\n")


# ---------------------------------------------------------------- the experiment

def compare(pos, max_depth, repeat=3):
    """One row per depth and variant, as the comparison table needs them."""
    rows = []
    for depth in range(1, max_depth + 1):
        base = None
        for name, algorithm, ordered in VARIANTS:
            r = measure(pos, depth, algorithm, ordered, repeat)
            base = base or r
            rows.append(table_row(pos, name, r, base))
    return rows


def table_row(pos, name, r, base):
    """One line of the comparison table; base: MiniMax at the same depth."""
    moves = line_san(pos, r.pv)
    return {"side": "white" if pos.white else "black", "depth": r.depth, "algorithm": name, "nodes": r.nodes,
            "ms": round(r.seconds * 1000, 2), "best_move": moves[0] if moves else "-", "score": r.score,
            "pv": numbered(pos, r.pv), "saved": round(100 * (1 - r.nodes / base.nodes), 1),
            "speedup": round(base.seconds / max(r.seconds, 1e-9), 1)}


def markdown(rows):
    out = ["| Search Depth | Algorithm | Nodes Explored | Execution Time (ms) | Best Move | Score | Nodes saved | Speed-up |",
           "|:---:|:---|---:|---:|:---:|---:|---:|---:|"]
    for r in rows:
        base = r["algorithm"] == "MiniMax"
        out.append(f"| {r['depth']} | {r['algorithm']} | {r['nodes']:,} | {r['ms']:,.2f} | {r['best_move']} | {r['score']:+d} | "
                   + ("– | – |" if base else f"{r['saved']:.1f} % | {r['speedup']:.1f}× |"))
    return "\n".join(out)


def chart(rows, metric, label):
    """An SVG with one panel per side; the vertical axis is logarithmic."""
    W, H, L, T, B = 420, 300, 62, 40, 44
    values = [max(r[metric], 1e-3) for r in rows]
    lo, hi = math.floor(math.log10(min(values))), math.ceil(math.log10(max(values)))
    depths = sorted({r["depth"] for r in rows})
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {2 * W} {H + 24}" font-family="system-ui, sans-serif" font-size="11">',
           f'<rect width="{2 * W}" height="{H + 24}" fill="#ffffff"/>']
    for k, side in enumerate(SIDES):
        def x(depth):
            return k * W + L + (depth - depths[0]) / max(1, depths[-1] - depths[0]) * (W - L - 24)

        def y(value):
            return H - B - (math.log10(max(value, 1e-3)) - lo) / max(1, hi - lo) * (H - B - T)
        out.append(f'<text x="{k * W + L}" y="20" font-size="13" font-weight="700" fill="#151a26">{side.title()} to move: {label}</text>')
        for e in range(lo, hi + 1):
            text = f"{10 ** e:,}" if e >= 0 else f"{10.0 ** e:g}"
            out.append(f'<line x1="{k * W + L}" x2="{(k + 1) * W - 24}" y1="{y(10.0 ** e):.1f}" y2="{y(10.0 ** e):.1f}" stroke="#e1e6ef"/>')
            out.append(f'<text x="{k * W + L - 6}" y="{y(10.0 ** e) + 4:.1f}" text-anchor="end" fill="#677089">{text}</text>')
        for d in depths:
            out.append(f'<text x="{x(d):.1f}" y="{H - B + 18}" text-anchor="middle" fill="#677089">{d}</text>')
        out.append(f'<text x="{(k + 1) * W - 24}" y="{H - 8}" text-anchor="end" fill="#677089">search depth (plies)</text>')
        for name, color in COLORS.items():
            points = [(x(r["depth"]), y(r[metric])) for r in rows if r["side"] == side and r["algorithm"] == name]
            out.append(f'<polyline fill="none" stroke="{color}" stroke-width="2" points="'
                       + " ".join(f"{a:.1f},{b:.1f}" for a, b in points) + '"/>')
            out += [f'<circle cx="{a:.1f}" cy="{b:.1f}" r="3.5" fill="{color}"/>' for a, b in points]
    for i, (name, color) in enumerate(COLORS.items()):
        out.append(f'<circle cx="{L + i * 170}" cy="{H + 10}" r="5" fill="{color}"/>'
                   f'<text x="{L + 10 + i * 170}" y="{H + 14}" fill="#151a26">{name}</text>')
    return "\n".join(out + ["</svg>"]) + "\n"


def save(path, text):
    """Write the whole file or nothing: an interrupted run never leaves half a result behind."""
    part = path + ".part"
    try:
        with open(part, "w", newline="", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(part, path)
    finally:
        if os.path.exists(part):
            os.remove(part)


def experiment(pos, max_depth, repeat, folder):
    if folder:
        os.makedirs(folder, exist_ok=True)              # fail now, not after the measurements
        if not os.access(folder, os.W_OK):
            raise PermissionError(f"cannot write to {folder}")
    rows = []
    for side, white in SIDES.items():
        part = compare(with_side(pos, white), max_depth, repeat)
        rows += part
        print(f"{side.title()} to move (time: median of {repeat} runs)\n\n{markdown(part)}\n", flush=True)
        for r in part:
            if r["algorithm"] == "Alpha-Beta":
                print(f"  depth {r['depth']}: {r['pv']}")
        print()
    if folder:
        table = io.StringIO()
        writer = csv.DictWriter(table, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
        save(os.path.join(folder, "comparison.csv"), table.getvalue())
        for metric, label in (("nodes", "nodes explored"), ("ms", "execution time (ms)")):
            save(os.path.join(folder, f"{metric}.svg"), chart(rows, metric, label))
        print(f"Saved comparison.csv, nodes.svg and ms.svg in {folder}")
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="MiniMax and Alpha-Beta Pruning on a chess endgame")
    ap.add_argument("--fen", default=ASSIGNMENT_FEN, help="the position; default: the assignment's")
    ap.add_argument("--side", choices=["white", "black", "both"], default="both", help="who is to move (overrides the FEN)")
    ap.add_argument("--depth", type=int, default=None, help="plies to look ahead (default 3; 4 with --experiment)")
    ap.add_argument("--algorithm", choices=["minimax", "alphabeta", "both"], default="both")
    ap.add_argument("--ordered", action="store_true", help="look at captures and promotions first")
    ap.add_argument("--experiment", action="store_true", help="the comparison table for depths 1..--depth, both sides")
    ap.add_argument("--repeat", type=int, default=3, help="runs per measurement; the median time is reported")
    ap.add_argument("--out", default=RESULTS, help="folder for the experiment's files ('' = do not save)")
    args = ap.parse_args(argv)
    depth = args.depth if args.depth is not None else 4 if args.experiment else 3
    if depth < 1 or args.repeat < 1:
        ap.error("--depth and --repeat must be at least 1")
    try:
        pos = parse_fen(args.fen)
        sides = [args.side] if args.side != "both" else list(SIDES)
        if args.side == "both" and not args.experiment and in_check(pos.board, pos.white):
            sides = ["white" if pos.white else "black"]
            print(f"{sides[0].title()} is in check, so only {sides[0].title()} can be to move.\n")
        positions = [with_side(pos, SIDES[side]) for side in (SIDES if args.experiment else sides)]
    except ValueError as exc:
        ap.error(str(exc))
    if args.experiment:
        try:
            experiment(pos, depth, args.repeat, args.out)
        except OSError as exc:
            ap.error(f"cannot save the results: {exc}")
        return 0
    print(show(pos) + "\n")
    algorithms = list(ALGORITHMS) if args.algorithm == "both" else [args.algorithm]
    for pos in positions:
        report(pos, [(ALGORITHMS[a] + (" (captures first)" if args.ordered else ""), search(pos, depth, a, args.ordered))
                     for a in algorithms])
    print("Graphs of both algorithms: results/nodes.svg and results/ms.svg, or interactive with python3 ui/app.py (key C)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit("\nStopped.")
