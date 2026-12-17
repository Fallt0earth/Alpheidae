"""What the views share: kernel selection, text formatting, data provenance.

Nothing here computes a ballistic quantity. The functions turn values the
calc layer returned into the strings the tabs show, so that the Calculation
tab, the range chart, the bearing sweep and the Damage tab word the same
situation the same way:

* a limit the formula does not model is "not modelled by this formula",
  never "nan";
* FACEHARD limits above 4000 are printed the way FACEHD80.EXE prints them,
  ">4000 ft/sec" (SUB FOURKCHK, FH80MAIN.BAS:1707-1713);
* a neighbor-bounded answer with only one anchor is a one-sided bound, not
  a "range";
* a refusal is shown as a refusal, with the kernel's own reason.
"""

from __future__ import annotations

import html
import math
from dataclasses import dataclass

from PySide6.QtCore import QEvent, QObject
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QWidget

from alpheidae.calc.de_marre import DeMarreKernel
from alpheidae.calc.facehard import projectile_menu
from alpheidae.calc.facehard.kernel import FacehardKernel
from alpheidae.calc.facehard.nbl_pipeline import BACKING_METAL_TYPES
from alpheidae.calc.facehard.report import ABOVE_CEILING_TEXT, VELOCITY_CEILING_FPS
from alpheidae.calc.kernels import PenetrationKernel, ShotInputs
from alpheidae.calc.krupp_allpurpose import KruppAllPurposeKernel, PlateState
from alpheidae.calc.m79apclc import M79APCLCKernel
from alpheidae.calc.result import Applicability, BoundedResult, Result, round_half_up
from alpheidae.calc.usn_empirical import UsnEmpiricalKernel
from alpheidae.data.models import Armor, Gun, RangeTable, Shell
from alpheidae.data.registry import RegistryBundle

KERNEL_NAMES = ("FACEHARD", "M79APCLC", "De Marre", "Krupp All-Purpose", "USN Empirical")

# Kernels with post-impact output for the Damage tab.
POST_IMPACT_KERNELS = ("FACEHARD", "M79APCLC")

HBL_NOT_MODELLED = "not modelled by this formula"
NO_BOUND = "no bound could be computed"

# Krupp G.Kdos. 100 rows the user can ask for against face-hardened plate.
# (A homogeneous plate has a single row; the kernel uses it whatever is
# asked - see calc.krupp_allpurpose.lookup_krupp_C.)
KRUPP_ROWS: tuple[tuple[str, PlateState], ...] = (
    ("KC n/A — projectile INTACT", PlateState.INTACT),
    ("KC n/A — projectile BROKEN", PlateState.BROKEN),
)


# ----- Colours ---------------------------------------------------------------
#
# The program runs on light and on dark desktop themes. A text colour of our
# own is therefore only ever set TOGETHER WITH ITS OWN BACKGROUND (the banner
# styles below, whose contrast does not depend on the theme); every other text
# takes its colour from the widget palette. A grey or dark-blue "color:" on
# its own is readable on a light theme and all but invisible on a dark one.
# tests/test_gui_theme.py renders every view under a dark and a light palette
# and fails if any text falls below a contrast of 3:1.

#: There is no number to show: a refusal, or no result at all.
BANNER_REFUSAL_STYLE = (
    "background:#fee; color:#900; border:1px solid #c66; padding:8px; font-weight:bold;"
)
#: There is a result, with something the reader must know.
BANNER_WARNING_STYLE = (
    "background:#fff6d6; color:#6b4e00; border:1px solid #d9b84a; padding:8px;"
)
#: Nothing has been asked for yet, or there is nothing of this kind to show.
BANNER_INFO_STYLE = (
    "background:#eef; color:#225; border:1px solid #99c; padding:12px; font-style:italic;"
)
#: The same two alerts in the one line of a status bar.
STATUS_PROBLEM_STYLE = (
    "background:#fee; color:#900; border:1px solid #c66; padding:1px 6px; font-weight:bold;"
)
STATUS_NOTE_STYLE = (
    "background:#fff6d6; color:#6b4e00; border:1px solid #d9b84a; padding:1px 6px;"
)


#: How much of the theme's text colour explanatory text keeps; the rest is
#: the theme's background. 0.72 gives about 8.5:1 on a light theme and 9:1 on
#: a dark one — set off from the values it explains, and still easy to read.
_SECONDARY_STRENGTH = 0.72


class _SecondaryTint(QObject):
    """Keeps a widget's text at the theme's text colour blended toward the
    theme's background — never a colour of our own — and does so again
    whenever the theme (the palette) or the widget's parent changes."""

    def __init__(self, widget: QWidget) -> None:
        super().__init__(widget)
        self._widget = widget
        self._busy = False
        widget.installEventFilter(self)
        self._apply()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if not self._busy and event.type() in (
                QEvent.Type.PaletteChange, QEvent.Type.ParentChange):
            self._apply()
        return False

    def _apply(self) -> None:
        widget = self._widget
        parent = widget.parentWidget()
        theme = parent.palette() if parent is not None else QApplication.palette()
        text = theme.color(QPalette.ColorRole.WindowText)
        window = theme.color(QPalette.ColorRole.Window)
        keep = _SECONDARY_STRENGTH
        mixed = QColor(
            round(keep * text.red() + (1 - keep) * window.red()),
            round(keep * text.green() + (1 - keep) * window.green()),
            round(keep * text.blue() + (1 - keep) * window.blue()),
        )
        palette = widget.palette()
        # Active and inactive windows only: a disabled widget keeps the
        # theme's own greyed-out colour.
        for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
            palette.setColor(group, QPalette.ColorRole.WindowText, mixed)
        self._busy = True
        try:
            widget.setPalette(palette)
        finally:
            self._busy = False


def secondary(widget: QWidget) -> QWidget:
    """Mark a label as explanatory text, set off from the values it explains.

    Its colour is taken from the theme: the palette's text colour, softened
    toward the palette's background (`_SecondaryTint`). It therefore reads
    on a light and on a dark theme alike and follows a change of theme.
    Returns the widget.
    """
    _SecondaryTint(widget)
    return widget


# ----- Kernel selection ------------------------------------------------------


@dataclass(frozen=True, slots=True)
class KernelChoice:
    """Which kernel the user selected, with the two selectable variants.

    `fh80_nation_index` / `fh80_projectile_index` are set only when the user
    picked a FACEHARD projectile class other than the shell record's; None
    lets the kernel read the record.
    """

    name: str
    fh80_nation_index: int | None = None
    fh80_projectile_index: int | None = None
    krupp_row: PlateState = PlateState.INTACT

    def build(self) -> PenetrationKernel:
        if self.name == "FACEHARD":
            return FacehardKernel(
                nation_index=self.fh80_nation_index,
                projectile_index=self.fh80_projectile_index,
            )
        if self.name == "M79APCLC":
            return M79APCLCKernel()
        if self.name == "De Marre":
            return DeMarreKernel()
        if self.name == "Krupp All-Purpose":
            return KruppAllPurposeKernel(self.krupp_row)
        if self.name == "USN Empirical":
            return UsnEmpiricalKernel()
        raise ValueError(f"Unknown kernel: {self.name!r}")

    @property
    def is_facehard(self) -> bool:
        return self.name == "FACEHARD"

    def label(self) -> str:
        """Kernel name as shown in titles and CSV headers."""
        if self.name == "Krupp All-Purpose":
            return f"{self.name} ({krupp_row_label(self.krupp_row)})"
        return self.name


def krupp_row_label(row: PlateState) -> str:
    for text, state in KRUPP_ROWS:
        if state is row:
            return text
    return str(getattr(row, "value", row))


# ----- Numbers ---------------------------------------------------------------


def is_facehard_result(result: object) -> bool:
    return getattr(result, "kernel", "") == "facehard"


#: FACEHD80 gives no number for a limit velocity above this: SUB FOURKCHK
#: (FH80MAIN.BAS:1707-1717) prints ">4000 ft/sec" instead. Every view does
#: the same with a FACEHARD limit, and shows nothing derived from the hidden
#: number either (no percentage, no point on a curve).
# The threshold and the text are the port's (calc.facehard.report).
FH80_VELOCITY_CEILING_FPS = VELOCITY_CEILING_FPS
FH80_ABOVE_CEILING = ABOVE_CEILING_TEXT


def whole(value: float) -> int:
    """A velocity as the whole number the original programs print.

    Both FACEHD80 and M79APCLC print INT(x + .5): a half goes UP. Python's
    `f"{x:.0f}"` rounds an exact half to the even neighbor (2274.5 -> "2274"
    where M79apclc.exe prints 2275), so every limit and velocity shown as a
    whole number in the views goes through this function. The rule itself is
    the calc layer's (`calc.result.round_half_up`, the one
    `Result.penetrates_nbl` compares with), not repeated here.
    """
    return round_half_up(value)


def fmt_whole(value: float, unit: str = " fps") -> str:
    """A velocity (or other whole-unit quantity) for display; "—" for no value."""
    if value is None or not math.isfinite(value):
        return "—"
    return f"{whole(value)}{unit}"


def above_fh80_ceiling(value: float, *, facehard: bool) -> bool:
    """True for a FACEHARD limit that FACEHD80 would print as ">4000 ft/sec"."""
    return bool(
        facehard and value is not None and math.isfinite(value)
        and value > FH80_VELOCITY_CEILING_FPS
    )


def fmt_fps(value: float, *, facehard: bool = False) -> str:
    """A limit velocity. NaN is "—"; a FACEHARD limit above 4000 is printed
    as FACEHD80 prints it."""
    if value is None or not math.isfinite(value):
        return "—"
    if above_fh80_ceiling(value, facehard=facehard):
        return FH80_ABOVE_CEILING
    return f"{whole(value)} fps"


def printed_nbl(result: Result) -> int | None:
    """The Navy limit as the kernel's own program prints it, when the kernel
    hands that number over: M79APCLC's `NBL_printed` (M79apclc.exe's
    single-precision arithmetic and INT(x + .5)). None for the other kernels
    and when the program prints no number."""
    if result.kernel == "m79apclc":
        printed = result.intermediates.get("NBL_printed")
        if isinstance(printed, (int, float)) and math.isfinite(printed):
            return int(printed)
    return None


def fmt_nbl(result: Result) -> str:
    """The Navy limit of a Result as its own program prints it: M79APCLC's
    printed number where the kernel gives it, else the limit to the whole
    ft/sec (and ">4000 ft/sec" for FACEHARD above its ceiling)."""
    printed = printed_nbl(result)
    if printed is not None:
        return f"{printed} fps"
    return fmt_fps(result.naval_limit_fps, facehard=is_facehard_result(result))


def fmt_fh80_velocity(value: float) -> str:
    """One velocity of FACEHD80's page 2, as SUB FOURKCHK renders it."""
    if value is None or not math.isfinite(value):
        return "—"
    if above_fh80_ceiling(value, facehard=True):
        return FH80_ABOVE_CEILING
    return f"{whole(value)} ft/sec"


def fmt_pct_of_limit(pct: float, limit: float, name: str, *, facehard: bool = False) -> str:
    """"V_strike as % of limit" for one limit (`name` = "NBL" / "HBL"). No
    percentage is shown of a limit FACEHD80 gives no number for."""
    if above_fh80_ceiling(limit, facehard=facehard):
        return f"{name} {FH80_ABOVE_CEILING}: no percentage"
    if pct is None or not math.isfinite(pct):
        return f"— of {name}"
    return f"{pct:.1f}% of {name}"


def fmt_bracket(low: float, high: float, *, facehard: bool = False) -> str:
    """The low-to-high span of an uncertainty bracket."""
    if not (math.isfinite(low) and math.isfinite(high)):
        return "—"
    lo = fmt_fps(low, facehard=facehard)
    hi = fmt_fps(high, facehard=facehard)
    if lo == hi == FH80_ABOVE_CEILING:
        return f"{FH80_ABOVE_CEILING} at both ends"
    return f"{lo} – {hi}"  # noqa: RUF001 (en dash between two velocities)


def fmt_bound(low: float, high: float, *, unit: str = " fps", decimals: int = 0,
              facehard: bool = False) -> str:
    """Neighbor-derived bounds of a BoundedResult. A side without an anchor
    is not a number: one anchor gives a one-sided bound. A FACEHARD bound
    above 4000 ft/sec is shown as FACEHD80 prints such a limit (">4000")."""
    has_low = math.isfinite(low)
    has_high = math.isfinite(high)

    def number(value: float) -> str:
        if above_fh80_ceiling(value, facehard=facehard):
            return ">4000"
        # Whole numbers the way the programs print them; decimals (CSV) as given.
        return str(whole(value)) if decimals == 0 else f"{value:.{decimals}f}"

    if has_low and has_high:
        return f"{number(low)} – {number(high)}{unit}"  # noqa: RUF001
    if has_high:
        return f"≤ {number(high)}{unit} (upper bound only)"
    if has_low:
        return f"≥ {number(low)}{unit} (lower bound only)"
    return NO_BOUND


def fmt_bounded_hbl(result: BoundedResult, *, unit: str = " fps", decimals: int = 0) -> str:
    """Holing-limit bounds of a BoundedResult: the bounds, "no bound could
    be computed", or — for a formula without a holing limit
    (`BoundedResult.models_holing_limit`) — "not modelled by this formula"."""
    if not result.models_holing_limit:
        return HBL_NOT_MODELLED
    return fmt_bound(result.hbl_low_fps, result.hbl_high_fps, unit=unit, decimals=decimals,
                     facehard=is_facehard_result(result))


def fmt_thickness(thickness_in: float) -> str:
    """Plate thickness to the hundredth the input field holds."""
    return f"{thickness_in:.2f}\""


def fmt_signed_deg(value: float) -> str:
    """A signed angle; negative zero is printed as +0.00°."""
    return f"{value + 0.0:+.2f}°"


# ----- Shot inputs -----------------------------------------------------------


def shot_inputs_from_records(
    gun: Gun,
    shell: Shell,
    armor: Armor,
    *,
    plate_thickness_in: float,
    striking_velocity_fps: float,
    obliquity_deg: float = 0.0,
) -> ShotInputs:
    """A shot as the data records describe it: weight as fired, the record's
    body weight (None when the record has none), every FACEHARD question
    answered "no". The Calculation tab builds its own ShotInputs from its
    fields; this is for sweeps set up directly from record ids."""
    return ShotInputs(
        projectile_diameter_in=gun.caliber_in,
        projectile_weight_lb=shell.weight_lb,
        projectile_body_weight_lb=shell.body_weight_lb,
        striking_velocity_fps=striking_velocity_fps,
        obliquity_deg=obliquity_deg,
        plate_thickness_in=plate_thickness_in,
        armor=armor,
        shell=shell,
    )


# BACKING_METAL_TYPES (SUB BACKPRINT's table) is the port's: calc.facehard.nbl_pipeline.


def facehard_option_lines(
    inputs: ShotInputs, *, zomr_asked: bool | None = None,
) -> list[str]:
    """The FACEHARD-only answers of a shot, one line each, for audits,
    legends and CSV headers. Lists what was answered, including "no".

    `zomr_asked` says whether FACEHD80 puts its 15-20 degree soft-cap
    question for this shot (the kernel's `ZOMR_ASKED`), when that is known:
    the answer is then reported as used or as not asked. None (a sweep, where
    it differs from point to point) reports the answer held ready.
    """
    wb = inputs.projectile_body_weight_lb
    lines = [
        "Body weight WB: "
        + (f"{wb:g} lb" if wb is not None else "unknown (not given)"),
    ]
    nose: list[str] = []
    if inputs.cap_removed:
        nose.append("AP cap / hood and all nose coverings removed")
    if inputs.caphd_removed:
        nose.append(
            "windscreen and cap head removed"
            f" (combined weight {inputs.caphd_windscreen_weight_lb:g} lb)"
        )
    if inputs.windscreen_removed:
        nose.append(f"windscreen only removed (weight {inputs.windscreen_weight_lb:g} lb)")
    lines.append("Nose coverings lost before impact: " + ("; ".join(nose) if nose else "none"))
    answer = "yes" if inputs.softcap_works_in_zomr else "no"
    lines.append(
        "Soft AP cap / hood works in the 15-20 degree zone of mixed results: "
        + {
            None: f"{answer} (used only where FACEHD80 asks)",
            True: f"{answer} (FACEHD80 asks this for this shot)",
            False: "not asked for this shot",
        }[zomr_asked]
    )
    lines.append("Strongly curved plate: " + ("yes" if inputs.curved_plate else "no"))
    backing: list[str] = []
    if inputs.backing_wood_in > 0:
        backing.append(f"wood {inputs.backing_wood_in:g} in")
    if inputs.backing_cement_in > 0:
        backing.append(f"cement {inputs.backing_cement_in:g} in")
    if inputs.backing_metal_total_in > 0:
        kind = (
            BACKING_METAL_TYPES[inputs.backing_metal_type - 1]
            if 1 <= inputs.backing_metal_type <= len(BACKING_METAL_TYPES)
            else f"type {inputs.backing_metal_type}"
        )
        plates = "plate" if inputs.backing_num_plates == 1 else "plates"
        backing.append(
            f"metal {inputs.backing_metal_total_in:g} in"
            f" ({inputs.backing_num_plates} {plates}; {kind})"
        )
    lines.append("Backing: " + ("; ".join(backing) if backing else "none"))
    return lines


def facehard_class_text(nation: int | None, index: int | None) -> str:
    """Okun's own menu text for a FACEHARD projectile class, or a plain
    statement that none is set."""
    if nation is None or index is None:
        return "not mapped"
    try:
        return (
            f"{projectile_menu.nation_name(nation)} {index} — "
            f"{projectile_menu.menu_label(nation, index)}"
        )
    except KeyError:
        return f"nation {nation}, projectile {index} (not in FACEHD80's menus)"


# ----- Verdict ---------------------------------------------------------------


def verdict_text(result: Result | BoundedResult) -> str:
    """The one-line verdict of the Calculation tab.

    The comparison itself is the calc layer's (`Result.penetrates_nbl` /
    `penetrates_hbl`, taken at whole ft/s as Okun's programs do). "PARTIAL"
    exists only for a formula that models a holing limit.
    """
    if isinstance(result, BoundedResult):
        if result.has_any_bound:
            return "INDETERMINATE — plate quality undocumented; bounds only"
        return "REFUSED — " + NO_BOUND
    if result.is_refused:
        return "REFUSED — " + (result.applicability.message or "kernel refused")
    if result.penetrates_nbl:
        return "YES (full body penetration, NBL)"
    if result.models_holing_limit:
        if result.penetrates_hbl:
            return "PARTIAL (holes plate, HBL)"
        return "NO"
    return "NO (below NBL; holing limit " + HBL_NOT_MODELLED + ")"


def refusal_reason(result: Result | BoundedResult) -> str | None:
    """Why there is no number to show, or None when there is one."""
    if isinstance(result, BoundedResult):
        return None if result.has_any_bound else result.reason
    if result.is_refused:
        return result.applicability.message or "kernel refused"
    return None


def applicability_warning(result: object) -> str:
    """The kernel's WARN-level statement about a result that has a number
    (for example M79APCLC's own scope statement for a capped naval shell),
    or "" when there is none."""
    if isinstance(result, Result) and not result.is_refused \
            and result.applicability.level is Applicability.WARN:
        return result.applicability.message or ""
    return ""


def warning_lines(result: Result | BoundedResult) -> list[str]:
    """WARN-level applicability and an incomplete bracket: things the reader
    must see next to the number, not only in the audit. One entry each."""
    parts: list[str] = []
    warning = applicability_warning(result)
    if warning:
        parts.append(warning)
    if isinstance(result, Result) and not result.is_refused \
            and result.bracket.incomplete_reason:
        parts.append("Uncertainty bracket INCOMPLETE — " + result.bracket.incomplete_reason)
    return parts


def bulleted(notes: list[str]) -> str:
    """Several notes for one word-wrapped banner: one paragraph each, so a
    long statement (M79APCLC's is some 700 characters) stays readable."""
    if len(notes) <= 1:
        return "".join(notes)
    return "\n".join(f"• {note}" for note in notes)


def warning_summary(messages: list[str], total: int, unit: str) -> str:
    """One banner text for the kernel warnings of a whole sweep: each
    distinct statement once, with how many of the `total` points it applies
    to (`unit` = "bearings" / "ranges")."""
    counts: dict[str, int] = {}
    for message in messages:
        counts[message] = counts.get(message, 0) + 1
    return bulleted([
        f"Kernel warning ({n} of {total} {unit}): {message}"
        for message, n in counts.items()
    ])


# ----- Data provenance -------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SourceLine:
    """One citation of a data record used by the shot."""

    role: str          # "Range table us_16in…", "Armor US_ClassA_WWII", ...
    source: str
    url: str | None
    user_entry: bool   # the record comes from the user-data directory

    def text(self) -> str:
        tag = "  [USER ENTRY]" if self.user_entry else ""
        url = f" <{self.url}>" if self.url else ""
        return f"{self.role}{tag}: {self.source}{url}"

    def html(self) -> str:
        tag = " <b>[user entry]</b>" if self.user_entry else ""
        body = html.escape(self.source)
        if self.url:
            body = f"<a href='{html.escape(self.url, quote=True)}'>{body}</a>"
        return f"<li><i>{html.escape(self.role)}</i>{tag}: {body}</li>"


def data_provenance(
    registry: RegistryBundle,
    gun: Gun,
    shell: Shell,
    armor: Armor,
    range_table: RangeTable | None = None,
) -> list[SourceLine]:
    """The `_sources` of every data record a shot draws on, in the order
    range table, shell, gun, armor, armor plate-quality block(s).

    A record without any source is listed as such rather than left out, so
    an unsourced number cannot pass for a sourced one.
    """
    lines: list[SourceLine] = []

    def add(role: str, sources, user: bool) -> None:
        if not sources:
            lines.append(SourceLine(role, "(no source recorded)", None, user))
            return
        for c in sources:
            lines.append(SourceLine(role, c.source, c.url, user))

    user_gun = registry.is_user_gun(gun.id)
    user_armor = registry.is_user_armor(armor.id)
    if range_table is not None:
        add(
            f"Range table {range_table.id} (MV {whole(range_table.mv_fps)} fps)",
            range_table.sources, registry.is_user_range_table(range_table.id),
        )
    add(f"Shell {shell.id}", shell.sources, user_gun)
    add(f"Gun {gun.id}", gun.sources, user_gun)
    add(f"Armor {armor.id}", armor.sources, user_armor)
    for label, block in (
        ("FACEHARD plate quality", armor.pqf_facehard),
        ("M79APCLC plate quality", armor.pqf_m79apclc),
    ):
        if block is not None:
            sourced = "" if block.is_sourced else " — UNDOCUMENTED"
            add(f"Armor {armor.id}, {label}{sourced}", block.sources, user_armor)
    return lines


def citations_html(kernel_citations, provenance: list[SourceLine]) -> str:
    """The Citations panel: the formula's source, then the data's."""
    parts: list[str] = []
    if kernel_citations:
        parts.append("<b>Formula</b><ul>")
        for c in kernel_citations:
            body = html.escape(c.source)
            if c.url:
                body = f"<a href='{html.escape(c.url, quote=True)}'>{body}</a>"
            parts.append(f"<li>{body}</li>")
        parts.append("</ul>")
    if provenance:
        parts.append("<b>Data</b><ul>")
        parts.extend(line.html() for line in provenance)
        parts.append("</ul>")
    return "".join(parts) if parts else "(no citations attached)"
