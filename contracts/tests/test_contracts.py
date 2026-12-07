"""Tests for Smart Floor 6 JSON Schemas, fixtures, and cross-file validator."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import wave

from jsonschema import Draft202012Validator
import pytest

CONTRACTS_DIR = Path(__file__).resolve().parents[1]
if str(CONTRACTS_DIR) not in sys.path:
    sys.path.insert(0, str(CONTRACTS_DIR))

import make_fixtures  # noqa: E402
import validate_session  # noqa: E402

EXAMPLES_VALID = CONTRACTS_DIR / "examples" / "valid"
EXAMPLES_INVALID = CONTRACTS_DIR / "examples" / "invalid"
BKK_TZ = timezone(timedelta(hours=7))


def _read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_custom_wav(
    path: Path,
    *,
    channels: int = 1,
    sampwidth: int = 2,
    framerate: int = 16000,
    nframes: int = 16000,
) -> None:
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sampwidth)
        wf.setframerate(framerate)
        if nframes > 0:
            if sampwidth == 1:
                wf.writeframes(b"\x80" * (nframes * channels))
            else:
                wf.writeframes(struct.pack("<" + "h" * (nframes * channels), *([0] * nframes * channels)))


def test_all_schemas_are_valid_draft_2020_12() -> None:
    for schema_key in validate_session.SCHEMA_FILES:
        schema = validate_session.load_schema(schema_key)
        Draft202012Validator.check_schema(schema)


@pytest.mark.parametrize(
    "rel_path",
    [
        "schedule.json",
        "button_events.jsonl",
        "session/session.json",
        "session/confusion.json",
        "session/transcript.json",
        "session/summary.json",
        "session/status.json",
    ],
)
def test_valid_examples_pass(rel_path: str) -> None:
    errors = validate_session.validate_single_file(EXAMPLES_VALID / rel_path)
    assert errors == [], f"Unexpected errors for {rel_path}: {errors}"


@pytest.mark.parametrize(
    "filename",
    [
        "schedule.json",
        "button_events.jsonl",
        "session.json",
        "confusion.json",
        "transcript.json",
        "summary.json",
        "status.json",
    ],
)
def test_invalid_examples_are_rejected(filename: str) -> None:
    errors = validate_session.validate_single_file(EXAMPLES_INVALID / filename)
    assert errors, f"Expected validation failure for invalid/{filename}"


def test_valid_session_examples_cross_file_with_synthetic_wav(tmp_path: Path) -> None:
    """S9: Copy examples/valid/session/ to tmp_path, add 5s wav, and validate cross-file."""
    session_dir = tmp_path / "valid_example_session"
    shutil.copytree(EXAMPLES_VALID / "session", session_dir)
    make_fixtures.write_synthetic_wav(session_dir / "audio.wav", duration_s=5.0)

    errors = validate_session.validate_session_dir(session_dir)
    assert errors == []


@pytest.mark.parametrize("status", ["received", "processed", "sent"])
def test_make_fixtures_and_validate_session_dir(tmp_path: Path, status: str) -> None:
    session_dir = tmp_path / f"sess_{status}"
    make_fixtures.create_session_fixtures(session_dir, status=status)

    errors = validate_session.validate_session_dir(session_dir)
    assert errors == []

    if status == "received":
        complete_errors = validate_session.validate_session_dir(session_dir, require_complete=True)
        assert any("transcript.json" in err for err in complete_errors)
        assert any("summary.json" in err for err in complete_errors)


def test_validate_upload_mode_and_cli_stage(tmp_path: Path) -> None:
    """M3 & F3: Upload mode validates 3 upload files and requires X-Session-Id unless CLI omits it."""
    session_dir = tmp_path / "upload_only"
    make_fixtures.create_session_fixtures(session_dir, status="received")
    (session_dir / "status.json").unlink()

    # Full session dir validation fails without status.json.
    assert any("status.json" in err for err in validate_session.validate_session_dir(session_dir))

    # F3: Calling validate_upload without x_session_id or passing None/"" must fail.
    with pytest.raises(TypeError):
        validate_session.validate_upload(session_dir)  # type: ignore[call-arg]
    assert any("header is required" in err for err in validate_session.validate_upload(session_dir, None))
    assert any("header is required" in err for err in validate_session.validate_upload(session_dir, ""))

    # validate_upload succeeds with matching X-Session-Id and rejects mismatched X-Session-Id.
    sid = "20261207-090000-cs101-01"
    assert validate_session.validate_upload(session_dir, x_session_id=sid) == []
    assert any(
        "X-Session-Id" in err
        for err in validate_session.validate_upload(session_dir, x_session_id="20261207-090000-cs101-99")
    )

    cli_upload_local = subprocess.run(
        [
            sys.executable,
            str(CONTRACTS_DIR / "validate_session.py"),
            "--stage",
            "upload",
            str(session_dir),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert cli_upload_local.returncode == 0, cli_upload_local.stderr

    cli_upload = subprocess.run(
        [
            sys.executable,
            str(CONTRACTS_DIR / "validate_session.py"),
            "--stage",
            "upload",
            "--session-id",
            sid,
            str(session_dir),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert cli_upload.returncode == 0, cli_upload.stderr

    cli_upload_empty_sid = subprocess.run(
        [
            sys.executable,
            str(CONTRACTS_DIR / "validate_session.py"),
            "--stage",
            "upload",
            "--session-id",
            "",
            str(session_dir),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert cli_upload_empty_sid.returncode == 1

    cli_processed = subprocess.run(
        [
            sys.executable,
            str(CONTRACTS_DIR / "validate_session.py"),
            "--stage",
            "processed",
            str(session_dir),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert cli_processed.returncode == 1


def test_empty_confusion_events_and_empty_peaks_are_valid(tmp_path: Path) -> None:
    session_dir = tmp_path / "sess_empty_events"
    make_fixtures.create_session_fixtures(session_dir, status="processed")

    confusion = _read_json(session_dir / "confusion.json")
    assert isinstance(confusion, dict)
    confusion["events"] = []
    _write_json(session_dir / "confusion.json", confusion)

    summary = _read_json(session_dir / "summary.json")
    assert isinstance(summary, dict)
    summary["terms"] = []
    summary["confusion_peaks"] = []
    _write_json(session_dir / "summary.json", summary)

    assert validate_session.validate_session_dir(session_dir) == []


@pytest.mark.parametrize(
    ("filename", "mutator"),
    [
        ("confusion.json", lambda d: d.__setitem__("session_id", "20261207-090000-cs101-99")),
        (
            "confusion.json",
            lambda d: d["events"][0].__setitem__("session_id", "20261207-090000-cs101-99"),
        ),
        ("status.json", lambda d: d.__setitem__("session_id", "20261207-090000-cs101-99")),
        ("transcript.json", lambda d: d.__setitem__("session_id", "20261207-090000-cs101-99")),
        ("summary.json", lambda d: d.__setitem__("session_id", "20261207-090000-cs101-99")),
    ],
)
def test_session_id_mismatch_across_files_is_rejected(
    tmp_path: Path, filename: str, mutator: object
) -> None:
    session_dir = tmp_path / "sess_mismatch"
    make_fixtures.create_session_fixtures(session_dir, status="processed")

    target = session_dir / filename
    data = _read_json(target)
    mutator(data)  # type: ignore[operator]
    _write_json(target, data)

    errors = validate_session.validate_session_dir(session_dir)
    assert any("session_id" in err for err in errors)


def test_started_at_after_ended_at_is_rejected(tmp_path: Path) -> None:
    session_dir = tmp_path / "sess_bad_order"
    make_fixtures.create_session_fixtures(session_dir)

    session = _read_json(session_dir / "session.json")
    assert isinstance(session, dict)
    session["started_at"], session["ended_at"] = session["ended_at"], session["started_at"]
    _write_json(session_dir / "session.json", session)

    errors = validate_session.validate_session_dir(session_dir)
    assert any("started_at" in err for err in errors)


def test_ended_at_duration_mismatch_with_wav_is_rejected_and_within_tolerance_accepted(
    tmp_path: Path,
) -> None:
    """M2: (ended_at - started_at) must match audio.wav duration within DURATION_TOLERANCE_S."""
    session_dir = tmp_path / "sess_duration_mismatch"
    make_fixtures.create_session_fixtures(session_dir, duration_s=5.0)

    session_path = session_dir / "session.json"
    session = _read_json(session_path)
    assert isinstance(session, dict)
    started_dt = datetime.fromisoformat(session["started_at"])

    # Within 2.0s tolerance (+0.5s) should pass.
    session["ended_at"] = (started_dt + timedelta(seconds=5.5)).isoformat()
    _write_json(session_path, session)
    assert validate_session.validate_session_dir(session_dir) == []

    # 2 hours off should fail.
    session["ended_at"] = (started_dt + timedelta(hours=2)).isoformat()
    _write_json(session_path, session)
    errors = validate_session.validate_session_dir(session_dir)
    assert any("differs from audio.wav duration" in err for err in errors)


@pytest.mark.parametrize(
    "bad_ts",
    [
        "2026-12-07T09:00:00Z",
        "2026-12-07T09:00:00+00:00",
        "2026-12-07T09:00:00",
        "2026-02-30T09:00:00+07:00",
        "2026-12-07T09:00:00+07:00\n",
    ],
)
def test_non_bkk_or_invalid_datetime_is_rejected(tmp_path: Path, bad_ts: str) -> None:
    session_dir = tmp_path / "sess_bad_tz"
    make_fixtures.create_session_fixtures(session_dir)

    session = _read_json(session_dir / "session.json")
    assert isinstance(session, dict)
    session["started_at"] = bad_ts
    _write_json(session_dir / "session.json", session)

    errors = validate_session.validate_session_dir(session_dir)
    assert errors


def test_r1_button_press_during_ended_at_overshoot_after_audio_end(tmp_path: Path) -> None:
    """R1: When ended_at exceeds audio_duration_s by 1.5s, presses after audio_duration_s must fail."""
    session_dir = tmp_path / "sess_r1_overshoot"
    make_fixtures.create_session_fixtures(session_dir, duration_s=5.0, status="processed")

    session_path = session_dir / "session.json"
    session = _read_json(session_path)
    assert isinstance(session, dict)
    started_dt = datetime.fromisoformat(session["started_at"])
    # ended_at is 6.5s after started_at (1.5s past audio end, within DURATION_TOLERANCE_S=2.0).
    session["ended_at"] = (started_dt + timedelta(seconds=6.5)).isoformat()
    _write_json(session_path, session)

    sid = session["session_id"]
    confusion_path = session_dir / "confusion.json"

    # Press at t_s = 6.0 falls inside [started_at, ended_at] but after audio_duration_s (5.0s).
    _write_json(
        confusion_path,
        {
            "session_id": sid,
            "events": [{"session_id": sid, "t_s": 6.0, "desk_id": "desk-01", "seq": 1}],
        },
    )
    upload_errors = validate_session.validate_upload(session_dir, sid)
    assert any("outside audio duration" in err for err in upload_errors)
    dir_errors = validate_session.validate_session_dir(session_dir)
    assert any("outside audio duration" in err for err in dir_errors)

    # Press within audio_duration_s (e.g. 4.8s) succeeds even with 1.5s ended_at overshoot.
    _write_json(
        confusion_path,
        {
            "session_id": sid,
            "events": [{"session_id": sid, "t_s": 4.8, "desk_id": "desk-01", "seq": 1}],
        },
    )
    assert validate_session.validate_upload(session_dir, sid) == []
    assert validate_session.validate_session_dir(session_dir) == []


def test_f2_schedule_slug_and_make_session_id(tmp_path: Path) -> None:
    """F2: schedule.json validates course/section can produce a valid session_id via make_session_id."""
    sched_path = tmp_path / "schedule.json"
    _write_json(
        sched_path,
        [{"day": "tue", "start": "09:00", "end": "10:30", "course": "CS 101", "section": "SEC-01"}],
    )
    assert validate_session.validate_single_file(sched_path) == []

    started_dt = datetime(2026, 12, 7, 9, 0, 0, tzinfo=BKK_TZ)
    sid = validate_session.make_session_id(started_dt, "CS 101", "SEC-01")
    assert sid == "20261207-090000-cs101-sec01"
    assert validate_session.SESSION_ID_RE.fullmatch(sid) is not None

    for bad_course, bad_section in (
        ("วท101", "1"),
        ("---", "1"),
        ("CS101", "ก"),
        ("CS101\n", "1"),
    ):
        _write_json(
            sched_path,
            [
                {
                    "day": "tue",
                    "start": "09:00",
                    "end": "10:30",
                    "course": bad_course,
                    "section": bad_section,
                }
            ],
        )
        assert validate_session.validate_single_file(sched_path)


def test_confusion_t_s_bounds_order_and_dedup(tmp_path: Path) -> None:
    session_dir = tmp_path / "sess_confusion_rules"
    make_fixtures.create_session_fixtures(session_dir, duration_s=5.0)

    confusion_path = session_dir / "confusion.json"
    confusion = _read_json(confusion_path)
    assert isinstance(confusion, dict)

    # Out of audio duration.
    confusion["events"][0]["t_s"] = 5.5
    _write_json(confusion_path, confusion)
    assert any("outside audio duration" in err for err in validate_session.validate_session_dir(session_dir))

    # Unsorted by t_s.
    confusion["events"] = [
        {"session_id": confusion["session_id"], "t_s": 3.0, "desk_id": "desk-01", "seq": 1},
        {"session_id": confusion["session_id"], "t_s": 1.0, "desk_id": "desk-02", "seq": 1},
    ]
    _write_json(confusion_path, confusion)
    assert any("not sorted by t_s" in err for err in validate_session.validate_session_dir(session_dir))

    # Duplicate (desk_id, seq) within retry window.
    confusion["events"] = [
        {"session_id": confusion["session_id"], "t_s": 1.0, "desk_id": "desk-01", "seq": 2},
        {"session_id": confusion["session_id"], "t_s": 2.5, "desk_id": "desk-01", "seq": 2},
    ]
    _write_json(confusion_path, confusion)
    assert any("duplicate" in err for err in validate_session.validate_session_dir(session_dir))


def test_button_events_order_dedup_reboot_and_u2028(tmp_path: Path) -> None:
    """M4 & S10: Check timestamp order, retry dedup vs reboot reset, and U+2028 handling."""
    path = tmp_path / "button_events.jsonl"

    # Reboot reset (> 10s later) is valid; U+2028 inside JSON string is not split.
    valid_lines = [
        {"desk_id": "desk-01", "seq": 1, "received_at": "2026-12-07T09:00:01+07:00"},
        {"desk_id": "desk-01", "seq": 1, "received_at": "2026-12-07T09:05:00+07:00"},
    ]
    path.write_text(
        "\n".join(json.dumps(item, ensure_ascii=False) for item in valid_lines) + "\n",
        encoding="utf-8",
    )
    assert validate_session.validate_button_events_file(path) == []

    # Timestamp going backwards is rejected.
    backwards = [
        {"desk_id": "desk-01", "seq": 1, "received_at": "2026-12-07T09:00:05+07:00"},
        {"desk_id": "desk-02", "seq": 1, "received_at": "2026-12-07T09:00:02+07:00"},
    ]
    path.write_text(
        "\n".join(json.dumps(item) for item in backwards) + "\n",
        encoding="utf-8",
    )
    assert any("precedes previous event" in err for err in validate_session.validate_button_events_file(path))

    # Duplicate (desk_id, seq) within 10s retry window is rejected.
    dup = [
        {"desk_id": "desk-01", "seq": 3, "received_at": "2026-12-07T09:00:01+07:00"},
        {"desk_id": "desk-02", "seq": 1, "received_at": "2026-12-07T09:00:02+07:00"},
        {"desk_id": "desk-01", "seq": 3, "received_at": "2026-12-07T09:00:03+07:00"},
    ]
    path.write_text(
        "\n".join(json.dumps(item) for item in dup) + "\n",
        encoding="utf-8",
    )
    assert any("duplicate" in err for err in validate_session.validate_button_events_file(path))


def test_transcript_and_summary_bounds_and_text_rules(tmp_path: Path) -> None:
    """S1 & S6: Segments/topics/peaks against audio_duration_s, empty segments, whitespace text."""
    session_dir = tmp_path / "sess_transcript_summary_bounds"
    make_fixtures.create_session_fixtures(session_dir, duration_s=5.0, status="processed")

    transcript_path = session_dir / "transcript.json"
    transcript = _read_json(transcript_path)
    assert isinstance(transcript, dict)

    # Unsorted segments.
    transcript["segments"] = [
        {"start": 2.0, "end": 3.0, "text": "ส่วนที่สองมาก่อน"},
        {"start": 1.0, "end": 1.5, "text": "ส่วนแรกมาทีหลัง"},
    ]
    _write_json(transcript_path, transcript)
    assert any("not sorted" in err for err in validate_session.validate_session_dir(session_dir))

    # start == end.
    transcript["segments"] = [{"start": 1.5, "end": 1.5, "text": "เวลาเริ่มเท่ากับเวลาจบ"}]
    _write_json(transcript_path, transcript)
    assert any("less than end" in err for err in validate_session.validate_session_dir(session_dir))

    # start >= duration_s.
    transcript["segments"] = [{"start": 9999.0, "end": 10000.0, "text": "เกินความยาวเสียง"}]
    _write_json(transcript_path, transcript)
    assert any("audio duration" in err for err in validate_session.validate_session_dir(session_dir))

    # Empty segments or whitespace-only text.
    transcript["segments"] = []
    _write_json(transcript_path, transcript)
    assert validate_session.validate_session_dir(session_dir)

    transcript["segments"] = [{"start": 0.0, "end": 1.0, "text": "   "}]
    _write_json(transcript_path, transcript)
    assert validate_session.validate_session_dir(session_dir)

    # Restore valid transcript and test summary bounds.
    make_fixtures.create_session_fixtures(session_dir, duration_s=5.0, status="processed")
    summary_path = session_dir / "summary.json"
    summary = _read_json(summary_path)
    assert isinstance(summary, dict)
    summary["topics"][0]["start"] = 5.5
    summary["confusion_peaks"][0]["end"] = 6.5
    _write_json(summary_path, summary)
    errors = validate_session.validate_session_dir(session_dir)
    assert any("topics[0]" in err for err in errors)
    assert any("confusion_peaks[0]" in err for err in errors)


def test_float_and_bool_in_integer_fields_rejected(tmp_path: Path) -> None:
    """M6: Reject 1.0 (float) and bool in integer fields (answer, count, seq)."""
    session_dir = tmp_path / "sess_int_types"
    make_fixtures.create_session_fixtures(session_dir, status="processed")

    # answer: 1.0
    summary_path = session_dir / "summary.json"
    summary = _read_json(summary_path)
    assert isinstance(summary, dict)
    summary["quiz"][0]["answer"] = 1.0
    _write_json(summary_path, summary)
    assert any("answer" in err for err in validate_session.validate_session_dir(session_dir))

    # count: 2.0
    make_fixtures.create_session_fixtures(session_dir, status="processed")
    summary = _read_json(summary_path)
    assert isinstance(summary, dict)
    summary["confusion_peaks"][0]["count"] = 2.0
    _write_json(summary_path, summary)
    assert any("count" in err for err in validate_session.validate_session_dir(session_dir))

    # confusion seq: 1.0
    make_fixtures.create_session_fixtures(session_dir, status="processed")
    confusion_path = session_dir / "confusion.json"
    confusion = _read_json(confusion_path)
    assert isinstance(confusion, dict)
    confusion["events"][0]["seq"] = 1.0
    _write_json(confusion_path, confusion)
    assert any("seq" in err for err in validate_session.validate_session_dir(session_dir))

    # button_events seq: 1.0 and True
    btn_path = tmp_path / "btn_float.jsonl"
    btn_path.write_text(
        '{"desk_id": "desk-01", "seq": 1.0, "received_at": "2026-12-07T09:00:01+07:00"}\n',
        encoding="utf-8",
    )
    assert validate_session.validate_button_events_file(btn_path)

    btn_path.write_text(
        '{"desk_id": "desk-01", "seq": true, "received_at": "2026-12-07T09:00:01+07:00"}\n',
        encoding="utf-8",
    )
    assert validate_session.validate_button_events_file(btn_path)


def test_status_timestamp_consistency_enforced(tmp_path: Path) -> None:
    """S2: Status enum must match presence and order of milestone timestamps."""
    session_dir = tmp_path / "sess_status_rules"
    make_fixtures.create_session_fixtures(session_dir, status="sent")
    status_path = session_dir / "status.json"

    # sent with sent_at: null
    status_data = _read_json(status_path)
    assert isinstance(status_data, dict)
    status_data["sent_at"] = None
    _write_json(status_path, status_data)
    assert any("sent_at is required" in err for err in validate_session.validate_session_dir(session_dir))

    # received with sent_at non-null
    make_fixtures.create_session_fixtures(session_dir, status="received")
    status_data = _read_json(status_path)
    assert isinstance(status_data, dict)
    status_data["sent_at"] = "2026-12-07T09:01:00+07:00"
    _write_json(status_path, status_data)
    assert any("sent_at must be null" in err for err in validate_session.validate_session_dir(session_dir))


@pytest.mark.parametrize(
    ("wav_kwargs", "expected_substr"),
    [
        ({"channels": 2}, "mono"),
        ({"sampwidth": 1}, "16-bit"),
        ({"framerate": 48000}, "16000 Hz"),
        ({"nframes": 0}, "at least 1 frame"),
    ],
)
def test_audio_wav_constraints_enforced(
    tmp_path: Path, wav_kwargs: dict[str, int], expected_substr: str
) -> None:
    session_dir = tmp_path / "sess_bad_wav"
    make_fixtures.create_session_fixtures(session_dir)
    _write_custom_wav(session_dir / "audio.wav", **wav_kwargs)

    errors = validate_session.validate_session_dir(session_dir)
    assert any(expected_substr in err for err in errors)


def test_truncated_and_corrupted_wav_are_rejected(tmp_path: Path) -> None:
    """M1: Truncated WAV where header declares 5s but file ends early must fail."""
    session_dir = tmp_path / "sess_trunc_wav"
    make_fixtures.create_session_fixtures(session_dir, duration_s=5.0)
    wav_path = session_dir / "audio.wav"
    raw = wav_path.read_bytes()
    wav_path.write_bytes(raw[:1044])

    errors = validate_session.validate_session_dir(session_dir)
    assert any("truncated or mismatched PCM data" in err for err in errors)

    wav_path.write_bytes(b"not a wav file")
    errors_corrupt = validate_session.validate_session_dir(session_dir)
    assert any("invalid WAV file" in err for err in errors_corrupt)


def test_session_id_and_desk_id_strict_patterns(tmp_path: Path) -> None:
    """S4 & S5: Reject trailing newline, Windows reserved names, and person names in desk_id."""
    session_dir = tmp_path / "sess_strict_ids"
    make_fixtures.create_session_fixtures(session_dir)

    for bad_sid in ("20261207-090000-cs101-01\n", "CON", "20261207-090000-CS101-01"):
        session = _read_json(session_dir / "session.json")
        assert isinstance(session, dict)
        session["session_id"] = bad_sid
        _write_json(session_dir / "session.json", session)
        assert validate_session.validate_single_file(session_dir / "session.json")

    btn_path = tmp_path / "bad_desk.jsonl"
    btn_path.write_text(
        '{"desk_id": "สมชาย ใจดี", "seq": 1, "received_at": "2026-12-07T09:00:01+07:00"}\n',
        encoding="utf-8",
    )
    assert validate_session.validate_button_events_file(btn_path)


def test_schedule_overlap_bom_and_duplicate_json_keys(tmp_path: Path) -> None:
    """S7 & S10: Schedule allows BOM and rejects overlaps; session files reject BOM & duplicate keys."""
    sched_path = tmp_path / "schedule.json"
    # Valid schedule with UTF-8 BOM (e.g. from PowerShell Set-Content).
    sched_data = [
        {"day": "mon", "start": "09:00", "end": "10:30", "course": "CS101", "section": "1"},
        {"day": "mon", "start": "10:30", "end": "12:00", "course": "CS102", "section": "1"},
    ]
    sched_path.write_bytes(b"\xef\xbb\xbf" + json.dumps(sched_data).encode("utf-8"))
    assert validate_session.validate_single_file(sched_path) == []

    # Overlapping slots on same day rejected.
    overlap_data = [
        {"day": "mon", "start": "09:00", "end": "10:30", "course": "CS101", "section": "1"},
        {"day": "mon", "start": "10:00", "end": "11:30", "course": "CS102", "section": "1"},
    ]
    _write_json(sched_path, overlap_data)
    assert any("overlaps" in err for err in validate_session.validate_single_file(sched_path))

    # Session file with BOM rejected.
    sess_path = tmp_path / "session.json"
    sess_bytes = (EXAMPLES_VALID / "session" / "session.json").read_bytes()
    sess_path.write_bytes(b"\xef\xbb\xbf" + sess_bytes)
    assert any("BOM" in err for err in validate_session.validate_single_file(sess_path))

    # Duplicate JSON keys rejected.
    dup_path = tmp_path / "session_dup.json"
    dup_path.write_text(
        '{"session_id": "20261207-090000-cs101-01", "session_id": "20261207-090000-cs101-02"}',
        encoding="utf-8",
    )
    assert any(
        "Duplicate JSON key" in err
        for err in validate_session.validate_single_file(dup_path, file_type="session")
    )


def test_missing_outputs_when_processed_is_rejected(tmp_path: Path) -> None:
    session_dir = tmp_path / "sess_missing_outputs"
    make_fixtures.create_session_fixtures(session_dir, status="processed")
    (session_dir / "summary.json").unlink()

    errors = validate_session.validate_session_dir(session_dir)
    assert any("summary.json" in err for err in errors)


def test_cli_make_fixtures_and_validate_session_utf8(tmp_path: Path) -> None:
    """S3: CLI prints UTF-8 cleanly even when stderr contains Thai error text."""
    session_dir = tmp_path / "cli_session"
    make_res = subprocess.run(
        [sys.executable, str(CONTRACTS_DIR / "make_fixtures.py"), str(session_dir)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert make_res.returncode == 0, make_res.stderr

    val_res = subprocess.run(
        [sys.executable, str(CONTRACTS_DIR / "validate_session.py"), str(session_dir)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert val_res.returncode == 0, val_res.stderr

    # Trigger a Thai error message on stderr to verify UTF-8 pipe encoding (S3).
    thai_err_file = tmp_path / "button_events.jsonl"
    thai_err_file.write_text(
        '{"desk_id": "สมชาย ใจดี", "seq": 1, "received_at": "2026-12-07T09:00:01+07:00"}\n',
        encoding="utf-8",
    )
    bad_res = subprocess.run(
        [sys.executable, str(CONTRACTS_DIR / "validate_session.py"), str(thai_err_file)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert bad_res.returncode == 1
    assert "สมชาย ใจดี" in bad_res.stderr
