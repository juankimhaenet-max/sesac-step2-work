import json
import re
from pathlib import Path

from dotenv import load_dotenv
from langchain_upstage import UpstageDocumentParseLoader
from pypdf import PdfReader


BASE = Path(__file__).resolve().parent


def parse_pdf():
    load_dotenv()
    elements = UpstageDocumentParseLoader(
        str(BASE / "data" / "youth_welfare_2026.pdf"),
        split="element",
        output_format="html",
    ).load()

    pdf = PdfReader(BASE / "data" / "youth_welfare_2026.pdf")
    page_info = {}
    section = None
    for pdf_page, source in enumerate(pdf.pages, start=1):
        lines = [line.strip() for line in source.extract_text().splitlines() if line.strip()]
        top = " ".join(lines[:2])
        match = re.search(r"\b(\d+)\b", top)
        if not match:
            raise ValueError(f"PDF {pdf_page}쪽에서 원본 쪽 번호를 찾지 못함")
        found_sections = re.findall(r"(?:고용지원|주거지원|주거대출)", " ".join(lines[-5:]))
        if found_sections:
            section = found_sections[-1]
        if section is None:
            raise ValueError(f"PDF {pdf_page}쪽에서 절 이름을 찾지 못함")
        page_info[pdf_page] = (int(match.group(1)), section)

    for element in elements:
        pdf_page = element.metadata["page"]
        element.metadata["pdf_page"] = pdf_page
        element.metadata["page"], element.metadata["section"] = page_info[pdf_page]

    output = BASE / "outputs" / "parsed_elements.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(
        json.dumps(
            [{"page_content": element.page_content, "metadata": element.metadata} for element in elements],
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"{len(elements)}개 요소 저장: {output}")


if __name__ == "__main__":
    parse_pdf()
