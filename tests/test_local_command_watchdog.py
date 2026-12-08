"""Tests for the local client's dead-connection check and command resend."""

from __future__ import annotations

import asyncio

import pytest

from conftest import local_client as lc

AGENT = "/me/agt/HUB1/me"


class FakeTransport:
    def __init__(self) -> None:
        self.aborted = False

    def abort(self) -> None:
        self.aborted = True


class FakeWriter:
    """Records packets; optionally answers them like a live hub."""

    def __init__(self, client: lc.LocalLifeSmartClient, *, answers: set[str]) -> None:
        self.client = client
        self.answers = answers  # "probe" and/or "command"
        self.sent: list[bytes] = []
        self.transport = FakeTransport()

    def write(self, packet: bytes) -> None:
        self.sent.append(packet)
        kind = "probe" if packet == self.client._probe_packet() else "command"
        if kind in self.answers and not self.transport.aborted:
            # The listener would read the hub's reply frame.
            asyncio.get_running_loop().call_soon(self._receive)

    def _receive(self) -> None:
        self.client._rx_count += 1

    async def drain(self) -> None:
        return None

    def close(self) -> None:
        pass

    async def wait_closed(self) -> None:
        return None

    def get_extra_info(self, _name: str):
        return None


@pytest.fixture(autouse=True)
def fast_timers(monkeypatch):
    monkeypatch.setattr(lc, "COMMAND_REPLY_TIMEOUT", 0.02)
    monkeypatch.setattr(lc, "COMMAND_RESEND_WAIT", 0.5)
    monkeypatch.setattr(lc, "COMMAND_POLL_INTERVAL", 0.005)


def make_client(*, answers: set[str]) -> tuple[lc.LocalLifeSmartClient, FakeWriter]:
    client = lc.LocalLifeSmartClient("192.0.2.1", 8888, "pw")
    client._agent_node = AGENT
    writer = FakeWriter(client, answers=answers)
    client._writer = client._session_writer = writer
    client._listener_task = object()  # The push listener is running.
    return client, writer


def control(me: str, idx: str, val: int) -> bytes:
    return lc.build_control_packet(AGENT, me, idx, val, 0x81 if val else 0x80)


async def turn(client, me: str, idx: str, on: bool) -> None:
    await client.send_epset_async("0x81" if on else "0x80", int(on), idx, "HUB1", me)


async def finish(client) -> None:
    await asyncio.wait_for(client._command_watchdog, 2)


def reconnect_when_aborted(client, old: FakeWriter, new: FakeWriter) -> asyncio.Task:
    """Act like the listener: notice the abort, log in again on a new socket."""

    async def run() -> None:
        while not old.transport.aborted:
            await asyncio.sleep(0.001)
        client._writer = None
        client._session_writer = None
        await asyncio.sleep(0.01)
        client._writer = new
        await asyncio.sleep(0.01)  # Login and device query.
        client._session_writer = new

    return asyncio.create_task(run())


async def test_answered_command_needs_no_probe():
    client, writer = make_client(answers={"command", "probe"})
    await turn(client, "SW1", "P1", True)
    await finish(client)
    assert writer.sent == [control("SW1", "P1", 1)]
    assert not writer.transport.aborted
    assert not client._pending_commands


async def test_command_that_changes_nothing_keeps_a_healthy_session():
    # No state push for a no-op command, but the hub answers the probe.
    client, writer = make_client(answers={"probe"})
    await turn(client, "VALVE", "P2", True)
    await finish(client)
    assert writer.sent == [control("VALVE", "P2", 1), client._probe_packet()]
    assert not writer.transport.aborted
    assert not client._pending_commands


async def test_dead_session_reconnects_and_resends_once():
    client, dead = make_client(answers=set())
    live = FakeWriter(client, answers={"command", "probe"})
    reconnect = reconnect_when_aborted(client, dead, live)
    await turn(client, "BOILER", "P3", True)
    await finish(client)
    await reconnect
    assert dead.transport.aborted
    assert live.sent == [control("BOILER", "P3", 1)]
    assert not client._pending_commands


async def test_only_latest_command_per_channel_is_resent():
    client, dead = make_client(answers=set())
    live = FakeWriter(client, answers={"command", "probe"})
    reconnect = reconnect_when_aborted(client, dead, live)
    await turn(client, "VALVE", "P2", True)
    await turn(client, "VALVE", "P2", False)
    await finish(client)
    await reconnect
    assert live.sent == [control("VALVE", "P2", 0)]


async def test_resends_keep_the_order_commands_were_sent_in():
    client, dead = make_client(answers=set())
    live = FakeWriter(client, answers={"command", "probe"})
    reconnect = reconnect_when_aborted(client, dead, live)
    await turn(client, "VALVE", "P2", True)
    await turn(client, "BOILER", "P3", True)
    await turn(client, "VALVE", "P2", False)  # Now the newest command.
    await finish(client)
    await reconnect
    assert live.sent == [control("BOILER", "P3", 1), control("VALVE", "P2", 0)]


async def test_resent_command_is_not_resent_again():
    client, dead = make_client(answers=set())
    still_dead = FakeWriter(client, answers=set())
    live = FakeWriter(client, answers={"command", "probe"})
    first = reconnect_when_aborted(client, dead, still_dead)
    second = reconnect_when_aborted(client, still_dead, live)
    await turn(client, "SW1", "P1", True)
    await finish(client)
    await first
    await second
    assert still_dead.sent[0] == control("SW1", "P1", 1)
    assert live.sent == []
    assert not client._pending_commands


async def test_command_dropped_when_hub_never_comes_back():
    client, dead = make_client(answers=set())
    await turn(client, "SW1", "P1", True)
    await finish(client)
    assert dead.transport.aborted
    assert not client._pending_commands


async def test_close_cancels_the_watchdog():
    client, writer = make_client(answers=set())
    await turn(client, "SW1", "P1", True)
    watchdog = client._command_watchdog
    client._listener_task = None
    await client.async_close()
    assert watchdog.cancelled()
    assert not client._pending_commands
