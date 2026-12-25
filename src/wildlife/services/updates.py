"""Is there a newer version of Thicket? (docs/42-new-version-notice-plan.md)

Every release on GitHub has a small file, SHA256SUMS.txt, naming its installer
("Thicket-Setup-1.20.1.exe"), and one address that always leads to the newest release's
copy. Thicket reads the version number from it and nothing else. It never downloads or
runs an installer: the notice opens the website.

Automatic checks happen only if you ask for them in Settings, and at most once a day.
The day of the last check and the newest version found are kept in the settings table,
but announced as "updates", not "settings", which would redraw every page.
"""

from __future__ import annotations

import logging
import re
import threading
from datetime import date
from functools import partial

from wildlife import __version__
from wildlife.data.db import Database
from wildlife.data.repositories import settings as repo
from wildlife.domain.errors import OnlineServiceError
from wildlife.services import online
from wildlife.services.events import EventHub
from wildlife.services.settings import SettingsService

log = logging.getLogger(__name__)

NEWEST = "https://github.com/nevermore1983/Thicket/releases/latest/download/SHA256SUMS.txt"
CHANGELOG = "https://nevermore1983.github.io/Thicket/changelog.html"
CHECKED, FOUND = "update_checked", "update_found"  # keys in the settings table

# [0-9], not \d, which also matches the digits of other scripts
_VERSION = re.compile(r"([0-9]{1,4})\.([0-9]{1,4})\.([0-9]{1,4})")
_INSTALLER = re.compile(rf"[0-9a-f]{{64}}  Thicket-Setup-({_VERSION.pattern})\.exe")

_fetch = partial(online.fetch, timeout=10.0, max_bytes=10_000)  # the file is 175 bytes

Version = tuple[int, int, int]  # compared as numbers: as text, 1.9.0 would beat 1.20.1


def parse(text: object) -> Version | None:
    """(1, 20, 1) for "1.20.1"; None for anything else."""
    found = _VERSION.fullmatch(text) if isinstance(text, str) else None
    return tuple(int(n) for n in found.groups()) if found else None


def named_version(data: bytes) -> str:
    """The version of the installer that a release's SHA256SUMS.txt names."""
    lines = data.decode("ascii", errors="replace").splitlines()
    names = {m[1] for line in lines if (m := _INSTALLER.fullmatch(line.rstrip()))}
    if len(names) != 1:
        raise OnlineServiceError(
            "GitHub's answer wasn't the one Thicket expected. Try again later.",
            detail=f"no single installer named in {data[:200]!r}",
        )
    return names.pop()


def whats_new_url(version: str) -> str:
    """The website's changelog, at `version`."""
    numbers = parse(version)
    return CHANGELOG + ("#v{}-{}-{}".format(*numbers) if numbers else "")


class UpdateCheck:
    def __init__(
        self,
        db: Database,
        events: EventHub,
        settings: SettingsService,
        fetch: online.Fetch = _fetch,
    ) -> None:
        self._db, self._events, self._settings, self._fetch = db, events, settings, fetch
        self._today = date.today
        self._lock = threading.Lock()  # one check at a time
        with db.connection() as conn:
            stored = repo.load_all(conn)
        self._checked, self._found = stored.get(CHECKED), stored.get(FOUND)

    # ---- what's known, without going online ----------------------------------------
    def newer(self) -> str | None:
        """The newest version found, if it's newer than this one."""
        found, mine = parse(self._found), parse(__version__)
        return self._found if found and mine and found > mine else None

    def notice(self) -> str | None:
        """The version to tell you about on the dashboard, if you asked to be told."""
        return self.newer() if self._wanted() else None

    def checked_today(self) -> bool:
        return self._checked == self._today().isoformat()

    # ---- checking --------------------------------------------------------------------
    def is_due(self) -> bool:
        """You asked to be told, and today's check hasn't been made. (Any other day counts
        as not today, so a clock that was once wrong can't put the checks off for years.)"""
        return self._wanted() and not self.checked_today()

    def check(self) -> str | None:
        """Ask GitHub now: the newer version, or None if this is the newest. Raises
        OnlineServiceError if it can't tell. Safe to run on a worker thread."""
        with self._lock:
            return self._check()

    def check_if_due(self) -> None:
        """The automatic check. A problem goes in the log only: it's tried again later."""
        with self._lock:
            if not self.is_due():
                return
            try:
                self._check()
            except OnlineServiceError as exc:
                log.info("Couldn't check for a new version: %s", exc)

    def _wanted(self) -> bool:
        s = self._settings.current
        return s.tell_of_updates and s.allow_online

    def _check(self) -> str | None:
        if not self._settings.current.allow_online:
            raise OnlineServiceError("Turn on “Allow online features” first.")
        found, day = named_version(self._fetch(NEWEST)), self._today().isoformat()
        with self._db.transaction() as conn:
            repo.save(conn, CHECKED, day)
            repo.save(conn, FOUND, found)
        news = found != self._found
        self._checked, self._found = day, found
        log.info("The newest version of Thicket is %s (this is %s)", found, __version__)
        if news:  # else nothing on screen changes
            self._events.publish("updates")
        return self.newer()
