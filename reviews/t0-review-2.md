# ผลตรวจ T0 รอบที่ 2 (สัญญาข้อมูล)

**ผู้ตรวจ:** Claude `claude-opus-5-5` (QA/Verifier) · 7 ธ.ค. 2026
**สิ่งที่ตรวจ:** ไฟล์ที่ยังไม่ commit ในสาขา `OmesCT/s6-contracts` (`hackathon/.gitignore`, `hackathon/contracts/**` 26 ไฟล์) หลังแก้ตาม `t0-review.md`

## คำตัดสิน: ไม่ผ่าน (ต้องแก้ 1 ข้อก่อน merge)

- M1, M2, M3, M5, M6 ปิดจริง ทั้งแบบเดิมและแบบใกล้เคียง S1-S10 แก้ครบ ไม่มีเทสต์ถูกลบ ปิด หรือทำให้อ่อนลง และของถูกต้องไม่ถูกปฏิเสธ
- **M4 ยังปิดไม่ครบหนึ่งจุด และเป็นเรื่องสำคัญที่สุด:** กฎตัดช่วงปุ่มใน README §2 ข้อ 5 ขัดกับตัวตรวจ ถ้า `pi/` ทำตาม README ตรงตัว การกดปุ่มในช่วงท้ายคาบไม่กี่วินาทีจะทำให้ upload ได้ 4xx แล้วตาม README §3 คาบนั้นจะไปอยู่ใน `failed/` และไม่ถูกส่งซ้ำ เสียงทั้งคาบหาย (ข้อ R1)
- แก้ R1 ใช้แค่ 1-2 บรรทัดใน README และเทสต์ 1 ข้อ ข้อที่ต้องติดตามอีก 6 ข้อไม่บล็อก merge แต่ F1 กับ F2 เป็นการแก้ README บรรทัดเดียว ควรทำไปพร้อมกัน

## 1. หลักฐาน: รันเกณฑ์เสร็จเอง

ใช้สำเนาที่สะอาด (`git archive HEAD` + ไฟล์ untracked ที่ไม่ถูก ignore) ไว้ใน scratchpad นอก worktree ไม่ได้แตะ `.venv` ของผู้เขียน และลบของชั่วคราวทั้งหมดแล้ว

| คำสั่ง | Windows 11, Python 3.13.17 (venv ใหม่) | Linux (WSL2 Ubuntu, kernel 6.18), Python 3.14.4 |
|---|---|---|
| `pip install -r requirements.txt` | `jsonschema 4.26.0`, `rfc3339-validator 0.1.4`, `pytest 9.2.0` | ใช้ wheel ชุดเดียวกัน (manylinux) |
| `python -m pytest hackathon/contracts -q -p no:cacheprovider -W error` | **47 passed** ไม่มี warning (S3 หายแล้ว) | **47 passed** |
| `make_fixtures.py <dir>` | exit 0 | exit 0 |
| `validate_session.py --stage upload <dir>` | `OK`, exit 0 | `OK`, exit 0 |
| `validate_session.py --stage processed <dir>` | `OK`, exit 0 | `OK`, exit 0 |
| โฟลเดอร์แบบบน Pi (`--status received` แล้วลบ `status.json`) `--stage upload --session-id …` | `OK`, exit 0 (ส่วนแบบ auto ได้ exit 1 `status.json: file is missing` ตามที่ควรเป็น) | - |
| ตัวอย่าง invalid ทั้ง 7 ไฟล์ | ปัดตกทุกไฟล์ และปัดตกด้วยเหตุผลที่ตั้งใจไว้ ไม่ใช่เพราะ parse ไม่ได้ | - |
| สคริปต์ลองโจมตี 53 กรณี (ข้อ 2) | ถูก 52 ผิด 1 | ผลเหมือนกันทุกกรณี |

**ที่ผู้เขียนอ้างไว้ตรงกับที่วัดได้:** 47 ข้อ, ทั้งสอง stage ผ่าน และ README §6 ข้อ 7 จดจุดที่ต่างจาก PLAN ไว้จริง

## 2. M1-M6 ทีละข้อ

| ข้อ | ผล | แบบเดิม | แบบใกล้เคียงที่ลองเพิ่ม |
|---|---|---|---|
| M1 wav ถูกตัดท้าย | **ปิด** | ตัดเหลือ 1,044 ไบต์ → `truncated or mismatched PCM data (header declares 160000 bytes, read 1000 bytes)` | ✅ ปัดตก: ตัด 1 ไบต์, ตัด 1 เฟรม, เหลือแค่ header, data size `0xFFFFFFFF` (arecord ค้าง), data size 0 · ✅ ผ่าน: RIFF size ผิดแต่ data ถูก, มี `LIST` หรือขยะต่อท้าย, `WAVE_FORMAT_EXTENSIBLE` · wav 90 นาที (173 MB) ตรวจใน 0.03 วินาที |
| M2 `ended_at` ไม่ตรงความยาวเสียง | **ปิด** | +2 ชม. → `differs from audio.wav duration 5.000s by more than 2.0s` | ✅ ขอบ +7.0/+3.0 ผ่าน, +7.001/+2.9 และ `ended_at == started_at` ปัดตก, `started_at` มีเศษวินาทีผ่าน · ตรวจทั้งใน `validate_upload` และ `validate_session_dir` |
| M3 ไม่มีตัวตรวจฝั่ง upload | **ปิด** | ไม่มี `status.json` → `validate_upload` และ `--stage upload` ผ่าน | ✅ `X-Session-Id` ว่าง, มี `\n`, ตัวพิมพ์ใหญ่, ไม่ตรง ปัดตก · `confusion.json` หายปัดตก · `transcript.json` เสียไม่กระทบ upload · ดู F3 กรณีไม่ส่ง header |
| M4 รอยต่อปุ่ม → `pi/` | **ไม่ปิด (1 จุด)** | README §2 ครบ 5 หัวข้อที่ขอ (ที่อยู่ไฟล์ `S6_BUTTON_EVENTS`, append+flush, ข้ามบรรทัดสุดท้ายที่ไม่จบ, `seq` ต่อ `desk_id` รีเซ็ตได้, กันซ้ำใน `pi_reader/` ภายใน 10 วินาที, นาฬิกา Pi, สูตร `t_s`) | ✅ รีบูตแล้ว `seq` ซ้ำหลัง 12 วินาทีผ่าน, ซ้ำใน 3 วินาทีปัดตก, CRLF ผ่าน · ❌ **กฎตัดช่วงขัดกับตัวตรวจ** ดู R1 |
| M5 พฤติกรรม Pi เมื่อได้ 4xx | **ปิด** | README:69-71 แยก 200 / 400-422 (`failed/`, ไม่ส่งซ้ำ, body `errors`) / 5xx-เน็ต-timeout (ส่งซ้ำ) และจดความต่างจาก PLAN ไว้ที่ README:172-173 | รหัส 4xx อื่นยังไม่ได้ระบุ ดู F1 |
| M6 `1.0` ในช่องจำนวนเต็ม | **ปิด** | `answer: 1.0` → `1.0 is not of type 'integer'` | ✅ ปัดตก: `answer` `true`/`false`, `count 2.0`, `seq 1.0`/`true` ทั้งใน `confusion.json` และ jsonl, `1e0` ในไฟล์ดิบ, `t_s: true`, `start: false` · ✅ ผ่าน: `t_s: 2` (int ในช่อง number) |

## 3. ข้อบกพร่องที่เหลือ

### ต้องแก้ก่อน merge (1 ข้อ)

**R1. กฎตัดช่วงปุ่มใน README ทำให้ `pi/` สร้าง `t_s` ที่ตัวตรวจปัดตก** · `contracts/README.md:47-48` ขัดกับ `validate_session.py:307` (`t_s <= audio_duration_s`) และ `:200` (ยอมคลาด 2.0 วินาที)
- วิธีทำให้เกิด: เสียง 5.0 วินาที `ended_at = started_at + 6.5` (อยู่ในค่าคลาดเคลื่อน M2) และมีการกดที่ `received_at = started_at + 6.0` ซึ่งผ่านกฎ `started_at <= received_at <= ended_at` ของ README → `validate_upload` คืน `confusion.json.events[0]: t_s (6.0) is outside audio duration [0, 5.000000]`
- ผลกระทบ: บน Pi จริงนาฬิกาตอนหยุดอัด (`ended_at`) มักช้ากว่าความยาวเสียงอยู่แล้ว (buffer ของตัวอัด, นาฬิกา UM2 คลาดจากนาฬิกา Pi) นักศึกษาที่กดปุ่มในไม่กี่วินาทีสุดท้ายจะทำให้ได้ 4xx และตาม README:70 คาบนั้นจะไม่ถูกส่งซ้ำ README ไม่ได้นิยาม `ended_at` ด้วย T3a จึงต้องเดาเอง
- แก้ (README §2 ข้อ 5):
  1. นิยาม `ended_at` = เวลานาฬิกา Pi ตอนเขียนตัวอย่างเสียงสุดท้าย และ `audio_duration_s = nframes / 16000`
  2. เปลี่ยนกฎกรองเป็น "เก็บเฉพาะเหตุการณ์ที่ `0 <= t_s <= audio_duration_s` เมื่อ `t_s = (received_at - started_at).total_seconds()` เหตุการณ์ที่อยู่หลังเสียงจบให้ทิ้ง ห้ามปัดค่า"
  3. เพิ่มเทสต์ที่ `ended_at` เกินความยาวเสียง 1.5 วินาทีแล้วตรวจว่ากฎใหม่ไม่ได้เหตุการณ์ที่ `t_s` เกินความยาวเสียง (หรืออย่างน้อยให้ README อ้างกฎเดียวกับตัวตรวจ)

### ติดตาม (ไม่บล็อก merge)

**F1. 4xx อื่นนอกจาก 400/422 ยังไม่ระบุ** · `README.md:70-71` ถ้า T3a ถือว่า 4xx ทุกตัวเป็นข้อมูลผิดถาวร URL ที่ตั้งผิด (404) หรือ server จำกัดขนาด (413) จะย้ายทุกคาบไป `failed/` · แก้: เติมว่า "เฉพาะ 400 และ 422 ที่ถือว่าผิดถาวร รหัสอื่นทั้งหมดให้ส่งซ้ำตามคิว" (ควรแก้พร้อม R1)

**F2. ไม่ได้บอกวิธีแปลง `course`/`section` เป็นส่วนของ `session_id`** · `README.md:18`, `:162` กับ `schemas/schedule.schema.json` (`course` รับสตริงใดก็ได้ที่มีตัวอักษร) · `schedule.json` ที่มี `"course": "CS 101"` หรือ `"วท101"` ผ่านตัวตรวจ แต่ใช้สร้าง `session_id` ตรงตัวไม่ได้ ถ้า T3a แค่ทำ `lower()` จะได้ 4xx · แก้: กำหนดสูตร เช่น `re.sub(r"[^a-z0-9]", "", course.lower())` ต้องไม่ว่าง หรือบังคับ `course`/`section` ใน schedule เป็น `^[A-Za-z0-9]+$`

**F3. `validate_upload(x_session_id=None)` ข้ามการตรวจ header** · `validate_session.py:600` README:57 บอกว่า header บังคับ แต่ถ้า T1 ส่ง `None` เมื่อไม่มี header ตัวตรวจจะผ่าน · แก้: เขียนใน README §3 ว่า T1 ต้องตอบ 400 เองเมื่อไม่มี header หรือให้ฟังก์ชันรับ `""` แทน `None`

**F4. ค่าคลาดเคลื่อน 2.0 วินาทียังไม่ได้วัดกับคาบ 90 นาทีจริง** · `validate_session.py:21` ถ้าตัวอัดทำ sample หาย (overrun) หลายครั้ง ส่วนต่างอาจเกิน 2 วินาที แล้วคาบนั้นจะไป `failed/` · ให้ T3b วัด `(ended_at - started_at) - nframes/16000` จากการอัด 90 นาทีจริง และให้ T3a รัน `validate_upload` ก่อนส่งแล้วแสดงสถานะ `failed/` ที่ LED/OLED ให้คนเห็น

**F5. คาบที่ไม่มีเสียงพูดเลยสร้าง `transcript.json` ที่ถูกต้องไม่ได้** · `schemas/transcript.schema.json:16` (`minItems: 1`) และ `summary.json` ต้องมี `topics` และควิซ 5 ข้อ · ให้ T1 ตัดสินว่าคาบแบบนี้คงสถานะ `received` และใส่ `error` ใน `status.json` แล้วเขียนไว้ใน README

**F6. วิธี import ตัวตรวจจาก `pipeline/` ยังไม่ได้เขียน** · `contracts/` ไม่มี `__init__.py` แต่ `from contracts.validate_session import validate_upload` ใช้ได้เมื่อรันจาก `hackathon/` (ลองแล้ว) · ให้เติมประโยคนี้ใน README §3

## 4. จุดที่ต่างจาก PLAN.md ข้อ 4 (HTTP 400/422)

**รับได้ในฐานะสัญญา** เพราะ 200 เป็นสัญญาณให้ Pi ลบต้นฉบับ ถ้าตอบ 200 ให้ไฟล์ที่ถูกตัดท้าย เสียงจะหายโดยไม่มีใครรู้ แต่ต้องแก้ R1 และ F1 ก่อน เพราะเมื่อไม่ส่งซ้ำ ตัวตรวจที่ปัดตกของดีจะทำให้เสียงทั้งคาบหาย

**ประโยคที่เสนอให้ใช้แทนช่อง "upload" ในตาราง PLAN.md ข้อ 4** (ผู้ตรวจไม่ได้แก้ PLAN เอง):

> `POST /sessions` แบบ multipart: `session.json`, `audio.wav`, `confusion.json` header `X-Session-Id` ส่งซ้ำได้ ตอบ 200 เมื่อได้รับครบและผ่าน `validate_upload` (รวม upload ซ้ำ) ตอบ 400/422 พร้อม `errors` เมื่อข้อมูลผิดถาวร Pi ไม่ส่งซ้ำและย้ายไป `failed/` รหัสอื่น เน็ตหลุด หรือ timeout ให้ส่งซ้ำ

และแก้เกณฑ์เสร็จของ T3a ในข้อ 6 เป็น "…ลบเสียงบน Pi เมื่อได้ 200, ย้ายไป `failed/` เมื่อได้ 400/422 และลบไฟล์ค้างคิวหรือใน `failed/` เมื่อเกินกำหนด"

## 5. T1, T2, T3a, T4 ใช้ได้โดยไม่ต้องเดาหรือไม่

| งาน | ใช้ได้แล้ว | ยังต้องเดา |
|---|---|---|
| T1 `pipeline/` | `validate_upload`, รหัสตอบกลับและ body, กฎส่งซ้ำตามสถานะ, ขอบเขตเวลา, `make_fixtures.py` ทุกสถานะ | header ไม่มี (F3), วิธี import (F6), คาบไม่มีเสียงพูด (F5) |
| T2 `teams/` | วิธีเรียก, exit code รวมกรณี `sent` แล้ว, ชื่อ env var, `ensure_ascii=False` | ไม่มี (รอ T0b ตามแผน) |
| T3a `pi/` | ที่อยู่ไฟล์ปุ่ม, การอ่านบรรทัดสุดท้ายที่ไม่จบ, สูตร `t_s`, พฤติกรรมเมื่อได้ 200/400/422/5xx, ตรวจของตัวเองด้วย `--stage upload`, ต้องซ่อม header wav หลังไฟดับ | **กฎตัดช่วงและนิยาม `ended_at` (R1)**, 4xx อื่น (F1), สูตร slug ของ `session_id` (F2) |
| T4 `buttons/` | ที่อยู่ไฟล์และสิทธิ์เขียน, append+flush ไม่มี BOM, ความหมายของ `seq` และการรีเซ็ต, กันซ้ำใน `pi_reader/` ภายใน 10 วินาที, ใช้นาฬิกา Pi, รูปแบบ `desk_id` | ไม่มี |

**รอยต่อ `button_events` กับตัวอัดบน Pi:** ฝั่ง T4 ชัดพอแล้ว ส่วนฝั่ง T3a เหลือ R1 เท่านั้น

## 6. ขอบเขตไฟล์และความสะอาด

- **ขอบเขต:** ผ่าน untracked ที่ไม่ถูก ignore มีแค่ `hackathon/.gitignore`, `hackathon/contracts/**` (26 ไฟล์) และ `hackathon/reviews/t0-review.md` ส่วน `git diff HEAD` ว่าง
- **wav/cache:** ผ่าน ไม่มี `*.wav` ที่จะถูก commit ส่วน `.venv/`, `__pycache__/` และ `.pytest_cache/` ถูก ignore (`git check-ignore -v` ได้ `hackathon/.gitignore:7:*.wav`, `:10:.venv/`, `:14:__pycache__/`) และ `hackathon/contracts/.omc/` ถูก ignore ด้วย `.gitignore:1:.omc/` ที่รากรีโป
- **ความลับ/ข้อมูลส่วนบุคคล:** ผ่าน ไม่พบ key, token หรือ URL จริง README มีแค่ชื่อ env var ส่วนชื่อคน (`สมชาย ใจดี`) มีเฉพาะในเทสต์ที่ตรวจว่าต้องถูกปัดตก
- **TODO/เทสต์ที่ปิด:** ผ่าน ไม่พบ `TODO`, `FIXME`, `skip`, `xfail` เทสต์เพิ่มจาก 38 เป็น 47 ข้อ และทุกเรื่องที่เคยมีเทสต์ยังมีอยู่
- **Windows/Linux:** ผ่านทั้งสองระบบ (ตารางข้อ 1)

## ตรวจไม่ได้

- **Python 3.11:** เครื่องนี้มีแค่ 3.13 (Windows) และ 3.14 (WSL) README:104 เขียนไว้แล้วว่า 3.11 อ่าน `WAVE_FORMAT_EXTENSIBLE` ไม่ได้ ให้ T3b ตรวจกับไฟล์จริงจาก UM2
- **Raspberry Pi จริงและการอัด 90 นาที:** ยังไม่มีเครื่อง (F4)
