import itertools
import logging
from copy import copy
from dataclasses import dataclass, field
from typing import Any

from chorus.actor import ActorID, ActorNotFoundError, me, receive, send

logger = logging.getLogger(__name__)

next_exchange_id = itertools.count(1)


@dataclass
class Message:
    sender: ActorID = field(init=False)
    expects_reply: bool = field(default=False, init=False)
    exchange_id: int | None = field(default=None, init=False)

    def reply(self, message: "Message") -> bool:
        if not self.expects_reply or self.exchange_id is None:
            logger.error(
                (
                    f"Actor: {me()} cannot reply when self.expects_reply or",
                    "self.exchange_id missing.",
                )
            )
            return False

        message = copy(message)
        message.sender = me()
        message.expects_reply = False
        message.exchange_id = self.exchange_id
        return send(self.sender, message)


def new_exchange_id() -> int:
    return next(next_exchange_id)


def tell(actor_id: ActorID, message: Message) -> bool:
    message = copy(message)
    message.sender = me()
    message.expects_reply = False
    message.exchange_id = None
    return send(actor_id, message)


def ask(actor_id: ActorID, request: Message, timeout: float | None = None) -> Message:
    request = copy(request)
    request.sender = me()
    request.expects_reply = True
    request.exchange_id = new_exchange_id()

    if not send(actor_id, request):
        raise ActorNotFoundError(actor_id)

    def match_id(msg: Any) -> bool:
        return (
            isinstance(msg, Message)
            and msg.exchange_id == request.exchange_id
            and not msg.expects_reply
        )

    response: Message = receive(match_id, timeout=timeout)
    return response
