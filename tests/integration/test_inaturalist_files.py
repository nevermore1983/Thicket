"""Photos and recordings from iNaturalist: with an import, and looking for what's missing.

The observations are invented, and the internet is a fake that serves made-up answers, tiny
generated photos and short generated recordings.
"""

import io
import json
import re
import struct
from datetime import date
from pathlib import Path

import pytest
from PIL import Image
from test_sounds import wav

from helpers import MINI_CATALOGUE, TODAY, inat_csv, inat_row, jpeg_with_gps
from wildlife.config.paths import DataPaths
from wildlife.context import AppContext
from wildlife.data.db import connect
from wildlife.data.migrate import available_migrations, migrate
from wildlife.data.repositories import taxa as taxa_repo
from wildlife.data.repositories.imports import note_linked_files
from wildlife.domain.errors import OnlineServiceError, SoundError
from wildlife.media.sound_reader import check_ready, read_length
from wildlife.services.export import ExportOptions
from wildlife.services.online import is_allowed
from wildlife.services.sounds import recorded_at

TONES = Path(__file__).parents[1] / "fixtures" / "sounds"
SITE = "https://static.inaturalist.org"


class FakeInternet:
    """Answers as iNaturalist would, and remembers what was asked for. By default,
    observation 1001 has photos 10011 and 10012, and no recordings."""

    def __init__(self, tmp_path):
        self.asked: list[str] = []
        self.api_works = True
        self.photos: dict[int, list] = {}  # observation -> photo numbers (or whole entries)
        self.sounds: dict[int, list] = {}
        self.contents: dict[str, bytes] = {}  # address, up to any "?" -> what's there
        self.broken: set[str] = set()  # addresses that fail
        self._wav = tmp_path / "served.wav"

    @property
    def downloads(self) -> list[str]:
        """The numbers of the files asked for."""
        return [m[1] for u in self.asked if (m := re.search(r"/(?:photos|sounds)/(\d+)", u))]

    def __call__(self, url: str) -> bytes:
        assert is_allowed(url), url
        self.asked.append(url)
        if url.startswith("https://api.inaturalist.org/"):
            return self._api(url)
        plain = url.split("?")[0]
        if plain in self.broken:
            raise OnlineServiceError("The website said no (404).")
        if plain in self.contents:
            return self.contents[plain]
        number = int(re.search(r"/(\d+)", plain)[1])
        if "/sounds/" in plain:
            return wav(self._wav, number.to_bytes(4, "little") * 200).read_bytes()
        out = io.BytesIO()
        Image.new("RGB", (40, 30), "green").save(out, "JPEG", comment=str(number))
        return out.getvalue()

    def _api(self, url: str) -> bytes:
        if not self.api_works:
            raise OnlineServiceError("Couldn't connect.")
        ids = [int(i) for i in url.split("id=")[1].split("&")[0].split(",")]
        assert len(ids) <= 100
        results = []
        for i in ids:
            photos = self.photos.get(i, [i * 10 + 1, i * 10 + 2])
            sounds = self.sounds.get(i, [])
            results.append(
                {
                    "id": i,
                    "photos": [
                        {"id": p, "url": f"{SITE}/photos/{p}/square.jpg"}
                        if isinstance(p, int)
                        else p
                        for p in photos
                    ],
                    "sounds": [
                        {"id": n, "file_url": f"{SITE}/sounds/{n}.wav?1798304958", "hidden": False}
                        if isinstance(n, int)
                        else n
                        for n in sounds
                    ],
                }
            )
        return json.dumps({"results": results}).encode()


@pytest.fixture
def online(ctx, tmp_path):
    internet = FakeInternet(tmp_path)
    connect_to(ctx, internet)
    return internet


def connect_to(ctx, internet) -> None:
    ctx.inaturalist._fetch = internet
    ctx.inaturalist._pause = lambda seconds: None
    ctx.sounds._length_of = lambda _path: 1234  # the real reader has tests of its own
    ctx.sounds.check_ready = lambda: None


def import_rows(ctx, tmp_path, *rows):
    path = tmp_path / "observations-1.csv"
    path.write_text(inat_csv(list(rows)), encoding="utf-8")
    return ctx.inaturalist.run(ctx.inaturalist.preview(path))


def photos(ctx, sighting_id) -> list[str]:
    return [p.original_name for p in ctx.photos.for_sighting(sighting_id)]


def sounds(ctx, sighting_id) -> list[str]:
    return [s.original_name for s in ctx.sounds.for_sighting(sighting_id)]


def stop_after(n: int):
    """A `cancelled` that says yes from the (n + 1)th time it's asked."""
    asked = iter(range(n))
    return lambda: next(asked, None) is None


# ---- with an import -------------------------------------------------------------------------
def test_photos_are_fetched_and_attached(ctx, tmp_path, online):
    result = import_rows(ctx, tmp_path, inat_row(1), inat_row(2, "Vulpes vulpes"))
    fetched = ctx.inaturalist.fetch_files(result)
    assert fetched.describe() == "4 photos added"
    assert photos(ctx, result.added[0]) == ["inaturalist-10011.jpg", "inaturalist-10012.jpg"]
    assert all("/original." in u for u in online.asked[1:])
    again = ctx.inaturalist.fetch_files(result)  # nothing left to fetch
    assert again.photos == again.already == 0 and len(online.downloads) == 4


def test_recordings_come_with_the_photos(ctx, tmp_path, online):
    online.sounds = {1001: [73, 71, 72], 1002: [80]}
    online.photos[1002] = []
    result = import_rows(ctx, tmp_path, inat_row(1), inat_row(2, "Vulpes vulpes"))
    heard = []
    ctx.events.subscribe(lambda e: heard.extend(e.ids if e.topic == "sightings" else ()))
    fetched = ctx.inaturalist.fetch_files(result)
    assert fetched.describe() == "2 photos and 4 recordings added"
    robin, fox = result.added
    assert photos(ctx, robin) == ["inaturalist-10011.jpg", "inaturalist-10012.jpg"]
    assert sounds(ctx, robin) == [f"inaturalist-{n}.wav" for n in (73, 71, 72)]  # its order
    assert sounds(ctx, fox) == ["inaturalist-80.wav"] and photos(ctx, fox) == []
    assert sum(u.startswith("https://api.") for u in online.asked) == 1  # one question for both
    assert set(heard) == {robin, fox}


@pytest.mark.parametrize("kind", ["m4a", "wav", "mp3"])
def test_real_files_of_each_kind_are_read(ctx, tmp_path, online, qapp, kind):
    ctx.sounds._length_of, ctx.sounds.check_ready = read_length, check_ready
    address = f"{SITE}/sounds/70.{kind}"
    online.contents[address] = (TONES / f"tone.{kind}").read_bytes()
    online.sounds[1001] = [{"id": 70, "file_url": address + "?1798304958"}]
    result = import_rows(ctx, tmp_path, inat_row(1))
    assert ctx.inaturalist.fetch_files(result).sounds == 1
    (sound,) = ctx.sounds.for_sighting(result.added[0])
    assert 1900 <= sound.duration_ms <= 2100
    assert ctx.sounds.path_of(sound).read_bytes() == online.contents[address]


def test_the_only_date_believed_is_an_audiomoths(ctx, tmp_path, online):
    """iNaturalist chose the file's name, and may have written the date inside it."""
    noted = wav(tmp_path / "x.wav", note="Recorded at 04:12:00 03/05/2026 (UTC) by AudioMoth 1")
    online.contents[f"{SITE}/sounds/71.wav"] = noted.read_bytes()
    dated = bytearray((TONES / "tone.m4a").read_bytes())
    at = dated.index(b"mvhd") + 8  # when it was made: seconds since 1904
    dated[at : at + 4] = struct.pack(">I", 3_860_000_000)
    online.contents[f"{SITE}/sounds/70.m4a"] = bytes(dated)
    made = tmp_path / "phone.m4a"
    made.write_bytes(dated)
    assert recorded_at(made)[1] == "file"  # your own file's date would be used
    online.sounds[1001] = [{"id": 70, "file_url": f"{SITE}/sounds/70.m4a"}, 71]
    result = import_rows(ctx, tmp_path, inat_row(1))
    ctx.inaturalist.fetch_files(result)
    plain, moth = ctx.sounds.for_sighting(result.added[0])
    assert (plain.recorded_at, plain.recorded_source) == (None, None)
    assert moth.recorded_at == "2026-05-03 05:12:00"  # British Summer Time


def test_hidden_files_are_left_out(ctx, tmp_path, online):
    online.photos[1001] = [{"id": 1, "url": f"{SITE}/photos/1/square.jpg", "hidden": True}, 2]
    online.sounds[1001] = [
        {"id": 70, "file_url": f"{SITE}/sounds/70.wav", "hidden": True},
        {"id": 71, "file_url": None},
        72,
    ]
    result = import_rows(ctx, tmp_path, inat_row(1))
    assert ctx.inaturalist.fetch_files(result).describe() == "1 photo and 1 recording added"
    assert online.downloads == ["2", "72"]


def test_export_links_are_used_when_the_api_is_down(ctx, tmp_path, online):
    online.api_works = False
    aws = "https://inaturalist-open-data.s3.amazonaws.com/photos"
    online.broken.add(f"{aws}/5002/original.jpg")  # so "large" is used
    online.sounds[1001] = [70]
    result = import_rows(ctx, tmp_path, inat_row(1), inat_row(2, "Vulpes vulpes"))
    assert ctx.inaturalist.fetch_files(result).photos == 2
    assert online.asked[-2:] == [f"{aws}/5002/original.jpg", f"{aws}/5002/large.jpg"]
    online.api_works = True  # the links only give one photo each: the rest can be looked for
    missing = ctx.inaturalist.look()
    assert missing.count("sound") == 1 and missing.count("photo") > 0


def test_files_need_online_features(ctx, tmp_path, online):
    result = import_rows(ctx, tmp_path, inat_row(1))
    missing = ctx.inaturalist.look()
    online.asked.clear()
    ctx.settings.update(allow_online=False)
    for ask in (
        lambda: ctx.inaturalist.fetch_files(result),
        ctx.inaturalist.look,
        lambda: ctx.inaturalist.fetch(missing),
    ):
        with pytest.raises(OnlineServiceError, match="Allow online features"):
            ask()
    assert online.asked == []


def test_a_file_that_fails_doesnt_stop_the_rest(ctx, tmp_path, online):
    def length(path):
        if "71" in path.name:
            raise SoundError("It isn't a recording Thicket can read.")
        return 1234

    ctx.sounds._length_of = length
    online.broken.add(f"{SITE}/sounds/70.wav")
    online.sounds[1001] = [70, 71, {"id": 72, "file_url": f"{SITE}/sounds/72.exe"}, 73]
    result = import_rows(ctx, tmp_path, inat_row(1))
    fetched = ctx.inaturalist.fetch_files(result)
    assert fetched.describe() == "2 photos and 1 recording added · 3 couldn't be fetched"
    assert [reason for _, reason in fetched.failed] == [
        "The website said no (404).",
        "The recording couldn't be read (It isn't a recording Thicket can read.).",
        "Not a type of recording Thicket takes",
    ]
    assert "72" not in online.downloads and sounds(ctx, result.added[0]) == ["inaturalist-73.wav"]
    online.broken.clear()  # what failed can be tried again
    assert [f.file_id for f in ctx.inaturalist.look().files["1001"]] == ["70", "71", "72"]


def test_if_this_pc_cant_read_recordings_none_are_downloaded(ctx, tmp_path, online):
    def check():
        raise SoundError("Windows came without its media features.")

    ctx.sounds.check_ready = check
    online.sounds = {1001: [70, 71], 1002: [72]}
    result = import_rows(ctx, tmp_path, inat_row(1), inat_row(2, "Vulpes vulpes"))
    fetched = ctx.inaturalist.fetch_files(result)
    assert fetched.sound_problem == "Windows came without its media features."
    assert fetched.describe() == "4 photos added · 3 couldn't be fetched"
    assert not {"70", "71", "72"} & set(online.downloads)


def test_undo_bins_what_was_fetched_and_importing_again_reuses_it(ctx, tmp_path, online):
    online.sounds[1001] = [70]
    result = import_rows(ctx, tmp_path, inat_row(1))
    ctx.inaturalist.fetch_files(result)
    result.undo.run()
    assert len(ctx.photos.recycle_bin()) == 2 and ctx.photos.inbox() == []
    with ctx.db.connection() as conn:
        assert (
            conn.execute("SELECT COUNT(*) FROM sound WHERE deleted_at IS NULL").fetchone()[0] == 0
        )
    again = import_rows(ctx, tmp_path, inat_row(1))
    online.asked.clear()
    told = set()
    ctx.events.subscribe(lambda e: told.add(e.topic))
    assert ctx.inaturalist.fetch_files(again).already == 3
    assert told == {"sightings", "photos", "sounds"}  # so an open recycle bin is redrawn
    assert online.downloads == []  # only the API was asked
    assert ctx.photos.recycle_bin() == []
    assert sounds(ctx, again.added[0]) == ["inaturalist-70.wav"]


# ---- looking for what's missing -----------------------------------------------------------------
def test_looking_changes_nothing_and_says_what_there_is(ctx, tmp_path, online):
    online.sounds[1002] = [70]
    import_rows(ctx, tmp_path, inat_row(1), inat_row(2, "Vulpes vulpes"))
    missing = ctx.inaturalist.look()
    assert missing.describe() == "4 photos and 1 recording, for 2 sightings"
    assert online.downloads == [] and ctx.photos.inbox() == []
    ctx.inaturalist.fetch(missing)
    assert ctx.inaturalist.look().count() == 0


def test_a_stopped_download_can_be_finished(ctx, tmp_path, online):
    """Importing the same file again never did this, though Thicket said it would."""
    online.sounds = {1001: [70, 71]}
    result = import_rows(ctx, tmp_path, inat_row(1), inat_row(2, "Vulpes vulpes"))
    first = ctx.inaturalist.fetch_files(result, cancelled=stop_after(3))
    assert first.cancelled and first.describe() == "2 photos and 1 recording added"
    robin, fox = result.added
    assert sounds(ctx, robin) == ["inaturalist-70.wav"]
    online.asked.clear()
    second = ctx.inaturalist.fetch(ctx.inaturalist.look())
    assert online.downloads == ["71", "10021", "10022"] and not second.cancelled
    assert sounds(ctx, robin) == ["inaturalist-70.wav", "inaturalist-71.wav"]
    assert len(photos(ctx, fox)) == 2


def test_what_you_removed_stays_away(ctx, tmp_path, online):
    online.sounds[1001] = [70, 71]
    result = import_rows(ctx, tmp_path, inat_row(1))
    ctx.inaturalist.fetch_files(result)
    (robin,) = result.added
    ctx.photos.delete([ctx.photos.for_sighting(robin)[0].id])
    ctx.photos.detach(robin, [ctx.photos.for_sighting(robin)[0].id])  # to the Inbox
    ctx.sounds.remove(robin, [ctx.sounds.for_sighting(robin)[0].id])
    assert ctx.inaturalist.look().count() == 0
    ctx.photos.purge_recycle_bin(0)
    ctx.sounds.purge_recycle_bin(0)
    assert ctx.inaturalist.look().count() == 0
    # Nor does a change on iNaturalist bring them back, though something new there is fetched
    online.sounds[1001].append(72)
    changed = import_rows(ctx, tmp_path, inat_row(1, updated_at="2026-06-01 09:00:00 UTC"))
    assert changed.updated == [robin]
    assert ctx.inaturalist.fetch_files(changed).describe() == "1 recording added"
    assert sounds(ctx, robin) == ["inaturalist-71.wav", "inaturalist-72.wav"]


def test_the_same_recording_on_two_observations(ctx, tmp_path, online):
    """iNaturalist gives it two numbers. Thicket keeps one copy, which can only have one."""
    same = wav(tmp_path / "chorus.wav").read_bytes()
    online.contents = {f"{SITE}/sounds/70.wav": same, f"{SITE}/sounds/71.wav": same}
    online.photos = {1001: [5], 1002: [5]}  # and the same photo, with one number
    online.sounds = {1001: [70], 1002: [71]}
    result = import_rows(ctx, tmp_path, inat_row(1), inat_row(2, "Vulpes vulpes"))
    assert ctx.inaturalist.fetch_files(result).describe() == (
        "1 photo and 1 recording added · 2 already here"
    )
    robin, fox = result.added
    assert [s.id for s in ctx.sounds.for_sighting(robin)] == [
        s.id for s in ctx.sounds.for_sighting(fox)
    ]
    assert photos(ctx, robin) == photos(ctx, fox) == ["inaturalist-5.jpg"]
    assert ctx.inaturalist.look().count() == 0  # not missing for ever


def test_your_own_photos_and_recordings_are_enough(ctx, tmp_path, online):
    """1.22.0's help said to add recordings yourself: iNaturalist's copies would be extras."""
    online.sounds = {1001: [70], 1002: [71]}
    result = import_rows(ctx, tmp_path, inat_row(1), inat_row(2, "Vulpes vulpes"))
    robin, fox = result.added
    photo = ctx.photos.import_files([jpeg_with_gps(tmp_path / "mine.jpg")]).imported[0]
    ctx.photos.attach(robin, [photo.id])
    sound = ctx.sounds.add_files([wav(tmp_path / "mine.wav")]).added[0]
    ctx.sounds.attach(fox, [sound.id])
    offered = ctx.inaturalist.look().files
    assert [f.file_id for f in offered["1001"]] == ["70"]
    assert [f.file_id for f in offered["1002"]] == ["10021", "10022"]


def test_deleted_sightings_are_left_alone(ctx, tmp_path, online):
    result = import_rows(ctx, tmp_path, inat_row(1), inat_row(2, "Vulpes vulpes"))
    robin, fox = result.added
    ctx.sightings.delete([robin])
    missing = ctx.inaturalist.look()
    assert list(missing.files) == ["1002"] and "1001" not in online.asked[-1]
    ctx.sightings.delete([fox])  # after looking, before downloading
    online.asked.clear()
    assert ctx.inaturalist.fetch(missing).photos == 0
    assert online.asked == [] and ctx.photos.inbox() == []


def test_files_on_other_websites_arent_offered(ctx, tmp_path, online):
    online.photos[1001] = [{"id": 1, "url": "https://photos.example.com/1.jpg"}]
    import_rows(ctx, tmp_path, inat_row(1))
    assert ctx.inaturalist.look().count() == 0


def test_looking_says_so_if_it_cant_tell(ctx, tmp_path, online):
    import_rows(ctx, tmp_path, inat_row(1))
    online.api_works = False
    with pytest.raises(OnlineServiceError, match="Couldn't connect"):
        ctx.inaturalist.look()
    for nonsense in (b"<html>", b"[]", b"{}", b'{"results": [7]}'):
        ctx.inaturalist._fetch = lambda url, answer=nonsense: answer
        with pytest.raises(OnlineServiceError) as raised:
            ctx.inaturalist.look()
        assert "Try again later" in raised.value.user_message


def test_many_observations_are_asked_about_a_hundred_at_a_time(ctx, tmp_path, online):
    online.photos = {1000 + n: [] for n in range(1, 251)}
    online.sounds[1250] = [70]
    pauses, steps = [], []
    ctx.inaturalist._pause = pauses.append
    import_rows(ctx, tmp_path, *(inat_row(n) for n in range(1, 251)))
    missing = ctx.inaturalist.look(lambda d, t: steps.append((d, t)))
    assert missing.describe() == "1 recording, for 1 sighting"
    assert len(online.asked) == 3 and pauses == [1.0, 1.0]
    assert steps == [(0, 250), (100, 250), (200, 250), (250, 250)]
    online.asked.clear()
    ctx.inaturalist.look(cancelled=stop_after(1))
    assert len(online.asked) == 1


# ---- other PCs, and data from before --------------------------------------------------------------
def test_a_thicket_export_brings_the_list_too(ctx, tmp_path, online):
    online.sounds[1001] = [70]
    ctx.inaturalist.fetch_files(import_rows(ctx, tmp_path, inat_row(1)))
    archive = ctx.export.export(ExportOptions("archive"), tmp_path / "everything").path
    other = AppContext.open(DataPaths(tmp_path / "Other").ensure())
    try:
        with other.db.transaction() as conn:
            taxa_repo.install_catalogue(conn, MINI_CATALOGUE)
        other.set_today(TODAY)
        connect_to(other, online)
        result = other.wildlife_import.run(other.wildlife_import.preview(archive))
        (robin,) = result.added
        assert len(photos(other, robin)) == 2 and len(sounds(other, robin)) == 1
        other.photos.delete([p.id for p in other.photos.for_sighting(robin)])
        other.sounds.remove(robin, [s.id for s in other.sounds.for_sighting(robin)])
        assert other.inaturalist.look().count() == 0
    finally:
        other.close()


def test_listing_files_doesnt_read_every_sighting_for_each_photo(ctx):
    """Left to choose the order, SQLite did, and upgrading 40,000 photos took 33 seconds."""
    script = next(m for m in available_migrations() if m.version == 14).sql
    script = re.sub(r"--.*", "", script)
    queries = re.findall(r"INSERT INTO source_file.*?;", script, re.DOTALL)
    with ctx.db.transaction() as conn:
        conn.set_trace_callback(queries.append)
        note_linked_files(conn)
        conn.set_trace_callback(None)
        queries = [q for q in queries if q.startswith("INSERT")]
        assert len(queries) == 4
        for query in queries:
            plan = [r[3] for r in conn.execute("EXPLAIN QUERY PLAN " + query)]
            assert any("SEARCH s USING INTEGER PRIMARY KEY" in step for step in plan), plan


def test_data_from_1_22_upgrades(tmp_path):
    """The photos it fetched aren't offered again, even one that was since removed."""
    paths = DataPaths(tmp_path / "Old").ensure()
    conn = connect(paths.database)
    migrate(conn, migrations=[m for m in available_migrations() if m.version <= 13])
    with conn:
        taxa_repo.install_catalogue(conn, MINI_CATALOGUE)
    for n in (1001, 1002):
        conn.execute(
            "INSERT INTO sighting (uuid, taxon_id, observed_date, source, source_id) SELECT "
            f"'s{n}', id, '2026-05-03', 'inaturalist', '{n}' FROM taxon WHERE common_name = 'Robin'"
        )
    for i, number in enumerate((10011, 10012, 10021), 1):
        sha = str(i) * 64
        conn.execute(
            "INSERT INTO photo (id, uuid, sha256, rel_path, original_name, file_size, source, "
            f"source_id) VALUES ({i}, 'p{i}', '{sha}', 'photos/2026/05/{sha}.jpg', 'x.jpg', 5, "
            f"'inaturalist', '{number}')"
        )
    conn.execute("INSERT INTO sighting_photo (sighting_id, photo_id) VALUES (1, 1)")
    conn.commit()
    conn.close()

    ctx = AppContext.open(paths)
    try:
        ctx.set_today(date(2026, 12, 26))
        online = FakeInternet(tmp_path)
        online.photos[1001] = [10011, 10012, 10013]
        online.sounds[1001] = [70]
        connect_to(ctx, online)
        with ctx.db.connection() as conn:
            listed = conn.execute("SELECT record_id, kind, file_id FROM source_file").fetchall()
            assert conn.execute("SELECT COUNT(*) FROM photo").fetchone()[0] == 3
        assert {tuple(r) for r in listed} == {
            ("1001", "photo", "10011"),
            ("", "photo", "10012"),
            ("", "photo", "10021"),
        }
        offered = ctx.inaturalist.look().files
        assert [f.file_id for f in offered["1001"]] == ["10013", "70"]
        assert [f.file_id for f in offered["1002"]] == ["10022"]
        assert len(list(paths.internal_backups.glob("*before-upgrade-v13-to-v14.db"))) == 1
        # An observation that 1.22 imported and undid is a fresh start if it's imported again
        with ctx.db.transaction() as conn:
            conn.execute("DELETE FROM sighting WHERE source_id = '1002'")
        again = import_rows(ctx, tmp_path, inat_row(2))
        fetched = ctx.inaturalist.fetch_files(again)
        assert fetched.describe() == "1 photo added · 1 already here"
    finally:
        ctx.close()
