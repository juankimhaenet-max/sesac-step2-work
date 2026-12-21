"""비서 에이전트에 넘길 도구와 호출 승인 조건."""

from collections.abc import Collection, Iterable, Mapping
from typing import Literal, Protocol, TypeVar

from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain.agents.middleware.human_in_the_loop import InterruptOnConfig
from langgraph.prebuilt.tool_node import ToolCallRequest

Policy = Literal["allow", "approve", "deny"]
TOOL_POLICIES: dict[str, Policy] = {
    "assistant_send_file": "allow",
    "assistant_search_videos": "allow",
    "image_generate_image": "approve",
    "assistant_list_todos": "allow",
    "assistant_find_public_holidays": "allow",
    "assistant_days_until": "allow",
    "assistant_add_todo": "approve",
    "assistant_update_todo": "approve",
    "assistant_delete_todo": "approve",
    "discord_list_channels": "allow",
    "discord_read_messages": "allow",
    "discord_add_reaction": "allow",
    "discord_send_message": "allow",
    "discord_delete_message": "deny",
    "discord_delete_channel": "deny",
    "discord_delete_role": "deny",
    "discord_ban_member": "deny",
    "discord_upsert_role_channel_permissions": "deny",
    "discord_upsert_member_channel_permissions": "deny",
    "discord_read_private_messages": "deny",
    "discord_send_private_message": "deny",
}


class NamedTool(Protocol):
    name: str


Tool = TypeVar("Tool", bound=NamedTool)


def select_tools(tools: Iterable[Tool]) -> list[Tool]:
    """허용 및 승인 대상 도구만 원래 순서대로 돌려준다."""
    return [tool for tool in tools if TOOL_POLICIES.get(tool.name, "deny") != "deny"]


def build_interrupt_on(
    tools: Iterable[NamedTool], alert_channel_id: str | None
) -> dict[str, bool | InterruptOnConfig]:
    """현재 제공되는 도구 중 사람의 확인이 필요한 호출을 고른다."""
    alert_id = (alert_channel_id or "").strip()

    def needs_send_approval(request: ToolCallRequest) -> bool:
        channel_id = request.tool_call["args"].get("channelId")
        return not alert_id or channel_id != alert_id

    configs: dict[str, bool | InterruptOnConfig] = {}
    for tool in select_tools(tools):
        if TOOL_POLICIES[tool.name] == "approve":
            configs[tool.name] = {"allowed_decisions": ["approve", "reject"]}
        elif tool.name in ("discord_send_message", "assistant_send_file"):
            configs[tool.name] = {
                "allowed_decisions": ["approve", "reject"],
                "when": needs_send_approval,
            }
    return configs


def build_approval(
    tools: Iterable[NamedTool], alert_channel_id: str | None
) -> HumanInTheLoopMiddleware:
    """같은 정책 설정으로 에이전트에서 사용할 승인 미들웨어를 만든다."""
    return HumanInTheLoopMiddleware(interrupt_on=build_interrupt_on(tools, alert_channel_id))


def reaction_allowed(
    arguments: Mapping[str, object], read_messages: Collection[tuple[str, str]]
) -> bool:
    """실행 직전에 이번 요약에서 읽은 메시지에 대한 👀 반응인지 확인한다."""
    channel_id = arguments.get("channelId")
    message_id = arguments.get("messageId")
    return (
        arguments.get("emoji") == "👀"
        and isinstance(channel_id, str)
        and isinstance(message_id, str)
        and (channel_id, message_id) in read_messages
    )
