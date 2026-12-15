from typing import Any

from chorus import ActorSystem, Kill, spawn_service, tell


class EchoHandler:
    def echo(self, message: Any) -> Any:
        return message


def main() -> None:
    (proxy,) = spawn_service(EchoHandler())
    try:
        result = proxy.ask.echo("hello")
        print(result)  # 'hello'
    finally:
        tell(proxy.id, Kill())


if __name__ == "__main__":
    with ActorSystem():
        main()
