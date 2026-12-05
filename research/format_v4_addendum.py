"""Format the short V4 addendum without changing its generated content."""
from pathlib import Path
import sys

from docx import Document
from docx.shared import Inches, Pt

path = Path(sys.argv[1])
document = Document(path)
section = document.sections[0]
section.left_margin = section.right_margin = Inches(.74)
section.top_margin = section.bottom_margin = Inches(.70)
table = document.tables[0]
table.autofit = False
for i, width in enumerate((1.65, 1.32, 4.02)):
    table.columns[i].width = Inches(width)
    for cell in table.columns[i].cells:
        cell.width = Inches(width)
        for paragraph in cell.paragraphs:
            paragraph.paragraph_format.space_after = Pt(4)
document.save(path)
