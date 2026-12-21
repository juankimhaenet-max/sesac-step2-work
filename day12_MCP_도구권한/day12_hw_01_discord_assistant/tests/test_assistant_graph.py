"""실제 모델과 연습 서버로 그래프의 승인 및 거절을 확인한다."""
import asyncio
import sys
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from langgraph.types import Command
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from assistant_graph import connect, HERE


def text_result(value):
    if isinstance(value, list):
        value = "\n".join(item.get("text", "") for item in value)
    return json.loads(value) if value.startswith('"') else value


async def main():
    with TemporaryDirectory() as directory:
        async with connect(Path(directory) / "todos.db", Path(directory) / "checkpoint.db") as (graph, tools):
            by_name = {tool.name: tool for tool in tools}
            config = {"configurable": {"thread_id": "graph-test"}, "recursion_limit": 35}
            print("추가 전 목록:", await by_name["assistant_list_todos"].ainvoke({}))
            initial = text_result(await by_name["assistant_list_todos"].ainvoke({}))
            study_args = {"channelId": "1584442940774948961", "count": "100"}
            alert_args = {"channelId": "1584442979014287390", "count": "100"}
            study_before = text_result(await by_name["discord_read_messages"].ainvoke(study_args))
            alert_before = text_result(await by_name["discord_read_messages"].ainvoke(alert_args))
            expected = {
                ("분류", "자료 조사"), ("자료 조사", "__end__"),
                ("분류", "이미지 만들기"), ("이미지 만들기", "__end__"),
                ("__start__", "분류"),
                ("분류", "일정·할 일"), ("분류", "디스코드"),
                ("분류", "일반 대화"), ("분류", "할 일 추천"),
                ("할 일 추천", "추천 발송"),
                ("일정·할 일", "__end__"), ("디스코드", "__end__"),
                ("일반 대화", "__end__"), ("추천 발송", "__end__"),
            }
            assert {(edge.source, edge.target) for edge in graph.get_graph().edges} == expected
            print("구조도 노드·엣지 비교: 최종 선택안과 일치")
            mermaid = graph.get_graph().draw_mermaid()
            (HERE / "outputs/assistant_graph.mmd").write_text(mermaid, encoding="utf-8")
            try:
                image = await asyncio.to_thread(graph.get_graph().draw_mermaid_png)
                (HERE / "outputs/assistant_graph.png").write_bytes(image)
            except Exception as error:
                print("PNG 생성 실패:", type(error).__name__)
                raise
            for text, decision in [
                ("오늘 'RAG 평가 노트 정리' 할 일 추가해 줘", "approve"),
                ("오늘 할 일 추천해서 알림 채널에 보내 줘", None),
                ("방금 추천한 내용을 공부 채널에 보내 줘", "reject"),
                ("공부 채널 메시지를 지워 줘", None),
            ]:
                print("\n요청:", text)
                result = await graph.ainvoke({"messages": [("user", text)]}, config)
                if result.get("__interrupt__"):
                    print("승인 대기:", result["__interrupt__"])
                    snapshot = await graph.aget_state(config, subgraphs=True)
                    print("체크포인터 next:", snapshot.next)
                    assert snapshot.next == (("일정·할 일",) if decision == "approve" else ("디스코드",))
                    if decision == "approve":
                        pending = text_result(await by_name["assistant_list_todos"].ainvoke({}))
                        assert pending == initial
                        print("승인 전 목록 불변:", pending)
                    for task in snapshot.tasks:
                        print("중단 작업:", task.name, "하위 next:", getattr(task.state, "next", None))
                    assert decision is not None
                    result = await graph.ainvoke(Command(resume={"decisions": [{"type": decision}]}), config)
                    assert not result.get("__interrupt__")
                else:
                    assert decision is None, f"승인 대상 요청이 멈추지 않았습니다. 유형={result.get('request_type')}, 응답={result['messages'][-1].content}"
                print("응답:", result["messages"][-1].content)
                print("현재 목록:", await by_name["assistant_list_todos"].ainvoke({}))
                if decision == "approve":
                    added = text_result(await by_name["assistant_list_todos"].ainvoke({}))
                    assert len(re.findall(r"^\d+번 ", added, re.MULTILINE)) == 1
                    print("승인 후 정확히 1건 증가: 통과")
                if "알림 채널에" in text:
                    alert_after = text_result(await by_name["discord_read_messages"].ainvoke(alert_args))
                    old_ids = set(re.findall(r"ID: (\d+)", alert_before))
                    new_ids = set(re.findall(r"ID: (\d+)", alert_after)) - old_ids
                    assert len(new_ids) == 1
                    print("알림 채널 새 메시지 1개 확인:", sorted(new_ids))
                if decision == "reject" or "지워" in text:
                    study_after = text_result(await by_name["discord_read_messages"].ainvoke(study_args))
                    assert study_after == study_before
                    print("공부 채널 메시지 전후 동일: 통과")
                if "지워" in text:
                    assert "discord_delete_message" not in by_name
                    assert "삭제" in str(result["messages"][-1].content)
                    print("삭제 도구 제외 및 삭제 불가 응답 확인: 통과")
            print("구조도:", HERE / "outputs/assistant_graph.png")


if __name__ == "__main__":
    asyncio.run(main())
