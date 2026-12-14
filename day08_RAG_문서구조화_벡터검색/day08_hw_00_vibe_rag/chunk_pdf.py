import json
import re
from html import unescape
from pathlib import Path

from langchain_core.documents import Document


BASE = Path(__file__).resolve().parent
TARGET_SIZE = 1200
SECTIONS = {"고용지원", "주거지원", "주거대출"}


def plain_text(markup):
    text = re.sub(r"</t[dh]>", " | ", markup)
    text = re.sub(r"</tr>", "\n", text)
    text = re.sub(r"</(?:p|h1|h2|li)>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"[ \t]+", " ", unescape(text)).strip(" \n|")


def chunk_elements(elements):
    chunks = []
    title_pages = {item["metadata"]["page"] for item in elements
                   if plain_text(item["page_content"]).startswith("Ⅰ 대상")}
    parts = []
    categories = []
    page = section = policy = None
    looking_for_title = True

    def flush():
        if parts:
            chunks.append(Document(
                page_content="\n".join(parts),
                metadata={"page": page, "section": section, "policy": policy,
                          "categories": list(dict.fromkeys(categories))},
            ))
            parts.clear()
            categories.clear()

    for element in elements:
        metadata = element["metadata"]
        category = metadata["category"]
        text = plain_text(element["page_content"])
        if category in {"header", "footer", "figure"} or not text:
            continue
        if text in SECTIONS or text.isdigit() or text == f"청년층 {metadata['page']}":
            continue
        if (metadata["page"], metadata["section"]) != (page, section):
            flush()
            page, section = metadata["page"], metadata["section"]
            looking_for_title = page in title_pages

        if looking_for_title:
            if text.startswith("Ⅰ 대상"):
                looking_for_title = False
            elif category in {"heading1", "paragraph"} and not text.startswith("Ⅰ "):
                policy = text
                looking_for_title = False
        if parts and len("\n".join(parts)) + len(text) + 1 > TARGET_SIZE:
            flush()
        parts.append(text)
        categories.append(category)
    flush()
    return chunks


def main():
    source = BASE / "outputs" / "parsed_elements.json"
    elements = json.loads(source.read_text(encoding="utf-8"))
    chunks = chunk_elements(elements)
    output = BASE / "outputs" / "chunks.json"
    output.write_text(json.dumps(
        [{"page_content": chunk.page_content, "metadata": chunk.metadata} for chunk in chunks],
        ensure_ascii=False, indent=2,
    ), encoding="utf-8")
    print(f"{len(chunks)}개 청크 저장: {output}")
    print(f"길이 범위: {min(map(lambda c: len(c.page_content), chunks))}~{max(map(lambda c: len(c.page_content), chunks))}자")


if __name__ == "__main__":
    main()
