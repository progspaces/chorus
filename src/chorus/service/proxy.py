from typing import Any

from chorus.actor.system import ActorID

from .exchange import ask, tell
from .messages import Call, Error, Kill, Success


class Teller:
    def __init__(self, handler_id: int, target_id: ActorID):
        self.handler_id = handler_id
        self.target_id = target_id

    def __getattr__(self, name: str) -> Any:
        def missing(*args: Any, **kwargs: Any) -> Any:
            message = Call(
                name=name,
                args=args,
                kwargs=kwargs,
                handler_id=self.handler_id,
                should_reply=False,
            )
            tell(self.target_id, message)

        return missing


class Asker:
    def __init__(self, handler_id: int, target_id: ActorID):
        self.handler_id = handler_id
        self.target_id = target_id

    def __getattr__(self, name: str) -> Any:
        def missing(*args: Any, **kwargs: Any) -> Any:
            request = Call(
                name=name,
                args=args,
                kwargs=kwargs,
                handler_id=self.handler_id,
                should_reply=True,
            )
            response = ask(self.target_id, request)
            match response:
                case Success(result):
                    return result
                case Error(reason):
                    raise reason
                case _:
                    raise TypeError(f"Unexpected call response: {response!r}")

        return missing


class Proxy:
    def __init__(self, handler_id: int, actor_id: ActorID):
        self.handler_id = handler_id
        self.actor_id = actor_id
        self.teller = Teller(handler_id, actor_id)
        self.asker = Asker(handler_id, actor_id)
        # TODO: pass the timeout in here

    @property
    def tell(self) -> Teller:
        return self.teller

    @property
    def ask(self) -> Asker:
        return self.asker

    def kill(self) -> None:
        tell(self.actor_id, Kill())
