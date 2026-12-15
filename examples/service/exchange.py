from dataclasses import dataclass

from chorus import Message, ask, receive, spawn, tell
from chorus.actor.system import ActorSystem


@dataclass
class Echo(Message):
    text: str


@dataclass
class Echoed(Message):
    text: str


@dataclass
class Stop(Message):
    pass


def echo() -> None:
    while True:
        match receive():
            case Echo() as request:
                response = Echoed(request.text)
                request.reply(response)
            case Stop():
                return


def main() -> None:
    echo_id = spawn(echo)
    try:
        response = ask(echo_id, Echo("hello"), timeout=2)
        assert isinstance(response, Echoed), "Echo should return an Echoed."
        print(f"received: {response.text}")
    finally:
        tell(echo_id, Stop())


if __name__ == "__main__":
    with ActorSystem():
        main()
