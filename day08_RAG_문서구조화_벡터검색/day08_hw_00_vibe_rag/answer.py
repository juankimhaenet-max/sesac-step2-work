from search_chunks import search_chunks


def answer_question(question, store, llm):
    found = search_chunks(question, store=store)
    if not found:
        return "안내서에서 관련 근거를 찾지 못했습니다."

    context = "\n\n".join(
        f"[{item['metadata']['page']}쪽 | {item['metadata']['section']}]\n{item['page_content']}"
        for item in found
    )
    response = llm.invoke([
        ("system", "너는 청년 복지서비스를 안내한다. 제공된 안내서 근거만 사용해 한국어로 간결하게 답한다. "
         "근거에서 답을 확인할 수 없으면 확인할 수 없다고 말한다. "
         "답을 확인한 경우 마지막 줄에 실제 사용한 원본 쪽 번호만 '근거: N쪽' 형식으로 적는다."),
        ("human", f"안내서 근거:\n{context}\n\n질문: {question}"),
    ])
    return response.content
