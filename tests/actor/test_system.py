import pytest

from chorus import ActorID, ActorNotFoundError, ActorSystem


def test_system_constructor() -> None:
    system = ActorSystem()

    assert next(system.next_id) == 0, "Actor ids should start at 0."
    assert len(system.actors) == 0, "There should be no actors on setup."


def test_get_actor_record() -> None:
    system = ActorSystem()

    # if the actor is not there, this should raise an exception
    with pytest.raises(ActorNotFoundError):
        system.get_actor_record(ActorID(0))

    # now let us test assing an actor
    actor_id = system._next_actor().actor_id  # pyright: ignore[reportPrivateUsage]
    record = system.get_actor_record(actor_id)

    assert record.actor_id.identifier == 0, "Actor ids should start at 0."
    assert len(system.actors) == 1, "There should be one actor."


def test_start_and_shutdown() -> None:
    def actor() -> None:
        while True:
            pass

    system = ActorSystem()
    actor_one = system.start(actor)
    actor_two = system.start(actor)

    assert actor_one.identifier == 0, "Actor ids should start at 0."
    assert actor_two.identifier == 1, "Actor ids should incroment from 0."

    system.shutdown()

    assert len(system.actors) == 0, "Actors should be removed after shutdown."
