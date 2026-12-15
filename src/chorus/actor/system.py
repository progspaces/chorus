import ctypes
import itertools
import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from types import TracebackType
from typing import Self

from .mailbox import Mailbox, MailboxClosedError

logger = logging.getLogger(__name__)

# An actor function is a function that can have any args and returns None.
# Its args can be anything, and we specify this using the ParamSpec P.
# This allows type-checkers to verify that we give it the inputs it expects.
type ActorFunction[**P] = Callable[P, None]


@dataclass(frozen=True)
class ActorID:
    """Identifies an actor in the system.

    Equivalent to an Erlang PID.

    If we move to a distributed system, this can be extended to a more
    complex address. Also we could us it as an adapter to fake method style
    sends. E.g. my_actor.send(()) rather then send(my_actor, ()).
    """

    identifier: int

    def __str__(self) -> str:
        return str(self.identifier)


class ActorNotFoundError(LookupError):
    def __init__(self, actor_id: ActorID) -> None:
        self.actor_id = actor_id
        super().__init__(f"Actor {actor_id} not found")


class ActorTerminationError(Exception):
    def __init__(self) -> None:
        super().__init__("Actor terminated.")


@dataclass
class ActorRecord:
    """Holds all the information about a specific actor.

    For convenience there is also a reference to the ActorSystem that is
    running the actor.
    """

    actor_id: ActorID
    system: "ActorSystem"
    mailbox: Mailbox = field(default_factory=Mailbox)
    thread_id: int | None = None
    thread: threading.Thread | None = None


class ThreadContext(threading.local):
    """Container for thread-local data including the current thread's actor.

    The threading.local class can be instantiated to produce an object that
    stores any data we want, but in such a way that when we access it the only
    data returned is what was stored by this thread.

    This subclass has the same behaviour, only asserting that certain members
    have particular types, as shown.
    """

    actor: ActorRecord


# Single instance of this class, imported by other modules
thread_context = ThreadContext()


def set_local_actor(actor: ActorRecord) -> None:
    """Set the actor for this thread.

    Useful when setting the actor for the main thread.

    Args:
        actor: The actor to use for this thread.
    """
    thread_context.actor = actor
    actor.thread_id = threading.get_ident()


class ActorSystem:
    """A container for the actors."""

    def __init__(self) -> None:
        self.next_id = itertools.count(0)
        self.actors: dict[ActorID, ActorRecord] = {}

    def _next_actor(self) -> ActorRecord:
        """Creates and returns a new actor with an unused ActorID.

        Returns:
            ActorRecord: _description_
        """
        actor_id = ActorID(next(self.next_id))
        actor = ActorRecord(actor_id=actor_id, system=self)
        self.actors[actor_id] = actor
        return actor

    def get_actor_record(self, actor_id: ActorID) -> ActorRecord:
        if actor_id not in self.actors:
            raise ActorNotFoundError(actor_id)
        return self.actors[actor_id]

    def start[**P](
        self, target: ActorFunction[P], *args: P.args, **kwargs: P.kwargs
    ) -> ActorID:
        """Creates a new actor in the system based on the function.

        Args:
            target: The function to run as the actor.
            args: Positional arguments to be passed to target function.
            kwargs: Keyword arguments to be passed to target function.

        Returns:
            The actor id object, used to send messages to the actor.
        """
        actor = self._next_actor()

        def run_actor() -> None:

            set_local_actor(actor)
            try:
                target(*args, **kwargs)
            except (ActorTerminationError, MailboxClosedError):
                logger.info(f"Actor {actor.actor_id} terminated successfully.")
            finally:
                del thread_context.actor
                del self.actors[actor.actor_id]

        # initialise the thread to target the run_actor function
        thread = threading.Thread(target=run_actor)
        actor.thread = thread

        try:
            # start the thread
            thread.start()
        except Exception:
            # if it fails remove it for the actors list
            del self.actors[actor.actor_id]
            raise
        return actor.actor_id

    def __str__(self) -> str:
        lines = [
            "Actor ID, Thread Id",
            "-------------------",
        ]
        for actor_id, record in self.actors.items():
            lines.append(
                f"{actor_id} {record.thread_id} {len(record.mailbox.messages)}"
            )
        return "\n".join(lines)

    def terminate(self, actor_id: ActorID) -> None:
        actor = self.get_actor_record(actor_id)

        # close the mailbox (this unblocks any recieves)
        actor.mailbox.close()

        if actor.thread_id is None:
            # thread has not started, so no action needed
            return

        thread_id = ctypes.c_long(actor.thread_id)
        exec_type = ctypes.py_object(ActorTerminationError)

        res = ctypes.pythonapi.PyThreadState_SetAsyncExc(thread_id, exec_type)

        if res == 0:
            raise ValueError("Invalid thread id.")
        if res != 1:
            ctypes.pythonapi.PyThreadState_SetAsyncExc(thread_id, None)
            raise SystemError("PyThreadState_SetAsyncExc failed")

    def shutdown(self) -> None:
        """Request termination of all owned actors and wait for them."""
        current = threading.current_thread()

        actors = [
            actor
            for actor in self.actors.copy().values()
            if actor.thread is not None and actor.thread is not current
        ]

        for actor in actors:
            try:  # noqa: SIM105
                self.terminate(actor.actor_id)
            except ActorNotFoundError:
                pass  # already finished.

        for actor in actors:
            if actor.thread is not None:
                actor.thread.join()

    def __enter__(self) -> Self:
        # TODO: make sure that we are not inside another context
        actor = self._next_actor()
        thread_context.actor = actor
        actor.thread_id = threading.get_ident()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        exc_traceback: TracebackType | None,
    ) -> None:
        del self.actors[thread_context.actor.actor_id]
        del thread_context.actor
