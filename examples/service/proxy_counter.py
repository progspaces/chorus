from dataclasses import dataclass

from chorus import ActorSystem, Kill, spawn_service, tell


@dataclass
class Counter:
    n: int

    def increment(self) -> None:
        self.n = self.n + 1

    def get(self) -> int:
        return self.n


def main() -> None:
    # spawn the counter actor
    (counter,) = spawn_service(Counter(n=0))

    try:
        # increment the counter 3 times
        counter.tell.increment()
        counter.tell.increment()
        counter.tell.increment()

        # get the count
        count = counter.ask.get()
        print(count)
    finally:
        tell(counter.id, Kill())


if __name__ == "__main__":
    with ActorSystem():
        main()
