import itertools
from dataclasses import dataclass, field
from typing import Any

from chorus.actor.api import me, receive, send
from chorus.actor.system import ActorID

next_exchange_id = itertools.count(1)


@dataclass
class Message:
    sender: ActorID = field(init=False)


@dataclass
class ExchangeMessage(Message):
    exchange_id: int | None = field(default=None, init=False)

    def reply(self, message: "ExchangeMessage") -> None:
        message.exchange_id = self.exchange_id
        tell(self.sender, message)


def make_exchange_id() -> int:
    return next(next_exchange_id)


def tell(actor_id: ActorID, message: Message) -> None:
    message.sender = me()
    send(actor_id, message)


def ask(
    actor_id: ActorID, request: ExchangeMessage, timeout: float | None = None
) -> ExchangeMessage:
    request.sender = me()
    request.exchange_id = make_exchange_id()
    send(actor_id, request)

    def match_id(msg: Any) -> bool:
        return (
            isinstance(msg, ExchangeMessage) and msg.exchange_id == request.exchange_id
        )

    response: ExchangeMessage = receive(match_id, timeout=timeout)
    return response
