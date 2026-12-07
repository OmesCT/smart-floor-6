"""CLI and library validator for Smart Floor 6 data contracts."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import re
import sys
from typing import Any
import wave

from jsonschema import Draft202012Validator, validators

SCHEMAS_DIR = Path(__file__).resolve().parent / "schemas"
BKK_TZ = timezone(timedelta(hours=7))

# Named validation tolerances (documented in README.md).
DURATION_TOLERANCE_S = 2.0
TIMESTAMP_TAIL_TOLERANCE_S = 1.0
BUTTON_DEDUP_WINDOW_S = 10.0

SESSION_ID_RE = re.compile(r"^[0-9]{8}-[0-9]{6}-[a-z0-9]+-[a-z0-9]+$")
DESK_ID_RE = re.compile(r"^desk-[0-9]{2,3}$")
HHMM_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
SCHEDULE_CODE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _-]*$")
BKK_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?\+07:00$")

# Strict JSON Schema validator that rejects float values like 1.0 and bools for integer fields.
StrictDraft202012Validator = validators.extend(
    Draft202012Validator,
    type_checker=Draft202012Validator.TYPE_CHECKER.redefine(
        "integer",
        lambda _checker, instance: isinstance(instance, int) and not isinstance(instance, bool),
    ),
)

SCHEMA_FILES: dict[str, str] = {
    "schedule": "schedule.schema.json",
    "session": "session.schema.json",
    "button_event": "button_event.schema.json",
    "confusion": "confusion.schema.json",
    "transcript": "transcript.schema.json",
    "summary": "summary.schema.json",
    "status": "session_status.schema.json",
}

FILENAME_TO_TYPE: dict[str, str] = {
    "schedule.json": "schedule",
    "session.json": "session",
    "button_events.jsonl": "button_events",
    "confusion.json": "confusion",
    "transcript.json": "transcript",
    "summary.json": "summary",
    "status.json": "status",
    "audio.wav": "wav",
}


def _reject_non_finite(token: str) -> Any:
    raise ValueError(f"Non-standard JSON constant {token!r} is not allowed")


def _no_duplicate_keys_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON key: {key!r}")
        obj[key] = value
    return obj


def _parse_json_text(raw: str) -> Any:
    return json.loads(
        raw,
        parse_constant=_reject_non_finite,
        object_pairs_hook=_no_duplicate_keys_hook,
    )


def _load_json(path: Path, *, allow_bom: bool = False) -> Any:
    raw_bytes = path.read_bytes()
    if not allow_bom and raw_bytes.startswith(b"\xef\xbb\xbf"):
        raise ValueError("UTF-8 BOM is not allowed (save as UTF-8 without BOM)")
    encoding = "utf-8-sig" if allow_bom else "utf-8"
    return _parse_json_text(raw_bytes.decode(encoding))


def load_schema(schema_key: str) -> dict[str, Any]:
    filename = SCHEMA_FILES[schema_key]
    return _load_json(SCHEMAS_DIR / filename)


def _format_error_path(error: Any) -> str:
    if not error.absolute_path:
        return "<root>"
    return ".".join(str(part) for part in error.absolute_path)


def validate_against_schema(data: Any, schema_key: str, source_label: str) -> list[str]:
    schema = load_schema(schema_key)
    validator = StrictDraft202012Validator(
        schema,
        format_checker=StrictDraft202012Validator.FORMAT_CHECKER,
    )
    errors = sorted(validator.iter_errors(data), key=lambda err: list(err.absolute_path))
    return [
        f"{source_label} [{_format_error_path(err)}]: {err.message}"
        for err in errors
    ]


def _parse_bkk_datetime(value: str, label: str) -> tuple[datetime | None, list[str]]:
    if not BKK_ISO_RE.fullmatch(value):
        return None, [f"{label}: must be ISO 8601 with +07:00 offset and no trailing whitespace"]
    try:
        dt = datetime.fromisoformat(value)
    except ValueError as exc:
        return None, [f"{label}: invalid ISO 8601 datetime ({exc})"]
    if dt.utcoffset() != timedelta(hours=7):
        return None, [f"{label}: timezone offset must be +07:00, got {dt.utcoffset()}"]
    return dt, []


def _check_fullmatch(pattern: re.Pattern[str], value: str, label: str, description: str) -> list[str]:
    if not pattern.fullmatch(value):
        return [f"{label}: invalid {description} ({value!r})"]
    return []


def _ensure_finite_numbers(value: Any, path: str = "<root>") -> list[str]:
    if isinstance(value, float) and not math.isfinite(value):
        return [f"{path}: non-finite float is not allowed"]
    if isinstance(value, dict):
        errors: list[str] = []
        for k, v in value.items():
            errors.extend(_ensure_finite_numbers(v, f"{path}.{k}"))
        return errors
    if isinstance(value, list):
        errors = []
        for idx, item in enumerate(value):
            errors.extend(_ensure_finite_numbers(item, f"{path}[{idx}]"))
        return errors
    return []


def slugify_session_part(value: str) -> str:
    """Normalize course or section into lowercase ASCII alphanumeric slug for session_id."""
    return re.sub(r"[^a-z0-9]", "", value.lower())


def make_session_id(started_at: datetime, course: str, section: str) -> str:
    """Build canonical session_id YYYYMMDD-HHMMSS-<course>-<section> from started_at."""
    if started_at.utcoffset() != timedelta(hours=7):
        raise ValueError("started_at must have +07:00 timezone offset")
    course_slug = slugify_session_part(course)
    section_slug = slugify_session_part(section)
    if not course_slug or not section_slug:
        raise ValueError("course and section must contain at least one ASCII alphanumeric character")
    return f"{started_at:%Y%m%d-%H%M%S}-{course_slug}-{section_slug}"


def validate_schedule_data(data: Any, label: str = "schedule.json") -> list[str]:
    errors = validate_against_schema(data, "schedule", label)
    if errors:
        return errors

    by_day: dict[str, list[tuple[str, str, int]]] = {}
    for idx, entry in enumerate(data):
        start = entry["start"]
        end = entry["end"]
        errors.extend(_check_fullmatch(HHMM_RE, start, f"{label}[{idx}].start", "HH:MM time"))
        errors.extend(_check_fullmatch(HHMM_RE, end, f"{label}[{idx}].end", "HH:MM time"))
        errors.extend(
            _check_fullmatch(SCHEDULE_CODE_RE, entry["course"], f"{label}[{idx}].course", "course code")
        )
        errors.extend(
            _check_fullmatch(SCHEDULE_CODE_RE, entry["section"], f"{label}[{idx}].section", "section code")
        )
        if not slugify_session_part(entry["course"]):
            errors.append(f"{label}[{idx}].course: produces empty session_id slug")
        if not slugify_session_part(entry["section"]):
            errors.append(f"{label}[{idx}].section: produces empty session_id slug")
        if start >= end:
            errors.append(
                f"{label} [{idx}]: start ({start}) must be earlier than end ({end})"
            )
        by_day.setdefault(entry["day"], []).append((start, end, idx))

    for day, slots in by_day.items():
        slots_sorted = sorted(slots, key=lambda item: (item[0], item[1]))
        for (prev_start, prev_end, prev_idx), (curr_start, curr_end, curr_idx) in zip(
            slots_sorted, slots_sorted[1:]
        ):
            if curr_start < prev_end:
                errors.append(
                    f"{label} [{curr_idx}]: schedule slot ({day} {curr_start}-{curr_end}) "
                    f"overlaps with [{prev_idx}] ({prev_start}-{prev_end})"
                )
    return errors


def validate_session_data(
    data: Any,
    label: str = "session.json",
    audio_duration_s: float | None = None,
) -> list[str]:
    errors = validate_against_schema(data, "session", label)
    if errors:
        return errors

    errors.extend(_check_fullmatch(SESSION_ID_RE, data["session_id"], f"{label}.session_id", "session_id"))
    started_dt, err_start = _parse_bkk_datetime(data["started_at"], f"{label}.started_at")
    ended_dt, err_end = _parse_bkk_datetime(data["ended_at"], f"{label}.ended_at")
    errors.extend(err_start)
    errors.extend(err_end)

    if started_dt is not None and ended_dt is not None:
        if started_dt > ended_dt:
            errors.append(
                f"{label}: started_at ({data['started_at']}) must not be after ended_at ({data['ended_at']})"
            )
        elif audio_duration_s is not None:
            recorded_s = (ended_dt - started_dt).total_seconds()
            if abs(recorded_s - audio_duration_s) > DURATION_TOLERANCE_S:
                errors.append(
                    f"{label}: (ended_at - started_at) is {recorded_s:.3f}s, which differs from "
                    f"audio.wav duration {audio_duration_s:.3f}s by more than {DURATION_TOLERANCE_S:.1f}s"
                )
    return errors


def validate_button_events_file(path: Path) -> list[str]:
    try:
        raw_bytes = path.read_bytes()
    except OSError as exc:
        return [f"{path.name}: failed to read file ({exc})"]
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        return [f"{path.name}: UTF-8 BOM is not allowed (save as UTF-8 without BOM)"]
    try:
        content = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        return [f"{path.name}: failed to decode UTF-8 ({exc})"]

    lines = content.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]

    errors: list[str] = []
    prev_dt: datetime | None = None
    last_seen_by_desk: dict[str, tuple[int, datetime]] = {}

    for line_no, raw_line in enumerate(lines, start=1):
        label = f"{path.name}:{line_no}"
        if not raw_line.strip():
            errors.append(f"{label}: blank line is not allowed in JSONL")
            continue
        try:
            item = _parse_json_text(raw_line)
        except (json.JSONDecodeError, ValueError) as exc:
            errors.append(f"{label}: invalid JSON ({exc})")
            continue
        line_errors = validate_against_schema(item, "button_event", label)
        if line_errors:
            errors.extend(line_errors)
            continue

        errors.extend(_check_fullmatch(DESK_ID_RE, item["desk_id"], f"{label}.desk_id", "desk_id"))
        dt, tz_errors = _parse_bkk_datetime(item["received_at"], f"{label}.received_at")
        errors.extend(tz_errors)
        if dt is None:
            continue

        if prev_dt is not None and dt < prev_dt:
            errors.append(
                f"{label}.received_at: timestamp ({item['received_at']}) precedes previous event"
            )
        prev_dt = dt

        desk_id = item["desk_id"]
        seq = item["seq"]
        if desk_id in last_seen_by_desk:
            prev_seq, prev_desk_dt = last_seen_by_desk[desk_id]
            if seq == prev_seq and (dt - prev_desk_dt).total_seconds() <= BUTTON_DEDUP_WINDOW_S:
                errors.append(
                    f"{label}: duplicate ({desk_id!r}, seq={seq}) within {BUTTON_DEDUP_WINDOW_S:.0f}s retry window"
                )
        last_seen_by_desk[desk_id] = (seq, dt)
    return errors


def validate_confusion_data(
    data: Any,
    label: str = "confusion.json",
    expected_session_id: str | None = None,
    audio_duration_s: float | None = None,
) -> list[str]:
    errors = validate_against_schema(data, "confusion", label)
    if errors:
        return errors
    errors.extend(_ensure_finite_numbers(data, label))
    if errors:
        return errors

    session_id = data["session_id"]
    errors.extend(_check_fullmatch(SESSION_ID_RE, session_id, f"{label}.session_id", "session_id"))
    if expected_session_id is not None and session_id != expected_session_id:
        errors.append(
            f"{label}: session_id ({session_id!r}) does not match session.json ({expected_session_id!r})"
        )

    prev_t_s: float | None = None
    last_seen_by_desk: dict[str, tuple[int, float]] = {}

    for idx, event in enumerate(data["events"]):
        ev_label = f"{label}.events[{idx}]"
        errors.extend(
            _check_fullmatch(SESSION_ID_RE, event["session_id"], f"{ev_label}.session_id", "session_id")
        )
        errors.extend(_check_fullmatch(DESK_ID_RE, event["desk_id"], f"{ev_label}.desk_id", "desk_id"))

        if event["session_id"] != session_id:
            errors.append(
                f"{ev_label}: session_id ({event['session_id']!r}) does not match {session_id!r}"
            )
        if expected_session_id is not None and event["session_id"] != expected_session_id:
            errors.append(
                f"{ev_label}: session_id ({event['session_id']!r}) does not match session.json ({expected_session_id!r})"
            )

        t_s = event["t_s"]
        if audio_duration_s is not None and not (0.0 <= t_s <= audio_duration_s):
            errors.append(
                f"{ev_label}: t_s ({t_s}) is outside audio duration [0, {audio_duration_s:.6f}]"
            )
        if prev_t_s is not None and t_s < prev_t_s:
            errors.append(
                f"{ev_label}: events are not sorted by t_s ({t_s} < {prev_t_s})"
            )
        prev_t_s = t_s

        desk_id = event["desk_id"]
        seq = event["seq"]
        if desk_id in last_seen_by_desk:
            prev_seq, prev_desk_t = last_seen_by_desk[desk_id]
            if seq == prev_seq and (t_s - prev_desk_t) <= BUTTON_DEDUP_WINDOW_S:
                errors.append(
                    f"{ev_label}: duplicate ({desk_id!r}, seq={seq}) within {BUTTON_DEDUP_WINDOW_S:.0f}s window"
                )
        last_seen_by_desk[desk_id] = (seq, t_s)
    return errors


def validate_transcript_data(
    data: Any,
    label: str = "transcript.json",
    expected_session_id: str | None = None,
    audio_duration_s: float | None = None,
) -> list[str]:
    errors = validate_against_schema(data, "transcript", label)
    if errors:
        return errors
    errors.extend(_ensure_finite_numbers(data, label))
    if errors:
        return errors

    errors.extend(_check_fullmatch(SESSION_ID_RE, data["session_id"], f"{label}.session_id", "session_id"))
    if expected_session_id is not None and data["session_id"] != expected_session_id:
        errors.append(
            f"{label}: session_id ({data['session_id']!r}) does not match session.json ({expected_session_id!r})"
        )

    prev_start: float | None = None
    prev_end: float | None = None
    for idx, seg in enumerate(data["segments"]):
        start = seg["start"]
        end = seg["end"]
        if start >= end:
            errors.append(
                f"{label}.segments[{idx}]: start ({start}) must be less than end ({end})"
            )
        if audio_duration_s is not None:
            if start >= audio_duration_s:
                errors.append(
                    f"{label}.segments[{idx}]: start ({start}) must be less than audio duration ({audio_duration_s:.3f}s)"
                )
            if end > audio_duration_s + TIMESTAMP_TAIL_TOLERANCE_S:
                errors.append(
                    f"{label}.segments[{idx}]: end ({end}) exceeds audio duration + {TIMESTAMP_TAIL_TOLERANCE_S:.1f}s "
                    f"({audio_duration_s + TIMESTAMP_TAIL_TOLERANCE_S:.3f}s)"
                )
        if prev_start is not None:
            if start < prev_start or (start == prev_start and prev_end is not None and end < prev_end):
                errors.append(
                    f"{label}.segments[{idx}]: segments are not sorted chronologically "
                    f"(({start}, {end}) follows ({prev_start}, {prev_end}))"
                )
        prev_start, prev_end = start, end
    return errors


def validate_summary_data(
    data: Any,
    label: str = "summary.json",
    expected_session_id: str | None = None,
    audio_duration_s: float | None = None,
) -> list[str]:
    errors = validate_against_schema(data, "summary", label)
    if errors:
        return errors
    errors.extend(_ensure_finite_numbers(data, label))
    if errors:
        return errors

    errors.extend(_check_fullmatch(SESSION_ID_RE, data["session_id"], f"{label}.session_id", "session_id"))
    if expected_session_id is not None and data["session_id"] != expected_session_id:
        errors.append(
            f"{label}: session_id ({data['session_id']!r}) does not match session.json ({expected_session_id!r})"
        )

    if audio_duration_s is not None:
        for idx, topic in enumerate(data["topics"]):
            if topic["start"] >= audio_duration_s:
                errors.append(
                    f"{label}.topics[{idx}]: start ({topic['start']}) must be less than audio duration ({audio_duration_s:.3f}s)"
                )

    prev_start: float | None = None
    for idx, peak in enumerate(data["confusion_peaks"]):
        start = peak["start"]
        end = peak["end"]
        if start >= end:
            errors.append(
                f"{label}.confusion_peaks[{idx}]: start ({start}) must be less than end ({end})"
            )
        if audio_duration_s is not None:
            if start >= audio_duration_s:
                errors.append(
                    f"{label}.confusion_peaks[{idx}]: start ({start}) must be less than audio duration ({audio_duration_s:.3f}s)"
                )
            if end > audio_duration_s + TIMESTAMP_TAIL_TOLERANCE_S:
                errors.append(
                    f"{label}.confusion_peaks[{idx}]: end ({end}) exceeds audio duration + {TIMESTAMP_TAIL_TOLERANCE_S:.1f}s "
                    f"({audio_duration_s + TIMESTAMP_TAIL_TOLERANCE_S:.3f}s)"
                )
        if prev_start is not None and start < prev_start:
            errors.append(
                f"{label}.confusion_peaks[{idx}]: peaks are not sorted chronologically ({start} < {prev_start})"
            )
        prev_start = start
    return errors


def validate_status_data(
    data: Any,
    label: str = "status.json",
    expected_session_id: str | None = None,
) -> list[str]:
    errors = validate_against_schema(data, "status", label)
    if errors:
        return errors

    errors.extend(_check_fullmatch(SESSION_ID_RE, data["session_id"], f"{label}.session_id", "session_id"))
    if expected_session_id is not None and data["session_id"] != expected_session_id:
        errors.append(
            f"{label}: session_id ({data['session_id']!r}) does not match session.json ({expected_session_id!r})"
        )

    parsed_ts: dict[str, datetime | None] = {}
    for ts_field in ("updated_at", "received_at", "processed_at", "sent_at"):
        val = data.get(ts_field)
        if val is not None:
            dt, tz_errors = _parse_bkk_datetime(val, f"{label}.{ts_field}")
            errors.extend(tz_errors)
            parsed_ts[ts_field] = dt
        else:
            parsed_ts[ts_field] = None

    status = data["status"]
    received_at = parsed_ts["received_at"]
    processed_at = parsed_ts["processed_at"]
    sent_at = parsed_ts["sent_at"]
    updated_at = parsed_ts["updated_at"]

    if status == "received":
        if processed_at is not None:
            errors.append(f"{label}: processed_at must be null when status is 'received'")
        if sent_at is not None:
            errors.append(f"{label}: sent_at must be null when status is 'received'")
    elif status == "processed":
        if processed_at is None:
            errors.append(f"{label}: processed_at is required when status is 'processed'")
        if sent_at is not None:
            errors.append(f"{label}: sent_at must be null when status is 'processed'")
    elif status == "sent":
        if processed_at is None:
            errors.append(f"{label}: processed_at is required when status is 'sent'")
        if sent_at is None:
            errors.append(f"{label}: sent_at is required when status is 'sent'")

    if received_at is not None and processed_at is not None and processed_at < received_at:
        errors.append(f"{label}: processed_at must not precede received_at")
    if processed_at is not None and sent_at is not None and sent_at < processed_at:
        errors.append(f"{label}: sent_at must not precede processed_at")
    if updated_at is not None:
        milestones = [dt for dt in (received_at, processed_at, sent_at) if dt is not None]
        if milestones and updated_at < max(milestones):
            errors.append(f"{label}: updated_at must not precede milestone timestamps")

    return errors


def validate_wav_file(path: Path) -> tuple[float | None, list[str]]:
    if not path.is_file():
        return None, [f"{path.name}: file is missing"]
    try:
        with wave.open(str(path), "rb") as wf:
            channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            framerate = wf.getframerate()
            comptype = wf.getcomptype()
            nframes = wf.getnframes()

            errors: list[str] = []
            if channels != 1:
                errors.append(f"{path.name}: expected 1 channel (mono), got {channels}")
            if sampwidth != 2:
                errors.append(f"{path.name}: expected 16-bit PCM (sampwidth=2), got sampwidth={sampwidth}")
            if framerate != 16000:
                errors.append(f"{path.name}: expected 16000 Hz sample rate, got {framerate} Hz")
            if comptype != "NONE":
                errors.append(f"{path.name}: expected uncompressed PCM ('NONE'), got {comptype!r}")
            if nframes <= 0:
                errors.append(f"{path.name}: audio must contain at least 1 frame, got {nframes}")

            if errors:
                return None, errors

            expected_bytes = nframes * channels * sampwidth
            read_bytes = 0
            chunk_frames = 65536
            while True:
                chunk = wf.readframes(chunk_frames)
                if not chunk:
                    break
                read_bytes += len(chunk)

            if read_bytes != expected_bytes:
                return None, [
                    f"{path.name}: truncated or mismatched PCM data "
                    f"(header declares {expected_bytes} bytes, read {read_bytes} bytes)"
                ]
    except (wave.Error, EOFError, OSError) as exc:
        return None, [f"{path.name}: invalid WAV file ({exc})"]

    return nframes / framerate, []


def _load_and_validate_json_file(
    path: Path, validator_fn: Any, *, allow_bom: bool = False, **kwargs: Any
) -> tuple[Any, list[str]]:
    if not path.is_file():
        return None, [f"{path.name}: file is missing"]
    try:
        data = _load_json(path, allow_bom=allow_bom)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        return None, [f"{path.name}: failed to load JSON ({exc})"]
    return data, validator_fn(data, label=path.name, **kwargs)


def validate_single_file(path: Path, file_type: str | None = None) -> list[str]:
    if not path.is_file():
        return [f"{path}: file not found"]

    resolved_type = file_type or FILENAME_TO_TYPE.get(path.name)
    if resolved_type is None:
        return [f"{path}: cannot infer file type from filename; pass --type"]

    if resolved_type == "button_events":
        return validate_button_events_file(path)
    if resolved_type == "wav":
        _, errors = validate_wav_file(path)
        return errors

    dispatch = {
        "schedule": validate_schedule_data,
        "session": validate_session_data,
        "confusion": validate_confusion_data,
        "transcript": validate_transcript_data,
        "summary": validate_summary_data,
        "status": validate_status_data,
    }
    validator_fn = dispatch[resolved_type]
    _, errors = _load_and_validate_json_file(
        path,
        validator_fn,
        allow_bom=(resolved_type == "schedule"),
    )
    return errors


def _validate_upload_core(
    session_dir: Path,
    x_session_id: str | None = None,
    *,
    require_header: bool = False,
) -> tuple[str | None, float | None, list[str]]:
    """Validate the 3 upload artifacts (session.json, audio.wav, confusion.json) and X-Session-Id."""
    errors: list[str] = []

    audio_duration_s, wav_errors = validate_wav_file(session_dir / "audio.wav")
    errors.extend(wav_errors)

    session_data, session_errors = _load_and_validate_json_file(
        session_dir / "session.json",
        validate_session_data,
        audio_duration_s=audio_duration_s,
    )
    errors.extend(session_errors)

    expected_session_id = (
        session_data.get("session_id")
        if isinstance(session_data, dict) and isinstance(session_data.get("session_id"), str)
        else None
    )

    if require_header and (x_session_id is None or x_session_id == ""):
        errors.append("X-Session-Id: header is required")
    elif x_session_id is not None:
        errors.extend(_check_fullmatch(SESSION_ID_RE, x_session_id, "X-Session-Id", "session_id"))
        if expected_session_id is not None and x_session_id != expected_session_id:
            errors.append(
                f"X-Session-Id ({x_session_id!r}) does not match session.json ({expected_session_id!r})"
            )

    _, confusion_errors = _load_and_validate_json_file(
        session_dir / "confusion.json",
        validate_confusion_data,
        expected_session_id=expected_session_id,
        audio_duration_s=audio_duration_s,
    )
    errors.extend(confusion_errors)

    return expected_session_id, audio_duration_s, errors


def validate_upload(
    session_dir: Path,
    x_session_id: str | None,
    *,
    require_header: bool = True,
) -> list[str]:
    """Validate an upload payload directory (session.json, audio.wav, confusion.json).

    By default require_header=True, so passing x_session_id=None or "" fails validation.
    """
    if not session_dir.is_dir():
        return [f"{session_dir}: session directory does not exist"]
    _, _, errors = _validate_upload_core(
        session_dir, x_session_id=x_session_id, require_header=require_header
    )
    return errors


def validate_session_dir(
    session_dir: Path,
    require_complete: bool = False,
    x_session_id: str | None = None,
) -> list[str]:
    if not session_dir.is_dir():
        return [f"{session_dir}: session directory does not exist"]

    expected_session_id, audio_duration_s, errors = _validate_upload_core(
        session_dir, x_session_id=x_session_id
    )

    status_data, status_errors = _load_and_validate_json_file(
        session_dir / "status.json",
        validate_status_data,
        expected_session_id=expected_session_id,
    )
    errors.extend(status_errors)

    status_value = (
        status_data.get("status")
        if isinstance(status_data, dict) and isinstance(status_data.get("status"), str)
        else None
    )
    need_outputs = require_complete or status_value in ("processed", "sent")

    transcript_path = session_dir / "transcript.json"
    if transcript_path.exists() or need_outputs:
        _, transcript_errors = _load_and_validate_json_file(
            transcript_path,
            validate_transcript_data,
            expected_session_id=expected_session_id,
            audio_duration_s=audio_duration_s,
        )
        errors.extend(transcript_errors)

    summary_path = session_dir / "summary.json"
    if summary_path.exists() or need_outputs:
        _, summary_errors = _load_and_validate_json_file(
            summary_path,
            validate_summary_data,
            expected_session_id=expected_session_id,
            audio_duration_s=audio_duration_s,
        )
        errors.extend(summary_errors)

    return errors


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate a Smart Floor 6 session directory or individual contract file."
    )
    parser.add_argument(
        "target",
        type=Path,
        help="Path to a session directory or a contract file.",
    )
    parser.add_argument(
        "--type",
        dest="file_type",
        choices=[
            "schedule",
            "session",
            "button_events",
            "confusion",
            "transcript",
            "summary",
            "status",
            "wav",
        ],
        help="Explicit contract type when validating a single file.",
    )
    parser.add_argument(
        "--stage",
        choices=["auto", "upload", "processed"],
        default="auto",
        help="Validation stage for a session directory: upload (3 upload files), processed (all 6 files), or auto (status-based).",
    )
    parser.add_argument(
        "--session-id",
        dest="x_session_id",
        help="Optional X-Session-Id header value to check against session.json.",
    )
    parser.add_argument(
        "--complete",
        action="store_true",
        help="Alias for requiring transcript.json and summary.json even if status.json is 'received'.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = build_parser()
    args = parser.parse_args(argv)
    target: Path = args.target

    if target.is_dir():
        if args.file_type is not None:
            print("ERROR: --type cannot be used when target is a directory", file=sys.stderr)
            return 2
        if args.stage == "upload":
            if args.complete:
                print("ERROR: --complete cannot be combined with --stage upload", file=sys.stderr)
                return 2
            errors = validate_upload(
                target,
                args.x_session_id,
                require_header=(args.x_session_id is not None),
            )
        elif args.stage == "processed":
            errors = validate_session_dir(
                target, require_complete=True, x_session_id=args.x_session_id
            )
        else:
            errors = validate_session_dir(
                target, require_complete=args.complete, x_session_id=args.x_session_id
            )
    else:
        errors = validate_single_file(target, file_type=args.file_type)

    if errors:
        print(f"INVALID ({len(errors)} error(s)):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"OK: {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
