"""Pydantic data models for armors, guns, shells, and range tables.

Validation rules enforce historical-data discipline:
- Every numeric block of interest accepts an optional `_sources:` list (citations).
- Armor PQFs must declare `is_sourced` explicitly; unsourced armors carry neighbor IDs.
- Range tables are stored separately as CSVs; this module models the sidecar metadata.
"""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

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
    pct_elongation: float  # 0..1 (e.g. 0.25 for STS)
    pqf_facehard: PqfBlock | None = None
    pqf_m79apclc: PqfBlock | None = None
    fh80_armor_index: int | None = None  # 1-25, links to FH80ArmorIndex for FacehardKernel
    sources: list[CitationModel] = Field(default_factory=list, alias="_sources")
    notes: str | None = None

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
    # FH80 mapping: nation index 1-8, projectile index per-nation (used by FacehardKernel)
    fh80_nation_index: int | None = None
    fh80_projectile_index: int | None = None
    sources: list[CitationModel] = Field(default_factory=list, alias="_sources")
    notes: str | None = None

    @field_validator("weight_lb", "weight_kg")
    @classmethod
    def _positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("weight must be > 0")
        return v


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
    range_table_ids: list[str] = Field(default_factory=list)
    sources: list[CitationModel] = Field(default_factory=list, alias="_sources")
    notes: str | None = None


# ----- Range tables -------------------------------------------------------------------


class RangeTableRow(BaseModel):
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
    """Range-table sidecar metadata; rows live in the parallel CSV file."""

    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True)

    id: str
    gun_id: str
    shell_id: str
    mv_fps: float
    drag_curve: str | None = None  # "Type 1 / 4 / 6 / 8 / KD8" or freeform
    atmosphere: Atmosphere = Atmosphere.UNKNOWN
    notes: str | None = None
    sources: list[CitationModel] = Field(default_factory=list, alias="_sources")
    rows: list[RangeTableRow]  # populated by loader from CSV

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
