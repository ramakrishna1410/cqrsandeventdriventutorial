"""Small SVG diagram helpers used by the study guide.

Two kinds of diagram:
  * flow(): boxes placed on a grid and joined by arrows
  * sequence(): a UML-style sequence diagram (participants + messages)
"""
from html import escape

# kind -> (fill, stroke, text colour)
STYLES = {
    "client":   ("#eef2ff", "#4f46e5", "#1e1b4b"),
    "api":      ("#e0f2fe", "#0284c7", "#0c4a6e"),
    "mediator": ("#fef3c7", "#d97706", "#78350f"),
    "behavior": ("#fff7ed", "#ea580c", "#7c2d12"),
    "handler":  ("#dcfce7", "#16a34a", "#14532d"),
    "db":       ("#f1f5f9", "#475569", "#0f172a"),
    "cache":    ("#fee2e2", "#dc2626", "#7f1d1d"),
    "broker":   ("#f3e8ff", "#9333ea", "#3b0764"),
    "consumer": ("#ccfbf1", "#0d9488", "#134e4a"),
    "event":    ("#fce7f3", "#db2777", "#831843"),
    "plain":    ("#ffffff", "#64748b", "#0f172a"),
    "group":    ("#f8fafc", "#cbd5e1", "#475569"),
}


def _text(x, y, label, color, size=12, weight="normal", anchor="middle"):
    lines = label.split("\n")
    lh = size * 1.25
    y0 = y - (len(lines) - 1) * lh / 2
    out = []
    for i, line in enumerate(lines):
        w = "bold" if (i == 0 and weight == "bold") else "normal"
        out.append(
            f'<text x="{x}" y="{y0 + i * lh}" font-size="{size}" fill="{color}" '
            f'text-anchor="{anchor}" dominant-baseline="middle" font-weight="{w}">'
            f"{escape(line)}</text>"
        )
    return "".join(out)


def flow(width, height, nodes, edges, groups=(), title=None):
    """nodes: {id: (x, y, w, h, label, kind)}  (x, y = top-left)
    edges: [(from, to, label?, opts?)]  opts: 'dashed', 'side' (h|v), 'bend' points
    groups: [(x, y, w, h, label)] background containers drawn first."""
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="100%" style="max-height:{height * 1.05:.0f}px" font-family="DejaVu Sans, Arial, sans-serif">',
        "<defs><marker id='ah' viewBox='0 0 10 10' refX='9' refY='5' markerWidth='7' markerHeight='7' "
        "orient='auto-start-reverse'><path d='M0,0 L10,5 L0,10 z' fill='#334155'/></marker></defs>",
    ]
    for gx, gy, gw, gh, glabel in groups:
        f, s, t = STYLES["group"]
        parts.append(
            f'<rect x="{gx}" y="{gy}" width="{gw}" height="{gh}" rx="10" fill="{f}" '
            f'stroke="{s}" stroke-dasharray="5 4"/>'
        )
        parts.append(_text(gx + 10, gy + 14, glabel, t, 11, "bold", "start"))

    def center(n):
        x, y, w, h = nodes[n][:4]
        return x + w / 2, y + h / 2

    def port(n, toward):
        x, y, w, h = nodes[n][:4]
        cx, cy = x + w / 2, y + h / 2
        tx, ty = toward
        dx, dy = tx - cx, ty - cy
        if dx == 0 and dy == 0:
            return cx, cy
        # intersect ray with box border
        sx = (w / 2) / abs(dx) if dx else float("inf")
        sy = (h / 2) / abs(dy) if dy else float("inf")
        s = min(sx, sy)
        return cx + dx * s, cy + dy * s

    labels = []
    for e in edges:
        a, b = e[0], e[1]
        label = e[2] if len(e) > 2 else ""
        opts = e[3] if len(e) > 3 else {}
        ca, cb = center(a), center(b)
        bends = opts.get("via", [])
        p1 = port(a, bends[0] if bends else cb)
        p2 = port(b, bends[-1] if bends else ca)
        pts = [p1, *bends, p2]
        d = "M" + " L".join(f"{px:.1f},{py:.1f}" for px, py in pts)
        dash = ' stroke-dasharray="6 4"' if opts.get("dashed") else ""
        parts.append(
            f'<path d="{d}" fill="none" stroke="#334155" stroke-width="1.6"{dash} marker-end="url(#ah)"/>'
        )
        if label:
            i = len(pts) // 2
            if len(pts) % 2 == 0:
                lx = (pts[i - 1][0] + pts[i][0]) / 2
                ly = (pts[i - 1][1] + pts[i][1]) / 2
            else:
                lx, ly = pts[i]
            lx += opts.get("dx", 0)
            ly += opts.get("dy", -9)
            n = max(len(s) for s in label.split("\n"))
            nl = len(label.split("\n"))
            labels.append(
                f'<rect x="{lx - n * 3.3 - 4}" y="{ly - 8 * nl}" width="{n * 6.6 + 8}" '
                f'height="{16 * nl}" rx="3" fill="#ffffff" opacity="0.92"/>'
            )
            labels.append(_text(lx, ly, label, "#334155", 10.5))

    for nid, spec in nodes.items():
        x, y, w, h, label, kind = spec
        f, s, t = STYLES[kind]
        if kind == "db" or kind == "cache":
            # cylinder
            ry = 7
            parts.append(
                f'<path d="M{x},{y + ry} a{w / 2},{ry} 0 0,0 {w},0 a{w / 2},{ry} 0 0,0 {-w},0 '
                f'v{h - 2 * ry} a{w / 2},{ry} 0 0,0 {w},0 v{-(h - 2 * ry)}" fill="{f}" stroke="{s}" stroke-width="1.6"/>'
            )
            parts.append(_text(x + w / 2, y + h / 2 + 4, label, t, 12, "bold"))
        elif kind == "broker":
            parts.append(
                f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{f}" stroke="{s}" stroke-width="1.6"/>'
            )
            # queue slots (only when the box is wide enough)
            slots = 3 if w >= 180 else 0
            for k in range(1, slots + 1):
                parts.append(
                    f'<line x1="{x + w - k * 12}" y1="{y + 4}" x2="{x + w - k * 12}" y2="{y + h - 4}" '
                    f'stroke="{s}" stroke-opacity="0.35"/>'
                )
            parts.append(_text(x + (w - slots * 12) / 2, y + h / 2, label, t, 12, "bold"))
        else:
            parts.append(
                f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{f}" stroke="{s}" stroke-width="1.6"/>'
            )
            parts.append(_text(x + w / 2, y + h / 2, label, t, 12, "bold"))
    parts.extend(labels)
    parts.append("</svg>")
    return "".join(parts)


def sequence(participants, messages, width=900, col_kinds=None):
    """participants: [label]; messages: [(from_idx, to_idx, label, dashed?)]
    from == to draws a self-note on that lifeline."""
    n = len(participants)
    bw = min((width - 20) / n - 10, 150)
    margin = bw / 2 + 8
    gap = (width - 2 * margin) / max(n - 1, 1)
    xs = [margin + i * gap for i in range(n)]
    top = 20
    box_h = 38
    row = 34
    height = top + box_h + 20 + row * len(messages) + 30
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="100%" '
        f'font-family="DejaVu Sans, Arial, sans-serif">',
        "<defs><marker id='sh' viewBox='0 0 10 10' refX='9' refY='5' markerWidth='7' markerHeight='7' "
        "orient='auto'><path d='M0,0 L10,5 L0,10 z' fill='#334155'/></marker></defs>",
    ]
    kinds = col_kinds or ["plain"] * n
    for i, p in enumerate(participants):
        f, s, t = STYLES[kinds[i]]
        parts.append(
            f'<line x1="{xs[i]}" y1="{top + box_h}" x2="{xs[i]}" y2="{height - 8}" stroke="#94a3b8" stroke-dasharray="4 4"/>'
        )
        parts.append(
            f'<rect x="{xs[i] - bw / 2}" y="{top}" width="{bw}" height="{box_h}" rx="6" fill="{f}" stroke="{s}" stroke-width="1.5"/>'
        )
        parts.append(_text(xs[i], top + box_h / 2, p, t, 11, "bold"))
    y = top + box_h + 30
    for m in messages:
        a, b, label = m[0], m[1], m[2]
        dashed = len(m) > 3 and m[3]
        dash = ' stroke-dasharray="6 4"' if dashed else ""
        if a == b:
            x = xs[a]
            d = -1 if a == n - 1 and n > 1 else 1          # last lifeline: draw the note to the left
            parts.append(
                f'<path d="M{x},{y - 6} h{28 * d} v14 h{-26 * d}" fill="none" stroke="#334155" stroke-width="1.4" marker-end="url(#sh)"/>'
            )
            parts.append(_text(x + 34 * d, y + 1, label, "#0f172a", 10.5, anchor="start" if d > 0 else "end"))
        else:
            parts.append(
                f'<line x1="{xs[a]}" y1="{y}" x2="{xs[b]}" y2="{y}" stroke="#334155" stroke-width="1.4"{dash} marker-end="url(#sh)"/>'
            )
            n = len(label)
            parts.append(f'<rect x="{(xs[a] + xs[b]) / 2 - n * 3.1 - 3}" y="{y - 17}" width="{n * 6.2 + 6}" height="15" fill="#ffffff" opacity="0.9"/>')
            parts.append(_text((xs[a] + xs[b]) / 2, y - 9, label, "#0f172a", 10.5))
        y += row
    parts.append("</svg>")
    return "".join(parts)
