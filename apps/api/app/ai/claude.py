"""Nhánh Claude: vòng lặp tool tự viết trên Messages API (hợp đồng mục 9).

Lời model được giữ lại tới khi cả lượt thành công rồi mới gửi đi. Nhờ vậy một phản hồi bị từ
chối, đứt giữa chừng hay sai định dạng không bao giờ lộ nửa câu cho người dùng.
"""

import asyncio
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import anthropic
from starlette.concurrency import run_in_threadpool

from app.ai import kb, tools
from app.ai.budget import Usage
from app.ai.output_filter import filter_model_text
from app.ai.tools import ToolContext
from app.core.config import settings

logger = logging.getLogger("antam.ai")

MAX_ROUNDS = 5
MAX_TOKENS = 8000
TURN_TIMEOUT = 90.0


class ClaudeFailed(Exception):
    """Bỏ phản hồi của Claude; nơi gọi trả lời bằng engine cơ bản."""


@dataclass
class Outcome:
    text: str = ""
    cards: list[Any] = field(default_factory=list)
    sources: list[Any] = field(default_factory=list)
    # Các tin của riêng lượt này, lưu nguyên để gửi lại ở lượt sau.
    messages: list[dict[str, Any]] = field(default_factory=list)
    emergency: str | None = None


@dataclass(frozen=True)
class Request:
    model: str
    effort: str
    system: str
    history: list[dict[str, Any]]
    text: str
    # "Bây giờ là …": đi trong tin hệ thống sau tin người dùng để không phá bộ nhớ đệm.
    now: str


def make_client() -> anthropic.AsyncAnthropic:
    key = settings.anthropic_api_key.get_secret_value()
    if not key:
        raise ClaudeFailed("no_key")
    return anthropic.AsyncAnthropic(
        api_key=key, timeout=anthropic.Timeout(60.0, connect=10.0), max_retries=1
    )


async def run(
    request: Request, context: ToolContext, usage: Usage, status: Callable[[str | None, str], None]
) -> Outcome:
    """Chạy một lượt. Mọi hỏng hóc ném ClaudeFailed; `usage` luôn có số token đã dùng tới lúc đó."""
    try:
        async with asyncio.timeout(TURN_TIMEOUT):
            return await _run(request, context, usage, status)
    except TimeoutError as error:
        raise ClaudeFailed("timeout") from error
    except anthropic.APIStatusError as error:
        # Chỉ ghi mã lỗi: thân lỗi có thể nhắc lại nội dung người dùng.
        logger.warning("Claude trả HTTP %s, chuyển sang engine cơ bản", error.status_code)
        raise ClaudeFailed(f"http_{error.status_code}") from error
    except ClaudeFailed:
        raise
    except Exception as error:
        # Hỏng kiểu gì cũng phải còn câu trả lời của engine cơ bản. Chỉ ghi loại lỗi.
        logger.warning("Claude lỗi %s, chuyển sang engine cơ bản", type(error).__name__)
        raise ClaudeFailed(type(error).__name__) from error


async def _run(
    request: Request, context: ToolContext, usage: Usage, status: Callable[[str | None, str], None]
) -> Outcome:
    outcome = Outcome(
        messages=[
            {"role": "user", "content": request.text},
            {"role": "system", "content": request.now},
        ]
    )
    async with make_client() as client:
        for _ in range(MAX_ROUNDS):
            response = await _ask(client, request, outcome.messages, usage)
            outcome.messages.append({"role": "assistant", "content": _dump(response.content)})
            if response.stop_reason in ("end_turn", "stop_sequence"):
                outcome.text = filter_model_text(kb.plain_text(_text_of(response.content)))
                if not outcome.text:
                    raise ClaudeFailed("empty")
                return outcome
            # refusal, schema_enforcement_failed, max_tokens…: không chạy tool nào của phản hồi này.
            if response.stop_reason != "tool_use":
                logger.warning("Claude dừng vì %s", response.stop_reason)
                raise ClaudeFailed(str(response.stop_reason))
            results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                if tool := tools.TOOLS.get(block.name):
                    status(block.name, tool.status)
                arguments = block.input if isinstance(block.input, dict) else {}
                result = await run_in_threadpool(tools.run, context, block.name, arguments)
                if block.name == "flag_emergency" and result.ok:
                    outcome.emergency = str(result.data)
                    return outcome
                _collect(outcome, result)
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result.output, ensure_ascii=False, default=str),
                        "is_error": not result.ok,
                    }
                )
            if not results:
                raise ClaudeFailed("tool_use_without_tool")
            outcome.messages.append({"role": "user", "content": results})
    raise ClaudeFailed("too_many_rounds")


async def _ask(
    client: anthropic.AsyncAnthropic,
    request: Request,
    turn: list[dict[str, Any]],
    usage: Usage,
) -> Any:
    seen: Any = None
    try:
        async with client.messages.stream(
            model=request.model,
            max_tokens=MAX_TOKENS,
            system=request.system,
            messages=[*request.history, *turn],
            tools=tools.definitions(),
            output_config={"effort": request.effort},
            cache_control={"type": "ephemeral"},
        ) as stream:
            async for event in stream:
                if event.type == "message_start":
                    seen = event.message.usage
                elif event.type == "message_delta":
                    seen = _merge(seen, event.usage)
            return await stream.get_final_message()
    finally:
        # Chạy cả khi đứt mạng hoặc bị hủy: phần đã sinh vẫn bị tính tiền.
        if seen is not None:
            usage.input_tokens += seen.input_tokens or 0
            usage.output_tokens += seen.output_tokens or 0
            usage.cache_read_tokens += getattr(seen, "cache_read_input_tokens", None) or 0
            usage.cache_write_tokens += getattr(seen, "cache_creation_input_tokens", None) or 0


def _merge(start: Any, delta: Any) -> Any:
    """`message_delta` mang tổng token ra tích lũy; token vào lấy từ `message_start` nếu thiếu."""
    if start is None:
        return None
    return start.model_copy(update={"output_tokens": delta.output_tokens or start.output_tokens})


def _dump(content: list[Any]) -> list[dict[str, Any]]:
    """Khối nội dung đúng như máy chủ trả, kể cả khối thinking, để gửi lại không bị sửa."""
    return [block.model_dump(mode="json", by_alias=True, exclude_unset=True) for block in content]


def _text_of(content: list[Any]) -> str:
    return "\n".join(block.text for block in content if block.type == "text").strip()


def _collect(outcome: Outcome, result: tools.ToolResult) -> None:
    """Thẻ cùng loại thì giữ thẻ mới nhất: model hay tìm lại sau khi đổi điều kiện."""
    for card in result.cards:
        outcome.cards = [item for item in outcome.cards if item.type != card.type]
        outcome.cards.append(card)
    known = {(item.document_id, item.heading) for item in outcome.sources}
    outcome.sources += [
        item for item in result.sources if (item.document_id, item.heading) not in known
    ]
