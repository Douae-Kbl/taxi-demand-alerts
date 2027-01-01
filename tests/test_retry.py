import pytest
from cassandra.cluster import NoHostAvailable

from sink import retry


def test_tries_again_until_it_works():
    results = [NoHostAvailable("down", {}), NoHostAvailable("down", {}), "saved"]

    def action():
        result = results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    assert retry(action, for_seconds=5, wait=0.01) == "saved"


def test_gives_up_with_the_error():
    def action():
        raise NoHostAvailable("down", {})

    with pytest.raises(NoHostAvailable):
        retry(action, for_seconds=0.05, wait=0.01)


def test_other_errors_are_not_retried():
    calls = []

    def action():
        calls.append(1)
        raise ValueError("a bug, not an outage")

    with pytest.raises(ValueError):
        retry(action, for_seconds=5, wait=0.01)
    assert len(calls) == 1
