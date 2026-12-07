"""Generate synthetic Smart Floor 6 contract fixtures (including short audio.wav)."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import struct
import sys
import wave

BKK_TZ = timezone(timedelta(hours=7))
SAMPLE_RATE = 16000
CHANNELS = 1
SAMPLE_WIDTH = 2  # 16-bit PCM


def write_synthetic_wav(
    path: Path,
    duration_s: float = 5.0,
    freq_hz: float = 440.0,
    amplitude: float = 0.25,
) -> None:
    """Write a synthetic 16 kHz mono 16-bit PCM WAV file."""
    if duration_s <= 0:
        raise ValueError("duration_s must be positive")
    total_frames = int(round(duration_s * SAMPLE_RATE))
    peak = int(32767 * amplitude)

    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(SAMPLE_WIDTH)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for i in range(total_frames):
            t = i / SAMPLE_RATE
            # Simple tone with short silence tail so VAD/duration tests behave naturally.
            sample = int(peak * math.sin(2.0 * math.pi * freq_hz * t)) if t < duration_s * 0.85 else 0
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))


def _write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def create_session_fixtures(
    dest_dir: Path,
    session_id: str = "20261207-090000-cs101-01",
    duration_s: float = 5.0,
    status: str = "processed",
    course: str = "CS101",
    section: str = "1",
) -> Path:
    """Create a complete synthetic session directory with audio.wav at dest_dir."""
    if status not in ("received", "processed", "sent"):
        raise ValueError(f"Unsupported status: {status!r}")
    if duration_s < 4.0:
        raise ValueError("duration_s must be at least 4.0 seconds for sample timestamps")

    dest_dir.mkdir(parents=True, exist_ok=True)

    started_dt = datetime(2026, 12, 7, 9, 0, 0, tzinfo=BKK_TZ)
    ended_dt = started_dt + timedelta(seconds=duration_s)
    received_dt = ended_dt + timedelta(seconds=5)
    processed_dt = ended_dt + timedelta(seconds=20)
    sent_dt = ended_dt + timedelta(seconds=25)

    write_synthetic_wav(dest_dir / "audio.wav", duration_s=duration_s)

    _write_json(
        dest_dir / "session.json",
        {
            "session_id": session_id,
            "course": course,
            "section": section,
            "started_at": started_dt.isoformat(),
            "ended_at": ended_dt.isoformat(),
        },
    )

    _write_json(
        dest_dir / "confusion.json",
        {
            "session_id": session_id,
            "events": [
                {
                    "session_id": session_id,
                    "t_s": round(duration_s * 0.4, 2),
                    "desk_id": "desk-01",
                    "seq": 1,
                },
                {
                    "session_id": session_id,
                    "t_s": round(duration_s * 0.46, 2),
                    "desk_id": "desk-03",
                    "seq": 1,
                },
            ],
        },
    )

    status_payload: dict[str, object] = {
        "session_id": session_id,
        "status": status,
        "updated_at": (
            sent_dt if status == "sent" else processed_dt if status == "processed" else received_dt
        ).isoformat(),
        "received_at": received_dt.isoformat(),
        "processed_at": processed_dt.isoformat() if status in ("processed", "sent") else None,
        "sent_at": sent_dt.isoformat() if status == "sent" else None,
        "error": None,
    }
    _write_json(dest_dir / "status.json", status_payload)

    if status in ("processed", "sent"):
        _write_json(
            dest_dir / "transcript.json",
            {
                "session_id": session_id,
                "segments": [
                    {
                        "start": 0.0,
                        "end": round(duration_s * 0.35, 2),
                        "text": "สวัสดีครับ วันนี้เราจะทบทวนเรื่องโครงสร้างข้อมูลแบบคิวและสแตก",
                    },
                    {
                        "start": round(duration_s * 0.38, 2),
                        "end": round(duration_s * 0.85, 2),
                        "text": "สังเกตว่า Queue ใช้หลักการ FIFO คือเข้าก่อนออกก่อน ส่วน Stack ใช้ LIFO",
                    },
                ],
            },
        )

        _write_json(
            dest_dir / "summary.json",
            {
                "session_id": session_id,
                "topics": [
                    {
                        "title": "เปรียบเทียบ Stack และ Queue",
                        "start": 0.0,
                        "points": [
                            "Stack ทำงานแบบ LIFO (Last-In, First-Out)",
                            "Queue ทำงานแบบ FIFO (First-In, First-Out)",
                        ],
                    }
                ],
                "terms": [
                    {
                        "term": "FIFO",
                        "meaning": "โครงสร้างข้อมูลที่นำสมาชิกที่เข้ามาก่อนออกไปประมวลผลก่อน",
                    },
                    {
                        "term": "LIFO",
                        "meaning": "โครงสร้างข้อมูลที่นำสมาชิกที่เข้ามาหลังสุดออกไปประมวลผลก่อน",
                    },
                ],
                "quiz": [
                    {
                        "question": "โครงสร้างข้อมูลแบบ Queue ใช้หลักการใดในการนำข้อมูลออก",
                        "choices": ["FIFO", "LIFO", "Random", "Priority Only"],
                        "answer": 0,
                    },
                    {
                        "question": "โครงสร้างข้อมูลแบบ Stack ใช้หลักการใด",
                        "choices": ["FIFO", "LIFO", "Round Robin", "Hash"],
                        "answer": 1,
                    },
                    {
                        "question": "การเพิ่มข้อมูลลงท้ายของ Queue มักเรียกว่าอะไร",
                        "choices": ["Pop", "Peek", "Enqueue", "Push"],
                        "answer": 2,
                    },
                    {
                        "question": "การนำข้อมูลออกจากด้านบนสุดของ Stack เรียกว่าอะไร",
                        "choices": ["Enqueue", "Dequeue", "Insert", "Pop"],
                        "answer": 3,
                    },
                    {
                        "question": "ข้อใดเหมาะกับการใช้ Queue มากที่สุด",
                        "choices": [
                            "การจัดลำดับคิวงานพิมพ์เอกสาร",
                            "การย้อนกลับประวัติการกด Undo",
                            "การตรวจสอบวงเล็บเปิด-ปิด",
                            "การเก็บ call stack ของฟังก์ชัน",
                        ],
                        "answer": 0,
                    },
                ],
                "confusion_peaks": [
                    {
                        "start": round(duration_s * 0.35, 2),
                        "end": round(duration_s * 0.6, 2),
                        "count": 2,
                        "explanation": "นักศึกษาอาจสับสนระหว่างลำดับเข้า-ออกของ FIFO กับ LIFO",
                    }
                ],
            },
        )

    return dest_dir


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate a complete synthetic Smart Floor 6 session fixture directory."
    )
    parser.add_argument(
        "dest_dir",
        type=Path,
        help="Target directory where session files (including synthetic audio.wav) will be written.",
    )
    parser.add_argument(
        "--session-id",
        default="20261207-090000-cs101-01",
        help="Synthetic session_id to embed across all generated files.",
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=5.0,
        help="Duration in seconds for synthetic audio.wav (minimum 4.0).",
    )
    parser.add_argument(
        "--status",
        choices=["received", "processed", "sent"],
        default="processed",
        help="Session lifecycle state to generate.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = build_parser()
    args = parser.parse_args(argv)
    out = create_session_fixtures(
        args.dest_dir,
        session_id=args.session_id,
        duration_s=args.duration,
        status=args.status,
    )
    print(f"Generated synthetic session fixtures in: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
