"""Apply the AdaptiveGen academic report page layout to Pandoc's editable DOCX."""
import argparse
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Mm, Pt, RGBColor


def main(path):
    document = Document(path)
    section = document.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.top_margin = section.bottom_margin = Inches(.75)
    section.left_margin = section.right_margin = Inches(.78)
    section.different_first_page_header_footer = True
    footer = section.footer.paragraphs[0]
    footer_label = footer.add_run("ADAPTIVEGEN")
    footer_label.font.name = "Aptos"
    footer_label.font.size = Pt(9)
    tab = OxmlElement("w:ptab")
    for key, val in (("alignment", "right"), ("relativeTo", "margin"), ("leader", "none")):
        tab.set(qn(f"w:{key}"), val)
    footer._p.append(tab)
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)
    for style_name in ("Title", "Subtitle", "Heading 1", "Heading 2", "Normal"):
        style = document.styles[style_name]
        style.font.name = "Aptos"
        if style_name == "Normal":
            style.font.size = Pt(11)
        elif style_name in {"Title", "Heading 1", "Heading 2"}:
            style.font.color.rgb = RGBColor.from_string("11123F")
    document.styles["Title"].font.size = Pt(40)
    document.styles["Subtitle"].font.size = Pt(17)

    title = next(paragraph for paragraph in document.paragraphs if paragraph.text == "AdaptiveGen")
    title.paragraph_format.space_before = Pt(120)
    context = next(paragraph for paragraph in document.paragraphs if "BITS Pilani, Dubai Campus" in paragraph.text)
    context.paragraph_format.space_before = Pt(54)
    context.alignment = WD_ALIGN_PARAGRAPH.CENTER
    toc = document.element.body.find(qn("w:sdt"))
    if toc is not None:
        toc.addprevious(context._p)
        page_break = document.add_page_break()
        toc.addprevious(page_break._p)
    abstract = next(paragraph for paragraph in document.paragraphs if paragraph.text == "Abstract")
    abstract.paragraph_format.page_break_before = True
    references = next(paragraph for paragraph in document.paragraphs if paragraph.text == "References")
    references.paragraph_format.keep_with_next = True

    algorithm_start = next(index for index, paragraph in enumerate(document.paragraphs)
                           if paragraph.text.startswith("Algorithm 1."))
    document.paragraphs[algorithm_start].paragraph_format.keep_with_next = True
    document.paragraphs[algorithm_start + 1].paragraph_format.keep_together = True
    for paragraph in document.paragraphs:
        if paragraph.text.startswith("Table "):
            paragraph.paragraph_format.keep_with_next = True

    for table in document.tables:
        table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        for cell in table.rows[0].cells:
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.keep_with_next = True
        for row in table.rows:
            properties = row._tr.get_or_add_trPr()
            properties.append(OxmlElement("w:cantSplit"))
        if len(table.columns) == 2 and len(table.rows) <= 8:
            for row in table.rows[:-1]:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        paragraph.paragraph_format.keep_with_next = True
        if len(table.columns) != 7:
            continue
        table.autofit = False
        grader = table.cell(0, 0).text == "Grader"
        widths = (2.03, .56, .56, .78, .60, .74, .76) if grader else (1.88, .68, .70, .58, .67, .74, .73)
        for index, width in enumerate(widths):
            table.columns[index].width = Inches(width)
            for cell in table.columns[index].cells:
                cell.width = Inches(width)
                if index:
                    for paragraph in cell.paragraphs:
                        paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT

    document.save(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("docx", type=Path)
    main(parser.parse_args().docx)
