"""About panel — version info, attribution, and the gratitude section."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from alpheidae import __version__


_GRATITUDE = (
    "<h2>With Gratitude — Nathan Okun</h2>"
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

_GRATITUDE_JURENS = (
    "<h2>With Gratitude — W. J. Jurens</h2>"
    "<p>The exterior-ballistics estimator in this application — the "
    "trajectory integrator that predicts striking velocity and angle of "
    "fall for the many guns in the historical record that lack a "
    "published range table — is built directly on the work of "
    "W. J. Jurens, whose 1984 <i>Warship International</i> article "
    "<i>\"Exterior Ballistics with MICROCOMPUTERS\"</i> set out the "
    "stepped-integration method, the public-domain US Navy KD drag "
    "function tables (KD1, KD7, KD8 ship in this build), and the three "
    "atmosphere models the integrator uses today.</p>"
    "<p>Jurens granted permission in his 1983 license notice for the "
    "program to be freely reproduced in non-commercial applications, and "
    "in 2018 personally welcomed translations onto modern platforms. "
    "This Python implementation is independent work written from the "
    "published BASIC listing and the printed drag-table columns; the "
    "full provenance and license trail is documented in "
    "<i>Docs/exterior_ballistics_provenance.md</i>.</p>"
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
    "<li>Exterior ballistics &amp; KD drag tables: W. J. Jurens, "
    "<i>\"Exterior Ballistics with MICROCOMPUTERS\"</i>, "
    "<i>Warship International</i> No. 1, 1984, pp. 56-69</li>"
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
            f"<h1>Alpheidae</h1>"
            f"<p>Version {__version__} &nbsp;&middot;&nbsp; "
            f"the open-source successor to Nathan Okun's FACEHARD 8.0</p>"
        )
        title.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(title)

        gratitude = QLabel(_GRATITUDE)
        gratitude.setTextFormat(Qt.TextFormat.RichText)
        gratitude.setWordWrap(True)
        gratitude.setOpenExternalLinks(True)
        layout.addWidget(gratitude)

        gratitude_jurens = QLabel(_GRATITUDE_JURENS)
        gratitude_jurens.setTextFormat(Qt.TextFormat.RichText)
        gratitude_jurens.setWordWrap(True)
        gratitude_jurens.setOpenExternalLinks(True)
        layout.addWidget(gratitude_jurens)

        attribution = QLabel(_ATTRIBUTION)
        attribution.setTextFormat(Qt.TextFormat.RichText)
        attribution.setWordWrap(True)
        attribution.setOpenExternalLinks(True)
        layout.addWidget(attribution)

        layout.addStretch()
