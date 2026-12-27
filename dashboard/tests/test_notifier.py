"""Pranešimų siuntiklis: išsiųstų įspėjimų sąrašas išlieka skydelį paleidus iš naujo."""
from __future__ import annotations

import asyncio
import json
import logging
from types import SimpleNamespace

import httpx
import pytest

from app.services import notifier
from app.services.notifier import Notifier

ENABLED = dict(enabled=True, webhook_url="https://example.test/services/T000/SLAPTASRAKTAS",
               min_severity="medium")


def _alert(alert_id: str, severity: str = "high", host: str = "web-01") -> SimpleNamespace:
    return SimpleNamespace(id=alert_id, severity=severity, source_ip="", source_host=host,
                           title=f"Įvykis {alert_id}")


@pytest.fixture
def paths(tmp_path, monkeypatch):
    monkeypatch.setattr(notifier, "NOTIFY_CONFIG_PATH", str(tmp_path / "notify.json"))
    monkeypatch.setattr(notifier, "NOTIFY_STATE_PATH", str(tmp_path / "notify_seen.json"))
    return tmp_path


def _run(scenario, status: list[int] | None = None) -> list[str]:
    """Įvykdo scenarijų su netikru pokalbių kanalu ir grąžina jo gautus pranešimų tekstus.

    `status` — atsakymų kodai iš eilės (pasibaigus sąrašui kanalas atsako 200).
    """
    codes = list(status or [])
    delivered: list[str] = []

    def receive(request: httpx.Request) -> httpx.Response:
        code = codes.pop(0) if codes else 200
        if code == 200:
            delivered.append(json.loads(request.content)["text"])
        return httpx.Response(code)

    async def main() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(receive)) as http:
            await scenario(http)

    asyncio.run(main())
    return delivered


def test_first_start_does_not_send_existing_history(paths):
    async def scenario(http):
        sender = Notifier(http)
        sender.save_settings(ENABLED)
        history = [_alert("a"), _alert("b")]
        sender.resume(a.id for a in history)
        assert await sender.process_new(history) == 0

    assert _run(scenario) == []
    assert json.loads((paths / "notify_seen.json").read_text(encoding="utf-8")) == ["a", "b"]


def test_alert_created_while_dashboard_was_down_is_sent_after_restart(paths):
    async def scenario(http):
        first = Notifier(http)
        first.save_settings(ENABLED)
        first.resume(["a"])
        assert await first.process_new([_alert("a"), _alert("b")]) == 1

        restarted = Notifier(http)      # skydelis paleistas iš naujo
        history = [_alert("a"), _alert("b"), _alert("c", host="<!channel>")]   # „c“ sukurtas skydeliui neveikiant
        restarted.resume(a.id for a in history)
        assert await restarted.process_new(history) == 1
        assert await restarted.process_new(history) == 0

    delivered = _run(scenario)
    assert len(delivered) == 2
    assert "Įvykis b" in delivered[0] and "Įvykis c" in delivered[1]
    assert "&lt;!channel&gt;" in delivered[1]   # siuntėjo parinktas vardas netampa „Slack“ komanda


def test_alerts_seen_while_notifications_were_off_are_not_sent_later(paths):
    async def scenario(http):
        first = Notifier(http)
        first.resume([])
        assert await first.process_new([_alert("a")]) == 0     # pranešimai išjungti

        restarted = Notifier(http)
        restarted.save_settings(ENABLED)
        restarted.resume(["a"])
        assert await restarted.process_new([_alert("a")]) == 0
        assert await restarted.process_new([_alert("a"), _alert("b")]) == 1

        send = restarted.send_text

        async def send_and_switch_off(text, url):
            await send(text, url)
            restarted.save_settings({**ENABLED, "enabled": False})

        restarted.send_text = send_and_switch_off      # išjungiama siunčiant: likę nebesiunčiami
        assert await restarted.process_new([_alert("c"), _alert("d")]) == 1
        assert await restarted.process_new([_alert("c"), _alert("d")]) == 0

    delivered = _run(scenario)
    assert len(delivered) == 2 and "Įvykis b" in delivered[0] and "Įvykis c" in delivered[1]


@pytest.mark.parametrize("content", [b"{sugadinta \xff", b'{"a": 1}', b"[1, 2]"])
def test_unreadable_state_is_treated_as_first_start(paths, content):
    (paths / "notify_seen.json").write_bytes(content)

    async def scenario(http):
        sender = Notifier(http)
        sender.save_settings(ENABLED)
        sender.resume(["a"])
        assert await sender.process_new([_alert("a")]) == 0

    assert _run(scenario) == []
    assert json.loads((paths / "notify_seen.json").read_text(encoding="utf-8")) == ["a"]


def test_failed_delivery_is_retried_and_reported_once(paths):
    async def scenario(http):
        sender = Notifier(http)
        sender.save_settings(ENABLED)
        sender.resume([])
        history = [_alert("a"), _alert("b")]
        assert await sender.process_new(history) == 0      # kanalas atsako 500: nieko nepažymima
        assert json.loads((paths / "notify_seen.json").read_text(encoding="utf-8")) == []
        assert await sender.process_new(history) == 2
        assert await sender.process_new(history) == 0

    delivered = _run(scenario, status=[500])
    assert len(delivered) == 2


def test_rejected_message_does_not_block_newer_alerts(paths):
    # Kanalas pirmą pranešimą atmeta (HTTP 400): kartoti neverta, o naujesnis įspėjimas turi būti išsiųstas.
    async def scenario(http):
        sender = Notifier(http)
        sender.save_settings(ENABLED)
        sender.resume([])
        history = [_alert("a"), _alert("b")]
        assert await sender.process_new(history) == 1
        assert await sender.process_new(history) == 0

    delivered = _run(scenario, status=[400])
    assert len(delivered) == 1 and "Įvykis b" in delivered[0]
    assert json.loads((paths / "notify_seen.json").read_text(encoding="utf-8")) == ["a", "b"]


@pytest.mark.parametrize("code", [408, 429, 503])
def test_temporary_refusal_is_retried(paths, code):
    async def scenario(http):
        sender = Notifier(http)
        sender.save_settings(ENABLED)
        sender.resume([])
        assert await sender.process_new([_alert("a")]) == 0
        assert await sender.process_new([_alert("a")]) == 1

    assert len(_run(scenario, status=[code])) == 1


def test_outage_is_logged_once(paths, caplog):
    caplog.set_level(logging.INFO, logger="app.services.notifier")

    async def scenario(http):
        sender = Notifier(http)
        sender.save_settings(ENABLED)
        sender.resume([])
        for _ in range(3):
            assert await sender.process_new([_alert("a")]) == 0     # kanalas neatsako tris ciklus
        assert await sender.process_new([_alert("a")]) == 1

    _run(scenario, status=[500, 502, 503])
    warnings = [r for r in caplog.records if r.name == "app.services.notifier" and r.levelno == logging.WARNING]
    assert len(warnings) == 1, [r.getMessage() for r in warnings]
    assert "HTTP 500" in warnings[0].getMessage()
    assert "SLAPTASRAKTAS" not in caplog.text


def test_interrupted_batch_keeps_delivered_alerts(paths):
    # Skydelis stabdomas siunčiant: jau išsiųsti įspėjimai paleidus iš naujo nesiunčiami antrą kartą.
    delivered: list[str] = []

    def receive(request: httpx.Request) -> httpx.Response:
        if delivered:
            raise asyncio.CancelledError
        delivered.append(json.loads(request.content)["text"])
        return httpx.Response(200)

    async def interrupted() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(receive)) as http:
            sender = Notifier(http)
            sender.save_settings(ENABLED)
            sender.resume([])
            with pytest.raises(asyncio.CancelledError):
                await sender.process_new([_alert("a"), _alert("b")])

    asyncio.run(interrupted())
    assert len(delivered) == 1
    assert json.loads((paths / "notify_seen.json").read_text(encoding="utf-8")) == ["a"]


def test_invalid_saved_address_counts_as_notifications_off(paths):
    (paths / "notify.json").write_text(
        json.dumps({"enabled": True, "webhook_url": "ftp://example.test/x", "min_severity": "low"}), encoding="utf-8")

    async def scenario(http):
        sender = Notifier(http)
        sender.resume([])
        assert await sender.process_new([_alert("a")]) == 0

    assert _run(scenario) == []
    assert json.loads((paths / "notify_seen.json").read_text(encoding="utf-8")) == ["a"]


def test_low_severity_alert_is_skipped_and_remembered(paths):
    async def scenario(http):
        sender = Notifier(http)
        sender.save_settings({**ENABLED, "min_severity": "high"})
        sender.resume([])
        assert await sender.process_new([_alert("a", "medium"), _alert("b", "high")]) == 1

    delivered = _run(scenario)
    assert len(delivered) == 1 and "Įvykis b" in delivered[0]
    assert json.loads((paths / "notify_seen.json").read_text(encoding="utf-8")) == ["a", "b"]


def test_remembered_ids_are_bounded(paths, monkeypatch):
    monkeypatch.setattr(notifier, "MAX_SEEN_IDS", 3)

    async def scenario(http):
        sender = Notifier(http)
        sender.resume(["a", "b"])
        sender.prime(["c", "d", "b"])

    _run(scenario)
    assert json.loads((paths / "notify_seen.json").read_text(encoding="utf-8")) == ["b", "c", "d"]


def test_window_fits_into_remembered_ids():
    # Jei langas būtų didesnis už atmintį, užmiršti dar matomi įspėjimai būtų siunčiami iš naujo.
    assert notifier.MAX_SEEN_IDS >= notifier.RECENT_ALERTS


def test_channel_address_is_not_logged(paths, caplog):
    import app.main  # noqa: F401 — žurnalų lygiai nustatomi įkeliant programą

    caplog.set_level(logging.INFO)

    async def scenario(http):
        sender = Notifier(http)
        sender.save_settings(ENABLED)
        sender.resume([])
        await sender.send_text("bandymas", ENABLED["webhook_url"])
        assert await sender.process_new([_alert("a")]) == 0    # kanalas atsako 500

    _run(scenario, status=[200, 500])
    assert "SLAPTASRAKTAS" not in caplog.text


def test_loop_sends_alert_created_between_two_runs(paths, monkeypatch):
    import app.main as main

    monkeypatch.setattr(main, "NOTIFY_INTERVAL", 0)
    history = [_alert("a")]
    reader = SimpleNamespace(read_recent=lambda limit: list(reversed(history)))    # naujausi pirmi
    state = paths / "notify_seen.json"
    delivered: list[str] = []

    def receive(request: httpx.Request) -> httpx.Response:
        delivered.append(json.loads(request.content)["text"])
        return httpx.Response(200)

    async def run_until(done) -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(receive)) as http:
            sender = Notifier(http)
            sender.save_settings(ENABLED)
            task = asyncio.create_task(main._notifier_loop(sender, reader))
            try:
                for _ in range(500):
                    await asyncio.sleep(0.01)
                    if done():
                        return
                raise AssertionError("ciklas nepasiekė laukiamos būsenos")
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    asyncio.run(run_until(state.exists))                 # pirmas paleidimas: istorija nesiunčiama
    assert delivered == []
    history.append(_alert("b"))                          # sukurta skydeliui neveikiant
    asyncio.run(run_until(lambda: len(delivered) == 1))
    assert "Įvykis b" in delivered[0]


def test_loop_survives_a_failed_first_read(paths, monkeypatch):
    import app.main as main

    monkeypatch.setattr(main, "NOTIFY_INTERVAL", 0)
    calls: list[int] = []

    def read_recent(limit: int) -> list:
        calls.append(limit)
        if len(calls) == 1:
            raise RuntimeError("istorijos failas neperskaitytas")
        return [_alert("a")]

    reader = SimpleNamespace(read_recent=read_recent)
    state = paths / "notify_seen.json"
    delivered: list[str] = []

    def receive(request: httpx.Request) -> httpx.Response:
        delivered.append(json.loads(request.content)["text"])
        return httpx.Response(200)

    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(receive)) as http:
            sender = Notifier(http)
            sender.save_settings(ENABLED)
            task = asyncio.create_task(main._notifier_loop(sender, reader))
            try:
                for _ in range(500):
                    await asyncio.sleep(0.01)
                    if state.exists():
                        return
                raise AssertionError("ciklas sustojo po pirmos klaidos")
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    asyncio.run(run())
    assert delivered == []                               # pirmas paleidimas: istorija nesiunčiama
    assert json.loads(state.read_text(encoding="utf-8")) == ["a"]
