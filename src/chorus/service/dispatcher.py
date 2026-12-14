import logging
from typing import Any

from chorus.actor import receive
from chorus.actor.api import spawn
from chorus.actor.system import ActorID
from chorus.service.messages import Call, Error, Kill, Success
from chorus.service.proxy import Proxy

logger = logging.getLogger(__name__)


class Dispatcher:
    def __init__(self, handlers: list[object]) -> None:
        self.handlers = dict(enumerate(handlers))

    def _dispatch(self, msg: Call) -> Any:
        handler = self.handlers[msg.handler_id]
        method = getattr(handler, msg.name)
        return method(*msg.args, **msg.kwargs)

    def _handle_call(self, call: Call) -> None:
        try:
            result = self._dispatch(call)
        except Exception as reason:
            if call.expects_reply:
                call.reply(Error(reason))
            else:
                logger.exception(f"Failed to handle {call.name}")
        else:
            if call.expects_reply:
                call.reply(Success(result))

    def _process_mailbox(self, block: bool = False) -> bool:
        while True:
            match receive(block=block):
                case Call() as message:
                    self._handle_call(message)
                case Kill():
                    return False
                case None:
                    return True
                case _ as message:
                    logger.info(f"Cannot route unknowns message: {message}")

    def loop(self) -> None:
        self._process_mailbox(block=True)

    def process_pending(self) -> bool:
        return self._process_mailbox(block=False)


def make_proxies(actor_id: ActorID, handlers: dict[int, object]) -> tuple[Proxy, ...]:
    proxies = [Proxy(handler_id, actor_id) for handler_id in handlers]
    return tuple(proxies)


def spawn_service(*handlers: object) -> Proxy | tuple[Proxy, ...]:
    if len(handlers) == 0:
        raise ValueError("A service number have > 0 handlers.")

    dispatcher = Dispatcher(list(handlers))

    def actor_func() -> None:
        dispatcher.loop()

    actor_id = spawn(actor_func)
    proxies = make_proxies(actor_id, dispatcher.handlers)
    return tuple(proxies) if len(proxies) > 1 else proxies[0]
