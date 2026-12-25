"""Finding out about new versions (docs/42). The answers are made up: nothing goes online."""

import re
from datetime import timedelta
from pathlib import Path

import pytest

from helpers import TODAY
from wildlife import __version__
from wildlife.context import AppContext
from wildlife.domain.errors import OnlineServiceError
from wildlife.services import online, updates
from wildlife.services.updates import NEWEST, UpdateCheck, named_version, parse, whats_new_url

SHA = "67d9550c28cc90e00d2c64bf6e6cec95aa7c146c38dc7bcd29e2d0d339c457a1"


def answer(version: str) -> bytes:
    return f"{SHA}  Thicket-Setup-{version}.exe\n{SHA}  Thicket-Setup.exe\n".encode()


class Internet:
    """Answers with `reply` (raises it, if it's an error) and counts the requests."""

    def __init__(self, reply) -> None:
        self.reply, self.asked = reply, []

    def __call__(self, url: str) -> bytes:
        self.asked.append(url)
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


@pytest.fixture
def net(ctx, monkeypatch):
    monkeypatch.setattr(updates, "__version__", "1.20.1")
    ctx.updates._fetch = net = Internet(answer("1.21.0"))
    return net


# ---- reading the answer --------------------------------------------------------------
def test_the_version_comes_from_the_installers_name():
    assert named_version(answer("1.20.1")) == "1.20.1"
    assert named_version(answer("1.20.1").replace(b"\n", b"\r\n")) == "1.20.1"


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"<!DOCTYPE html><title>Sign in to the hotel's Wi-Fi</title>",
        b"\xff\xfe\x00\x01",
        f"{SHA}  Thicket-Setup.exe\n".encode(),  # no version
        f"{SHA}  Thicket-Setup-1.21.exe\n".encode(),
        f"{SHA}  Thicket-Setup-1.21.0.exe.zip\n".encode(),
        f"{SHA}  Thicket-Setup-1.21.0<b>.exe\n".encode(),
        f"{SHA}  Thicket-Setup-1.21.99999.exe\n".encode(),
        f"{SHA}  Thicket-Setup-1.٢١.0.exe\n".encode(),  # another script's digits
        b"abc  Thicket-Setup-1.21.0.exe\n",  # no checksum
        answer("1.21.0") + answer("1.22.0"),  # two versions
    ],
)
def test_an_odd_answer_is_refused(data):
    with pytest.raises(OnlineServiceError):
        named_version(data)


def test_versions_are_numbers_not_text():
    assert parse("1.9.0") < parse("1.20.1") < parse("1.21.0") < parse("2.0.0")
    for odd in ("1.21", "v1.21.0", "1.21.0 ", "", None, 121, "1.٢١.0"):
        assert parse(odd) is None
    assert parse(__version__)  # this version's own number can be compared


def test_the_link_goes_to_that_version_on_the_website():
    site = "https://nevermore1983.github.io/Thicket/changelog.html"
    assert whats_new_url("1.21.0") == site + "#v1-21-0"
    assert whats_new_url("javascript:x") == site


def test_the_release_names_the_installer_the_way_this_reads_it():
    """release.yml writes SHA256SUMS.txt; if its layout changes, nobody hears of updates."""
    release = Path(__file__).parents[2] / ".github/workflows/release.yml"
    text = release.read_text(encoding="utf-8")
    name = re.search(r'\$name = "(.+)"', text)[1]
    assert name == "Thicket-Setup-$env:VERSION.exe"
    written = re.search(r'"SHA256SUMS\.txt"\), "(.+?)"\)', text)[1]
    written = written.replace("$name", name).replace("$env:VERSION", "1.21.0")
    written = written.replace("$sha", SHA).replace("`n", "\n")
    assert written.encode() == answer("1.21.0")
    assert "gh release create $env:TAG $setup $stable SHA256SUMS.txt" in text


# ---- checking ------------------------------------------------------------------------
@pytest.mark.parametrize(
    "newest, told",
    [("1.21.0", "1.21.0"), ("1.20.2", "1.20.2"), ("1.20.1", None), ("1.9.0", None)],
)
def test_only_a_newer_version_is_news(ctx, net, newest, told):
    net.reply = answer(newest)
    ctx.settings.update(tell_of_updates=True)
    assert ctx.updates.check() == told
    assert ctx.updates.newer() == ctx.updates.notice() == told
    assert net.asked == [NEWEST]


def test_its_off_until_you_turn_it_on(ctx, net):
    assert not ctx.settings.current.tell_of_updates
    ctx.updates.check_if_due()
    assert net.asked == []
    ctx.settings.update(tell_of_updates=True)
    ctx.updates.check_if_due()
    assert net.asked == [NEWEST] and ctx.updates.notice() == "1.21.0"


def test_nothing_goes_online_with_online_features_off(ctx, net):
    ctx.settings.update(tell_of_updates=True)
    ctx.updates.check()
    net.asked.clear()
    ctx.set_today(TODAY + timedelta(days=1))
    assert ctx.updates.notice() and ctx.updates.is_due()
    ctx.settings.update(allow_online=False)
    assert ctx.updates.notice() is None and not ctx.updates.is_due()
    ctx.updates.check_if_due()
    with pytest.raises(OnlineServiceError, match="Allow online features"):
        ctx.updates.check()
    assert net.asked == []


def test_one_check_a_day(ctx, net, paths):
    ctx.settings.update(tell_of_updates=True)
    for _ in range(3):
        ctx.updates.check_if_due()
    assert len(net.asked) == 1
    again = UpdateCheck(ctx.db, ctx.events, ctx.settings, net)  # Thicket started again
    again._today = lambda: TODAY
    again.check_if_due()
    assert len(net.asked) == 1 and again.notice() == "1.21.0"  # remembered
    for day in (TODAY + timedelta(days=1), TODAY + timedelta(days=900), TODAY):
        again._today = lambda day=day: day  # tomorrow; a wrong clock; put right again
        again.check_if_due()
    assert len(net.asked) == 4


def test_a_failed_check_is_quiet_and_tried_again(ctx, net, caplog):
    caplog.set_level("INFO")
    ctx.settings.update(tell_of_updates=True)
    net.reply = OnlineServiceError("Couldn't connect.", detail="no internet")
    ctx.updates.check_if_due()
    assert "no internet" in caplog.text and "Traceback" not in caplog.text
    assert ctx.updates.is_due() and ctx.updates.notice() is None
    net.reply = answer("1.21.0")
    ctx.updates.check_if_due()
    assert ctx.updates.notice() == "1.21.0"
    net.reply = b"nonsense"  # a later bad answer doesn't lose what's known
    with pytest.raises(OnlineServiceError):
        ctx.updates.check()
    assert ctx.updates.notice() == "1.21.0"


def test_the_notice_goes_once_you_upgrade_or_turn_it_off(ctx, net, monkeypatch):
    ctx.settings.update(tell_of_updates=True)
    ctx.updates.check()
    ctx.settings.update(tell_of_updates=False)
    assert ctx.updates.notice() is None and ctx.updates.newer() == "1.21.0"
    ctx.settings.update(tell_of_updates=True)
    monkeypatch.setattr(updates, "__version__", "1.21.0")
    assert ctx.updates.notice() is None


def test_a_check_causes_no_backup_and_announces_only_news(ctx, net):
    heard = []
    ctx.events.subscribe(lambda e: heard.append(e.topic))
    before = ctx.backup.needed_on_exit()
    ctx.updates.check()
    ctx.updates.check()
    assert heard == ["updates"]  # not "settings", which redraws every page
    assert ctx.backup.needed_on_exit() == before


def test_a_damaged_record_of_the_last_check_is_ignored(ctx, net, paths):
    from wildlife.data.repositories import settings as repo

    with ctx.db.transaction() as conn:
        repo.save(conn, updates.CHECKED, 7)
        repo.save(conn, updates.FOUND, ["9.9.9"])
    ctx.close()
    again = AppContext.open(paths)
    try:
        again.settings.update(tell_of_updates=True)
        assert again.updates.notice() is None and again.updates.is_due()
    finally:
        again.close()


def test_it_asks_an_address_thicket_may_use_and_gives_up_soon(ctx):
    assert online.is_allowed(NEWEST)
    real = UpdateCheck(ctx.db, ctx.events, ctx.settings)._fetch
    assert real.func is online.fetch
    assert real.keywords == {"timeout": 10.0, "max_bytes": 10_000}
