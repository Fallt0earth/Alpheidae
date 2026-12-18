"""About panel — version info, attribution, and the gratitude section."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from alpheidae import __version__
from alpheidae.resources import resource_path

# Edge length of the logo shown beside the title, in device-independent px.
_LOGO_PX = 128


_GRATITUDE = (
    "<h2>With Gratitude — Nathan Okun</h2>"
    "<p>For decades, Nathan Okun freely shared his naval armor research with "
    "the historian, wargaming, and naval-history communities. His FACEHARD "
    "and M79APCLC programs, his metallurgy tables, his exhaustive "
    "<i>Major Historical Naval Armor Penetration Formulae</i>, and his "
    "tireless contributions to the navweaps and combinedfleet forums "
    "are the foundation on which this tool is built.</p>"
    "<p>The FACEHARD and M79APCLC kernels in this application are faithful "
    "Python ports of his QuickBASIC source, tested against his original "
    "compiled programs: the project's test corpus holds what FACEHD80.EXE "
    "and M79apclc.exe print for the same inputs, and the ports are compared "
    "with it. The port is undertaken in gratitude "
    "for his work and to ensure his methods remain accessible on modern "
    "systems long after the original 16-bit binaries can no longer run "
    "natively.</p>"
    "<p><i>Nathan Okun's source is bundled in the "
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
    "program to be freely reproduced in non-commercial applications. "
    "This Python implementation is independent work written from the "
    "published BASIC listing and the printed drag-table columns; the "
    "full provenance and license trail is documented in the project "
    "repository (<i>Docs/exterior_ballistics_provenance.md</i>).</p>"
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
    "<li>Compound angle of impact: the net obliquity is the exact angle "
    "between the shell's line of flight and the plate normal; Okun's "
    "cosine-product short form ("
    "<a href='https://www.tapatalk.com/groups/warships1discussionboards/armor-penetration-and-compound-angles-t37974.html'>"
    "NavWeaps Forums, 2018</a>) is reported beside it</li>"
    "<li>Exterior ballistics &amp; KD drag tables: W. J. Jurens, "
    "<i>\"Exterior Ballistics with MICROCOMPUTERS\"</i>, "
    "<i>Warship International</i> No. 1, 1984, pp. 49-72</li>"
    "<li>Range tables: page images of BuOrd Ordnance Pamphlets OP 770 and "
    "OP 1188, John Campbell's <i>Naval Weapons of World War Two</i>, and "
    "NavWeaps gun pages; the record of where every table comes from is "
    "<i>Docs/range_table_verification.md</i> in the project repository</li>"
    "<li>De Marre, Krupp All-Purpose, USN Empirical/Garzke-Dulin formulae: "
    "Okun, navweaps.com (multiple references); Priestle, "
    "<a href='http://www.navweaps.com/index_tech/tech-109.php'>tech-109.php</a></li>"
    "</ul>"
    "<h3>Disclaimers</h3>"
    "<p>This tool is intended for academic-historical research. Output values "
    "carry epistemic uncertainty: every result is bracketed by ±2.5% in striking "
    "velocity and ±2.5° in obliquity, after Okun's advice to vary both about the "
    "actual impact (his sentence gives 2.5% for each; the degrees are this "
    "program's reading). An armor whose plate quality is not documented - in the "
    "shipped data, the Russian/Soviet legacy homogeneous plate - gets no "
    "single-value answer, only bounds from its documented neighbors.</p>"
)


_THIRD_PARTY = (
    "<h3>Third-party software</h3>"
    "<p>This program is built with Python, Qt and PySide6 (GNU Lesser General "
    "Public License v3), NumPy, SciPy, Matplotlib, pydantic and PyYAML. Their "
    "licences are below; the program's own source, from which it can be run "
    "against your own build of Qt, is at "
    "<a href='https://github.com/Fallt0earth/Alpheidae'>github.com/Fallt0earth/Alpheidae</a>.</p>"
)

NOTICES_FILE = "THIRD-PARTY-NOTICES.txt"


def third_party_notices() -> str:
    """The notices bundled with a frozen build, or - in a run from source,
    where the libraries are simply installed beside the program and carry
    their own licence files - a note saying how the file is made."""
    path = resource_path(NOTICES_FILE)
    if path is not None:
        return path.read_text(encoding="utf-8", errors="replace")
    return (
        "This copy is running from source, so nothing is bundled with it: Python, "
        "PySide6 / Qt (LGPL v3), NumPy, SciPy, Matplotlib, pydantic, PyYAML and their "
        "dependencies are the ones installed in this environment, each with its own "
        "licence files.\n\n"
        "A frozen build (Alpheidae.exe, the Microsoft Store package) carries the full "
        "notices here; they are written by tools/make_third_party_notices.py."
    )


class AboutPanel(QWidget):
    def __init__(self):
        super().__init__()
        # The text is long; scroll rather than let the word-wrapped labels
        # get squeezed and clipped on short windows or large system fonts.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(scroll)
        content = QWidget()
        scroll.setWidget(content)

        layout = QVBoxLayout(content)
        layout.setContentsMargins(40, 30, 40, 30)
        layout.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(20)
        # None when the logo file is missing or unreadable (the panel then
        # shows the title alone).
        self.logo_label: QLabel | None = None
        logo_path = resource_path("alpheidae.png")
        if logo_path is not None:
            pixmap = QPixmap(str(logo_path))
            if not pixmap.isNull():
                # Scale at the screen's pixel ratio so the logo stays crisp
                # on high-DPI displays.
                ratio = self.devicePixelRatioF()
                pixmap = pixmap.scaled(
                    int(_LOGO_PX * ratio), int(_LOGO_PX * ratio),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                pixmap.setDevicePixelRatio(ratio)
                self.logo_label = QLabel()
                self.logo_label.setPixmap(pixmap)
                self.logo_label.setFixedSize(_LOGO_PX, _LOGO_PX)
                header.addWidget(self.logo_label, 0, Qt.AlignmentFlag.AlignTop)

        title = QLabel(
            f"<h1>Alpheidae</h1>"
            f"<p>Version {__version__} &nbsp;&middot;&nbsp; "
            f"the open-source successor to Nathan Okun's FACEHARD 8.0</p>"
        )
        title.setTextFormat(Qt.TextFormat.RichText)
        header.addWidget(title, 1, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(header)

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

        third_party = QLabel(_THIRD_PARTY)
        third_party.setTextFormat(Qt.TextFormat.RichText)
        third_party.setWordWrap(True)
        third_party.setOpenExternalLinks(True)
        layout.addWidget(third_party)
        self.notices_button = QPushButton("Third-party licences…")
        self.notices_button.clicked.connect(self.show_third_party_notices)
        layout.addWidget(self.notices_button, 0, Qt.AlignmentFlag.AlignLeft)

        layout.addStretch()

    def show_third_party_notices(self) -> None:
        """The notices that ship with a frozen build, in a window of their own."""
        dialog = QDialog(self)
        dialog.setWindowTitle("Third-party licences")
        dialog.resize(760, 560)
        box = QVBoxLayout(dialog)
        text = QPlainTextEdit()
        text.setReadOnly(True)
        text.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        text.setPlainText(third_party_notices())
        box.addWidget(text)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(dialog.reject)
        box.addWidget(buttons)
        dialog.exec()
