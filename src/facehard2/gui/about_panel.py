"""About panel — version info, attribution, and the In Remembrance section."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from facehard2 import __version__


_REMEMBRANCE = (
    "<h2>In Remembrance — Nathan Okun (d. 2024)</h2>"
    "<p>For decades, Nathan Okun freely shared his naval armor research with "
    "the historian, wargaming, and naval-history communities. His FACEHARD "
    "and M79APCLC programs, his metallurgy tables, his exhaustive "
    "<i>Major Historical Naval Armor Penetration Formulae</i>, and his "
    "tireless contributions to the navweaps and combinedfleet forums "
    "are the foundation on which this tool is built.</p>"
    "<p>The FACEHARD and M79APCLC kernels in this application are faithful "
    "Python ports of his QuickBASIC source, validated bit-for-bit against "
    "his original compiled binaries. The port is undertaken in gratitude "
    "for his work and to ensure his methods remain accessible on modern "
    "systems long after the original 16-bit binaries can no longer run "
    "natively.</p>"
    "<p style='color:#666;'><i>Nathan Okun's source is bundled in the "
    "preservation bundle alongside this application; we recommend "
    "running it directly when bit-exact reproduction of his published "
    "results is required.</i></p>"
)

_ATTRIBUTION = (
    "<h3>Attribution &amp; Sources</h3>"
    "<ul>"
    "<li>Penetration formulae: Nathan Okun, "
    "<a href='http://navweaps.com/index_nathan/Hstfrmla.php'>"
    "Major Historical Naval Armor Penetration Formulae</a></li>"
    "<li>FACEHARD 8.0 source (QuickBASIC, 8 August 2018): "
    "<a href='http://www.combinedfleet.com/gunarmor.htm'>combinedfleet.com</a></li>"
    "<li>M79APCLC source: "
    "<a href='http://navweaps.com/index_nathan/M79apdoc.php'>navweaps.com</a></li>"
    "<li>Compound-angle formulation: Okun, "
    "<a href='https://www.tapatalk.com/groups/warships1discussionboards/armor-penetration-and-compound-angles-t37974.html'>"
    "NavWeaps Forums (2018)</a></li>"
    "<li>Range tables: BuOrd OP 770 (US 16\"/50 Mk 7) and individual navweaps gun pages</li>"
    "<li>De Marre, Krupp All-Purpose, USN Empirical/Garzke-Dulin formulae: "
    "Okun, navweaps.com (multiple references); Priestle, "
    "<a href='http://www.navweaps.com/index_tech/tech-109.php'>tech-109.php</a></li>"
    "</ul>"
    "<h3>Disclaimers</h3>"
    "<p>This tool is intended for academic-historical research. Output values "
    "carry epistemic uncertainty (Okun's recommended ±2.5% V / ±2.5° Ob bracket); "
    "armors with no documented Plate Quality Factor (Russian/Soviet, Austro-Hungarian, "
    "French WWI per Okun §7.5) refuse single-value answers and report bounded ranges only.</p>"
)


class AboutPanel(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 30, 40, 30)
        layout.setSpacing(8)

        title = QLabel(
            f"<h1>Facehard 2.0</h1>"
            f"<p>Version {__version__} &nbsp;&middot;&nbsp; "
            f"the open-source successor to Nathan Okun's FACEHARD 8.0</p>"
        )
        title.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(title)

        remembrance = QLabel(_REMEMBRANCE)
        remembrance.setTextFormat(Qt.TextFormat.RichText)
        remembrance.setWordWrap(True)
        remembrance.setOpenExternalLinks(True)
        layout.addWidget(remembrance)

        attribution = QLabel(_ATTRIBUTION)
        attribution.setTextFormat(Qt.TextFormat.RichText)
        attribution.setWordWrap(True)
        attribution.setOpenExternalLinks(True)
        layout.addWidget(attribution)

        layout.addStretch()
