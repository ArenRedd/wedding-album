from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Slot:
    rect: tuple[int, int, int, int]  # x, y, w, h in canvas pixels


@dataclass(frozen=True, slots=True)
class Template:
    name: str
    slots: tuple[Slot, ...]

    @property
    def capacity(self) -> int:
        return len(self.slots)


def build_templates(w: int, h: int, gap: int, margin: int, spine_half: int) -> list[Template]:
    """Page-based spread templates. Every slot is confined to one page half, so no
    painted area ever crosses the centre gutter (spine) of the spread."""
    page_half_w = w // 2
    left_x0 = margin
    left_x1 = page_half_w - spine_half - gap
    right_x0 = page_half_w + spine_half + gap
    right_x1 = w - margin
    y0 = margin
    y1 = h - margin

    def cols(x0: int, x1: int, n: int) -> list[tuple[int, int]]:
        usable = x1 - x0 - gap * (n - 1)
        cw = usable // n
        cells = []
        cx = x0
        for _ in range(n):
            cells.append((cx, min(cx + cw, x1)))
            cx += cw + gap
        return cells

    def R(x0, x1, yt, yb):
        return Slot((x0, yt, x1 - x0, yb - yt))

    def full(x0, x1, yt, yb):
        return [R(x0, x1, yt, yb)]

    def split_h(x0, x1, yt, yb):
        mid = int(yt + (yb - yt) / 2)
        g2 = gap // 2
        return [R(x0, x1, yt, mid - g2), R(x0, x1, mid + g2, yb)]

    def two_cols(x0, x1, yt, yb):
        c = cols(x0, x1, 2)
        return [R(a, b, yt, yb) for a, b in c]

    def three_cols(x0, x1, yt, yb):
        c = cols(x0, x1, 3)
        return [R(a, b, yt, yb) for a, b in c]

    def hero_top2(x0, x1, yt, yb):
        hero_bot = int(yt + (yb - yt) * 0.5)
        g2 = gap // 2
        c = cols(x0, x1, 2)
        return [R(x0, x1, yt, hero_bot - g2), R(c[0][0], c[0][1], hero_bot + g2, yb), R(c[1][0], c[1][1], hero_bot + g2, yb)]

    def hero_bottom2(x0, x1, yt, yb):
        top_bot = int(yt + (yb - yt) * 0.5)
        g2 = gap // 2
        c = cols(x0, x1, 2)
        return [R(c[0][0], c[0][1], yt, top_bot - g2), R(c[1][0], c[1][1], yt, top_bot - g2), R(x0, x1, top_bot + g2, yb)]

    def grid2x2(x0, x1, yt, yb):
        c = cols(x0, x1, 2)
        r = cols(yt, yb, 2)
        return [R(a, b, c0, c1) for (a, b) in c for (c0, c1) in r]

    def story4(x0, x1, yt, yb):
        top_bot = int(yt + (yb - yt) * 0.6)
        mid_bot = int(top_bot + (yb - top_bot) * 0.5)
        g2 = gap // 2
        c = cols(x0, x1, 2)
        return [
            R(x0, x1, yt, top_bot - g2),
            R(c[0][0], c[0][1], top_bot + g2, mid_bot - g2),
            R(c[1][0], c[1][1], top_bot + g2, mid_bot - g2),
            R(x0, x1, mid_bot + g2, yb),
        ]

    layouts = {
        "full": full,
        "split_h": split_h,
        "two_cols": two_cols,
        "three_cols": three_cols,
        "hero_top2": hero_top2,
        "hero_bottom2": hero_bottom2,
        "grid2x2": grid2x2,
        "story4": story4,
    }

    spread_specs = [
        ("full_full", "full", "full"),
        ("full_split_h", "full", "split_h"),
        ("full_two_cols", "full", "two_cols"),
        ("full_three_cols", "full", "three_cols"),
        ("full_grid2x2", "full", "grid2x2"),
        ("split_h_split_h", "split_h", "split_h"),
        ("two_cols_two_cols", "two_cols", "two_cols"),
        ("vertical2_grid2x2", "two_cols", "grid2x2"),
        ("hero_top_hero_bottom", "hero_top2", "hero_bottom2"),
        ("three_cols_three_cols", "three_cols", "three_cols"),
        ("story4_story4", "story4", "story4"),
        ("full_hero_top", "full", "hero_top2"),
        ("full_hero_bottom", "full", "hero_bottom2"),
    ]

    templates = []
    for name, left_lay, right_lay in spread_specs:
        lslots = layouts[left_lay](left_x0, left_x1, y0, y1)
        rslots = layouts[right_lay](right_x0, right_x1, y0, y1)
        templates.append(Template(name, tuple(lslots + rslots)))
    return templates


def pick_template_for(
    templates: list[Template],
    n_slots: int,
    min_slots: int,
    max_slots: int,
    is_last: bool,
) -> Template | None:
    """Pick a template for the next batch of n_slots photos."""
    fits = [t for t in templates if len(t.slots) >= min_slots]
    if not fits:
        return None
    if is_last:
        return min(fits, key=lambda t: abs(len(t.slots) - n_slots))
    in_bounds = [t for t in templates if n_slots <= len(t.slots) <= max_slots]
    if in_bounds:
        return min(in_bounds, key=lambda t: abs(len(t.slots) - n_slots))
    return min(fits, key=lambda t: abs(len(t.slots) - n_slots))