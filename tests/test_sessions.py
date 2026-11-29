import time
import pytest

from server.session_manager import Sessions


def test_reconnect_and_slot_limit():
    sessions = Sessions(1, 0.1)
    ws = object()
    current, created = sessions.attach('a', None, ws)
    assert created and current.slot == 0
    with pytest.raises(ValueError):
        sessions.attach('b', None, object())
    sessions.detach(current)
    restored, created = sessions.attach('a', current.token, object())
    assert restored is current and not created
    sessions.detach(current)
    current.expires_at = time.monotonic() - 1
    assert sessions.expired() == [current]
    replacement, _ = sessions.attach('b', None, object())
    assert replacement.slot == 0
