"""Generate the original architectural illustration used by the workspace."""

from __future__ import annotations

import math
import random
from pathlib import Path


def draw() -> str:
    rng = random.Random(14)
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="70 0 620 330">',
        "<defs>",
        '<linearGradient id="front" x2="1" y2="1"><stop stop-color="#7894ff"/>'
        '<stop offset="1" stop-color="#3d58d1"/></linearGradient>',
        '<linearGradient id="side" x2="1" y2="1"><stop stop-color="#425ac8"/>'
        '<stop offset="1" stop-color="#203792"/></linearGradient>',
        '<linearGradient id="roof" x2="1" y2="1"><stop stop-color="#f8fbff"/>'
        '<stop offset="1" stop-color="#9eb4ff"/></linearGradient>',
        '<linearGradient id="glass" x2="1" y2="1"><stop stop-color="#a9d5ff"/>'
        '<stop offset=".52" stop-color="#658ef2"/>'
        '<stop offset="1" stop-color="#4262d3"/></linearGradient>',
        '<linearGradient id="base" x2="1" y2="1"><stop stop-color="#b7c8ff"/>'
        '<stop offset="1" stop-color="#7289ed"/></linearGradient>',
        '<pattern id="dots" width="13" height="13" patternUnits="userSpaceOnUse">'
        '<circle cx="1" cy="1" r="1" fill="#7187d9" opacity=".28"/></pattern>',
        '<filter id="shadow" x="-40%" y="-60%" width="180%" height="220%">'
        '<feGaussianBlur stdDeviation="9"/></filter>',
        "</defs>",
        '<rect x="70" width="620" height="330" fill="url(#dots)" opacity=".65"/>',
    ]

    def point(x, y, z):
        return (384 + (x - y) * 0.88, 197 + (x + y) * 0.39 - z * 0.9)

    def coords(points):
        return " ".join(f"{a:.1f},{b:.1f}" for a, b in (point(*p) for p in points))

    def poly(points, fill, stroke="#536bc4", width=1, opacity=1):
        out.append(
            f'<polygon points="{coords(points)}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{width}" opacity="{opacity}" stroke-linejoin="round"/>'
        )

    def line(a, b, color="#dce7ff", width=1, opacity=1):
        x1, y1 = point(*a)
        x2, y2 = point(*b)
        out.append(
            f'<path d="M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}" fill="none" '
            f'stroke="{color}" stroke-width="{width}" opacity="{opacity}"/>'
        )

    def box(x0, x1, y0, y1, z0, z1, front="url(#front)", side="url(#side)", roof="url(#roof)"):
        poly([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], front)
        poly([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], side)
        poly([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], roof)

    def roof_fan(x, y, z, radius):
        rim = [
            (x + radius * math.cos(a * math.tau / 16), y + radius * math.sin(a * math.tau / 16), z)
            for a in range(16)
        ]
        poly(rim, "#647cc7", "#d6e3ff", 0.7)
        for a in range(4):
            angle = a * math.tau / 4 + 0.4
            line(
                (x, y, z + 0.1),
                (x + radius * 0.75 * math.cos(angle), y + radius * 0.75 * math.sin(angle), z + 0.1),
                "#c3d7ff",
                0.7,
            )

    def tree(x, y):
        line((x, y, 0.5), (x, y, 8), "#5267ae", 1.8)
        corners = [(x - 5, y, 10), (x, y - 5, 10), (x + 5, y, 10), (x, y + 5, 10)]
        for i, tint in enumerate(("#9adfce", "#70c6bd", "#4eaaa9", "#7acabd")):
            poly([corners[i], corners[(i + 1) % 4], (x, y, 16)], tint, "#5b9fbb", 0.55)

    # Sun and fine orbital guides sit behind the architecture.
    out.extend(
        [
            '<circle cx="582" cy="54" r="25" fill="#ffb564" opacity=".92"/>',
            '<circle cx="582" cy="54" r="34" fill="none" stroke="#e9a75d" opacity=".6"/>',
            '<circle cx="582" cy="54" r="43" fill="none" stroke="#e9a75d" opacity=".3"/>',
            '<path d="M115 217 Q333 102 646 149 M137 251 Q398 140 670 193" '
            'fill="none" stroke="#8197e2" stroke-width="1" stroke-dasharray="4 6" opacity=".7"/>',
            '<ellipse cx="389" cy="268" rx="227" ry="31" fill="#394fa5" '
            'opacity=".22" filter="url(#shadow)"/>',
        ]
    )
    box(-153, 136, -73, 91, -10, 0, "#869be9", "#536bc9", "url(#base)")
    for x in range(-145, 137, 15):
        line((x, -72, 0.2), (x, 90, 0.2), "#e4ecff", 0.7, 0.75)
    for y in range(-70, 92, 15):
        line((-152, y, 0.2), (135, y, 0.2), "#e4ecff", 0.7, 0.75)
    # Network lines inset into the plinth.
    for a, b in [
        ((-139, 55, 1), (-79, 55, 1)),
        ((-79, 55, 1), (-79, 5, 1)),
        ((40, 65, 1), (106, 65, 1)),
        ((106, 65, 1), (106, 51, 1)),
    ]:
        line(a, b, "#f9c879", 2.1)

    def building(x0, x1, y0, y1, height, floors, cols, depth):
        box(x0, x1, y0, y1, 1, height)
        for floor in range(floors):
            low = 4 + floor * (height - 6) / floors
            high = 4 + (floor + 1) * (height - 6) / floors - 2
            for col in range(cols):
                left = x0 + 2 + col * (x1 - x0 - 4) / cols + 0.7
                r = x0 + 2 + (col + 1) * (x1 - x0 - 4) / cols - 0.7
                color = rng.choice(["url(#glass)", "#789df4", "#90baff", "#6688e8", "#a2caff"])
                poly(
                    [
                        (left, y1 + 0.15, low),
                        (r, y1 + 0.15, low),
                        (r, y1 + 0.15, high),
                        (left, y1 + 0.15, high),
                    ],
                    color,
                    "#b4caff",
                    0.55,
                )
            for col in range(depth):
                left = y0 + 2 + col * (y1 - y0 - 4) / depth + 0.8
                r = y0 + 2 + (col + 1) * (y1 - y0 - 4) / depth - 0.8
                color = rng.choice(["#3e59b9", "#4968cf", "#5475d7", "#344da9", "#5c7bdf"])
                poly(
                    [
                        (x1 + 0.15, left, low),
                        (x1 + 0.15, r, low),
                        (x1 + 0.15, r, high),
                        (x1 + 0.15, left, high),
                    ],
                    color,
                    "#8298e9",
                    0.5,
                )
            line((x0, y1, high + 1), (x1, y1, high + 1), "#d2dfff", 1.2)
            line((x1, y0, high + 1), (x1, y1, high + 1), "#9eaff6", 1.1)

    building(-139, -82, -43, 22, 43, 3, 5, 4)
    box(-133, -88, -38, 15, 43, 45, "#8fa5ef", "#6078d4", "#d8e4ff")
    building(-58, 35, -39, 37, 143, 9, 8, 6)
    box(-53, 30, -34, 32, 143, 146, "#849be8", "#5970cf", "#e8efff")
    box(-48, -27, -29, -12, 146, 152, "#9fb0e7", "#697fc6", "#f0f5ff")
    roof_fan(-42, -21, 152.2, 3.5)
    roof_fan(-33, -21, 152.2, 3.5)
    # Rooftop photovoltaic modules.
    for i in range(4):
        for j in range(3):
            x = -22 + i * 12
            y = -27 + j * 17
            poly(
                [(x, y, 148), (x + 10, y, 148), (x + 10, y + 14, 150), (x, y + 14, 150)],
                "#263d9d",
                "#91c7ff",
                0.85,
            )
            line((x + 5, y, 148), (x + 5, y + 14, 150), "#92b9ff", 0.55)
            line((x, y + 7, 149), (x + 10, y + 7, 149), "#92b9ff", 0.55)
    building(60, 119, 2, 65, 67, 5, 5, 4)
    box(65, 114, 7, 60, 67, 70, "#8fa5ef", "#6078d4", "#d8e4ff")
    box(71, 88, 13, 32, 70, 74, "#8299e3", "#5168bc", "#c2d2ff")
    roof_fan(79, 22, 74.2, 4)
    # A planted walkway on the front edge of the campus plinth.
    for x in range(-140, 120, 16):
        line((x, 87, 0.5), (x + 7, 87, 0.5), "#f5cf91", 1.1)
    for x in (-130, -109, -88, -26, -5, 16, 37, 79, 100, 120):
        tree(x, 76)
    # Architectural callouts.
    out.extend(
        [
            '<g fill="none" stroke="#5974cc" stroke-width="1.1" opacity=".85">'
            '<path d="M182 102h38l24 24"/><circle cx="244" cy="126" r="3" fill="#f5f8ff"/>'
            '<path d="M517 245h49l15-18h38"/><circle cx="517" cy="245" r="3" fill="#f5f8ff"/></g>',
            '<g font-family="Arial, sans-serif" font-size="9" font-weight="700" '
            'letter-spacing="1.2" '
            'fill="#4c62b0"><text x="132" y="96">METERED</text>'
            '<text x="572" y="218">NETWORK</text></g>',
            "</svg>",
        ]
    )
    return "".join(out)


if __name__ == "__main__":
    Path(__file__).with_name("static").joinpath("city.svg").write_text(draw(), encoding="utf-8")
