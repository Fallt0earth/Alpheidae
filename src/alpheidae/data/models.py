"""Pydantic data models for armors, guns, shells, and range tables.

Validation rules enforce historical-data discipline:
- Every numeric block of interest accepts an optional `_sources:` list (citations).
- Armor PQFs must declare `is_sourced` explicitly; unsourced armors carry neighbor IDs.
- Range tables are stored separately as CSVs; this module models the sidecar metadata.
- FH80 indices must name an entry of Okun's own selection menus (see the
  `FH80_*` limits below); an index outside them is refused at load instead of
  surfacing as a KeyError inside the FACEHARD kernel.

Checks that need more than one record (neighbor ids, range-table links) and
checks that are warnings rather than errors (a range-table row whose angle of
fall is below its angle of elevation) live in `loader.py`.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from enum import Enum
from types import MappingProxyType
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# ----- FH80 selection limits ----------------------------------------------------------
#
# The largest selection FACEHD80.EXE accepts at each of its menus (the MX the
# program sets before GOSUB SELECTION / SELECTPROJ). Kept here as plain numbers
# so the data layer does not import the calc layer; tests/test_data_validation.py
# asserts they equal the ported tables in `alpheidae.calc.facehard`.

#: Armor types: FH80MAIN.BAS:187 `MX = 25: OLDSEL = ARMR: GOSUB SELECTION`.
FH80_ARMOR_INDEX_MAX = 25
#: Projectile nations: FH80MAIN.BAS:937 `MX = 8: OLDSEL = NATION: GOSUB SELECTION`.
FH80_NATION_INDEX_MAX = 8
#: Nation index -> number of projectile classes in that nation's menu
#: (FH80MAIN.BAS:1834, 1843, 1852, 1861, 1870, 1879, 1888, 1897).
FH80_PROJECTILE_COUNTS: Mapping[int, int] = MappingProxyType(
    {1: 20, 2: 17, 3: 18, 4: 9, 5: 12, 6: 10, 7: 8, 8: 8}
)


def _require_non_blank_id(value: str, what: str) -> str:
    if not value.strip():
        raise ValueError(f"{what} id must not be empty")
    return value


# ----- Citation handling --------------------------------------------------------------


class CitationModel(BaseModel):
    """Pydantic mirror of citations.Citation (kept separate to avoid mixing ABCs)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source: str
    url: str | None = None
    retrieved: date | None = None
    notes: str | None = None


# ----- Armor --------------------------------------------------------------------------


class ArmorType(str, Enum):
    FACE_HARDENED = "face_hardened"
    HOMOGENEOUS = "homogeneous"
    WROUGHT_IRON = "wrought_iron"


class PqfNeighborRelationship(str, Enum):
    UPPER = "upper"
    LOWER = "lower"


class PqfNeighbor(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    id: str  # armor id
    relationship: PqfNeighborRelationship


class ThicknessPqfPoint(BaseModel):
    """One (thickness, PQF) point in a thickness-dependent PQF curve."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    thickness_in: Annotated[float, Field(gt=0, lt=50)]
    pqf: Annotated[float, Field(gt=0, lt=2.0)]


class PqfBlock(BaseModel):
    """Plate Quality Factor for an armor.

    Either:
      - is_sourced=True with `value` (and optionally `thickness_curve` overrides), OR
      - is_sourced=False with `pqf_neighbors` listing nearest documented anchors.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True)

    is_sourced: bool
    value: float | None = None
    thickness_curve: list[ThicknessPqfPoint] | None = None
    uncertainty_low: float | None = None
    uncertainty_high: float | None = None
    pqf_neighbors: list[PqfNeighbor] | None = None
    sources: list[CitationModel] = Field(default_factory=list, alias="_sources")

    @model_validator(mode="after")
    def _check_sourced_xor_neighbors(self) -> PqfBlock:
        if self.is_sourced:
            if self.value is None and self.thickness_curve is None:
                raise ValueError(
                    "is_sourced=True requires `value` or `thickness_curve`"
                )
        else:
            if self.value is not None:
                raise ValueError("is_sourced=False must not set `value`")
            if not self.pqf_neighbors:
                raise ValueError(
                    "is_sourced=False requires `pqf_neighbors` (nearest documented anchors)"
                )
        return self


class Armor(BaseModel):
    """A historical armor type."""

    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True)

    id: str
    nation: str  # ISO-2 ish: "US", "DE", "UK", "JP", "IT", "FR", "RU", "AH"
    name: str
    type: ArmorType
    years: tuple[int, int]
    bhn_face: float | None = None  # face-hardened only
    bhn_back: float | None = None
    bhn: float | None = None  # homogeneous only
    chill_depth_pct: float | None = None  # face-hardened only; fraction 0..1
    blt: float | None = None  # back-layer thickness fraction 0..1
    pct_elongation: float  # a FRACTION in (0, 1] (0.25 = 25 %, as for STS)
    pqf_facehard: PqfBlock | None = None
    pqf_m79apclc: PqfBlock | None = None
    fh80_armor_index: int | None = None  # 1-25, links to FH80ArmorIndex for FacehardKernel
    sources: list[CitationModel] = Field(default_factory=list, alias="_sources")
    notes: str | None = None

    @field_validator("id")
    @classmethod
    def _id_not_blank(cls, v: str) -> str:
        return _require_non_blank_id(v, "armor")

    @field_validator("pct_elongation")
    @classmethod
    def _pct_elongation_is_a_fraction(cls, v: float) -> float:
        # The M79APCLC kernel multiplies this by 100 to get Okun's PE in
        # percent; a value typed as a percentage (25) would become PE = 2500.
        if not 0.0 < v <= 1.0:
            raise ValueError(
                "pct_elongation is a fraction above 0 and up to 1 "
                f"(0.25 means 25 %); got {v:g}"
            )
        return v

    @field_validator("fh80_armor_index")
    @classmethod
    def _fh80_armor_index_in_menu(cls, v: int | None) -> int | None:
        if v is not None and not 1 <= v <= FH80_ARMOR_INDEX_MAX:
            raise ValueError(
                f"fh80_armor_index must be 1-{FH80_ARMOR_INDEX_MAX}, the armor "
                f"types FACEHARD offers (FH80MAIN.BAS:187); got {v}"
            )
        return v

    @model_validator(mode="after")
    def _check_consistency(self) -> Armor:
        if self.type is ArmorType.FACE_HARDENED:
            if self.bhn_face is None or self.bhn_back is None:
                raise ValueError(
                    f"face_hardened armor {self.id!r} requires bhn_face and bhn_back"
                )
            if self.pqf_facehard is None:
                raise ValueError(
                    f"face_hardened armor {self.id!r} requires pqf_facehard block"
                )
        elif self.type is ArmorType.HOMOGENEOUS:
            if self.bhn is None:
                raise ValueError(f"homogeneous armor {self.id!r} requires bhn")
            if self.pqf_m79apclc is None:
                raise ValueError(
                    f"homogeneous armor {self.id!r} requires pqf_m79apclc block"
                )
        return self


# ----- Shell / Gun --------------------------------------------------------------------


class ShellType(str, Enum):
    APC = "APC"  # armor-piercing capped
    APCBC = "APCBC"  # APC with ballistic cap (windscreen)
    AP = "AP"  # plain armor-piercing (uncapped)
    SAP = "SAP"  # semi armor-piercing
    SAPC = "SAPC"
    SAPBC = "SAPBC"
    CPBC = "CPBC"  # common pointed ballistic cap
    COMMON = "Common"  # historical "Common shell" — pointed, sometimes capped,
                       # less-effective AP. Equivalent to CP (uncapped) or CPBC
                       # (windshield-equipped). Preserved as its own type because
                       # primary sources (NavWeaps, BuOrd) record "Common" as the
                       # historical designation distinct from AP and CPBC.
    HE = "HE"
    HC = "HC"  # high capacity
    AAC = "AAC"  # anti-aircraft common


class CapType(str, Enum):
    NONE = "none"
    SOFT = "soft"
    HARD = "hard"


class Shell(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True)

    id: str
    type: ShellType
    weight_lb: Annotated[float, Field(gt=0)]
    weight_kg: Annotated[float, Field(gt=0)]
    body_weight_lb: float | None = None  # WB in FH80, optional
    burster_lb: float | None = None
    burster_type: str | None = None
    length_in: float | None = None
    crh_external: float | None = None
    crh_form: str | None = None  # "4crh", "6/12crh compound", "9crh", etc.
    cap_type: CapType = CapType.NONE
    windscreen: bool = False
    new_gun_mv_fps: float | None = None
    avg_gun_mv_fps: float | None = None
    supercharge_mv_fps: float | None = None
    fuze: str | None = None
    fuze_delay_s: float | None = None
    # FH80 mapping: nation index 1-8, projectile index per-nation (used by
    # FacehardKernel). A nation without a projectile index is allowed: it
    # records the shell's nation while no class of Okun's menu is claimed for
    # it (FACEHARD then refuses the shell rather than guess a class).
    fh80_nation_index: int | None = None
    fh80_projectile_index: int | None = None
    sources: list[CitationModel] = Field(default_factory=list, alias="_sources")
    notes: str | None = None

    @field_validator("id")
    @classmethod
    def _id_not_blank(cls, v: str) -> str:
        return _require_non_blank_id(v, "shell")

    @field_validator("weight_lb", "weight_kg")
    @classmethod
    def _positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("weight must be > 0")
        return v

    @model_validator(mode="after")
    def _fh80_indices_in_menus(self) -> Shell:
        nation = self.fh80_nation_index
        proj = self.fh80_projectile_index
        if nation is not None and not 1 <= nation <= FH80_NATION_INDEX_MAX:
            raise ValueError(
                f"fh80_nation_index must be 1-{FH80_NATION_INDEX_MAX}, the "
                f"nations FACEHARD offers (FH80MAIN.BAS:937); got {nation}"
            )
        if proj is not None:
            if nation is None:
                raise ValueError(
                    f"fh80_projectile_index {proj} is set without "
                    "fh80_nation_index; FACEHARD numbers its projectile "
                    "classes per nation, so the index alone names no class"
                )
            count = FH80_PROJECTILE_COUNTS[nation]
            if not 1 <= proj <= count:
                raise ValueError(
                    f"fh80_projectile_index {proj} is not in FACEHARD's "
                    f"projectile menu for nation {nation}, which has entries "
                    f"1-{count} (FH80MAIN.BAS:1834-1897)"
                )
        return self


class Gun(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True)

    id: str
    nation: str
    name: str
    caliber_mm: float
    caliber_in: float
    barrel_calibers: float
    year_introduced: int | None = None
    ships: list[str] = Field(default_factory=list)
    shells: list[Shell]
    # The ids of this gun's range tables (data/range_tables/<id>.yaml + .csv),
    # in the order they should be tried. The loader checks that every id
    # exists, names this gun in its own `gun_id` and one of this gun's shells
    # in `shell_id`. A table that names this gun but is NOT listed here is
    # still used, after the listed ones: see RegistryBundle.range_tables_for.
    range_table_ids: list[str] = Field(default_factory=list)
    sources: list[CitationModel] = Field(default_factory=list, alias="_sources")
    notes: str | None = None

    @field_validator("id")
    @classmethod
    def _id_not_blank(cls, v: str) -> str:
        return _require_non_blank_id(v, "gun")

    @model_validator(mode="after")
    def _shells_present_and_unique(self) -> Gun:
        # The GUI and RegistryBundle.shell() select a shell by id, so two
        # shells sharing an id cannot be told apart (the first would be used
        # whichever one is picked), and a gun without shells cannot be fired.
        if not self.shells:
            raise ValueError(f"gun {self.id!r} lists no shells; it needs at least one")
        seen: set[str] = set()
        repeated: list[str] = []
        for shell in self.shells:
            if shell.id in seen and shell.id not in repeated:
                repeated.append(shell.id)
            seen.add(shell.id)
        if repeated:
            raise ValueError(
                f"gun {self.id!r} has more than one shell with id "
                f"{', '.join(repr(s) for s in repeated)}; shell ids must be "
                "unique within a gun"
            )
        return self


# ----- Range tables -------------------------------------------------------------------


class RangeTableRow(BaseModel):
    """One row of a range table.

    The loader (`loader._load_range_table_csv`) additionally requires every
    angle of fall read from a CSV to lie within 0-90 degrees, and reports a
    row whose angle of fall is below its angle of elevation. Those checks are
    made there, per CSV line, and not here.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    range_yd: Annotated[float, Field(ge=0)]
    elev_deg: float | None = None  # gun-elevation; optional since L/W penetration
                                   # tables omit it (only AoF + V_strike are
                                   # primary in those derivations).
    aof_deg: float  # angle of fall, from horizontal
    tof_s: float | None = None
    vstrike_fps: Annotated[float, Field(gt=0)]
    max_ord_ft: float | None = None


class Atmosphere(str, Enum):
    ICAO_SEA_LEVEL = "ICAO_sea_level"  # 15°C / 1013.25 hPa / 0% RH
    ADMIRALTY_70F = "admiralty_70F"  # BR 980 spec
    UNKNOWN = "unknown"


class RangeTable(BaseModel):
    """Range-table sidecar metadata; rows live in the parallel CSV file.

    A range table is computed for ONE muzzle velocity (`mv_fps`): its striking
    velocities and angles of fall do not apply to the same gun and shell fired
    at another muzzle velocity. See RegistryBundle.range_tables_for.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True)

    id: str
    gun_id: str
    shell_id: str
    mv_fps: Annotated[float, Field(gt=0)]
    drag_curve: str | None = None  # "Type 1 / 4 / 6 / 8 / KD8" or freeform
    atmosphere: Atmosphere = Atmosphere.UNKNOWN
    notes: str | None = None
    sources: list[CitationModel] = Field(default_factory=list, alias="_sources")
    rows: list[RangeTableRow]  # populated by loader from CSV

    @field_validator("id")
    @classmethod
    def _id_not_blank(cls, v: str) -> str:
        return _require_non_blank_id(v, "range table")

    @model_validator(mode="after")
    def _rows_sorted_unique(self) -> RangeTable:
        ranges = [r.range_yd for r in self.rows]
        if ranges != sorted(ranges):
            raise ValueError(f"range table {self.id!r} rows not sorted by range_yd")
        if len(set(ranges)) != len(ranges):
            raise ValueError(f"range table {self.id!r} has duplicate range_yd values")
        return self


# ----- Helper for YAML-side citation key normalization ------------------------------


def normalize_yaml_dict(d: dict[str, Any]) -> dict[str, Any]:
    """Recursively rename `_sources` -> `sources` for pydantic alias consumption.

    YAML uses the `_sources:` convention (underscore prefix to reserve future fields),
    but pydantic's alias machinery accepts the underscored form natively when
    populate_by_name=True is set. This helper exists for callers that prefer to
    pre-normalize before validation; current models accept the YAML form directly.
    """
    if isinstance(d, dict):
        return {
            ("sources" if k == "_sources" else k): normalize_yaml_dict(v)
            for k, v in d.items()
        }
    if isinstance(d, list):
        return [normalize_yaml_dict(x) for x in d]  # type: ignore[return-value]
    return d
