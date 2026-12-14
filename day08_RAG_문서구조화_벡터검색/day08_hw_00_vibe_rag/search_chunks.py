import json
import re
from pathlib import Path

from index_chunks import open_store


BASE = Path(__file__).resolve().parent
SECTIONS = {"고용지원", "주거지원", "주거대출"}


def search_chunks(question, section=None, k=3, store=None):
    if section is not None and section not in SECTIONS:
        raise ValueError(f"절 이름은 {', '.join(sorted(SECTIONS))} 중 하나여야 함")
    if store is None:
        store = open_store()
    kwargs = {"k": k}
    if section:
        kwargs["filter"] = {"section": section}
    return [
        {"rank": rank, "similarity": 1 - distance, "page_content": doc.page_content,
         "metadata": doc.metadata}
        for rank, (doc, distance) in enumerate(
            store.similarity_search_with_score(question, **kwargs), start=1
        )
    ]


def main():
    readme = (BASE / "README.md").read_text(encoding="utf-8")
    line = next(line for line in readme.splitlines() if line.startswith("1. "))
    question = re.sub(r"\s*정답\s+.*$", "", line[3:]).strip()
    results = {
        "question": question,
        "unfiltered": search_chunks(question),
        "filtered_section": "고용지원",
        "filtered": search_chunks(question, section="고용지원"),
    }
    output = BASE / "outputs" / "search_question_1.json"
    output.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    for label in ("unfiltered", "filtered"):
        print(label)
        for item in results[label]:
            print(item["rank"], item["metadata"]["page"],
                  item["metadata"]["section"], round(item["similarity"], 4))
    print(f"저장: {output}")


if __name__ == "__main__":
    main()
