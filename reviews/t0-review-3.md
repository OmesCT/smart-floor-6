# ผลตรวจ T0 รอบที่ 3 (สัญญาข้อมูล)

**ผู้ตรวจ:** Claude `claude-opus-5-5` (QA/Verifier) · 7 ธ.ค. 2026
**สิ่งที่ตรวจ:** ไฟล์ที่ยังไม่ commit ในสาขา `OmesCT/s6-contracts` (`hackathon/contracts/**`) หลังแก้ R1, F1, F2, F3, F6 ตาม `t0-review-2.md` และ `PLAN.md` ของสาขารวม (`pomfret`, อ่านอย่างเดียว)

## คำตัดสิน: ผ่าน

- **R1 ปิดแล้ว:** ทำตามกฎใหม่ใน README ตรงตัวแล้วได้ `confusion.json` ที่ตัวตรวจรับทุกกรณีที่ลอง รวมกรณีเดิม ขอบเขต และกรณีที่เศษเวลาไม่ลงตัว
- **F1, F2, F3, F6 ปิดแล้ว** ส่วน M1-M6 ไม่พัง ไม่มีเทสต์ถูกลบ ปิด หรือทำให้อ่อนลง (เทสต์เพิ่มจาก 47 เป็น 49 ข้อ และเทสต์ upload เข้มขึ้น)
- PLAN ของสาขารวมตรงกับประโยคที่เสนอทุกคำ และตรงกับ README §3
- เหลืองานติดตาม 1 ข้อใหม่ (F7: ตัวอย่างมี `session_id` ไม่ตรงสูตร) ไม่บล็อก merge

## 1. หลักฐาน: รันเกณฑ์เสร็จเอง

ใช้สำเนาไฟล์ untracked ที่ไม่ถูก ignore (29 ไฟล์) ใน scratchpad และไม่ได้แตะ `.venv` ของผู้เขียน ของชั่วคราวลบหมดแล้ว

| คำสั่ง | Windows 11, Python 3.13 (venv ใหม่) | Linux (WSL2), Python 3.14.4 |
|---|---|---|
| `pip install -r requirements.txt` | `jsonschema 4.26.0`, `rfc3339-validator 0.1.4`, `pytest 9.2.0` | wheel manylinux ชุดเดียวกัน |
| `python -m pytest hackathon/contracts -q -p no:cacheprovider -W error` | **49 passed** | **49 passed** |
| `make_fixtures.py <dir>` | exit 0 | - |
| `--stage upload` (มีและไม่มี `--session-id`), `--stage processed`, auto | `OK` exit 0 ทั้ง 4 แบบ | - |
| `from contracts.validate_session import validate_upload` จาก `hackathon/` และใช้ `PYTHONPATH=hackathon` จากรากรีโป | ใช้ได้ทั้งสองแบบ | ใช้ได้ |
| ตัวอย่าง invalid ทั้ง 7 ไฟล์ | ปัดตกทุกไฟล์ (exit 1) ด้วยเหตุผลที่ตั้งใจไว้ | - |
| สคริปต์ลองขอบ 33 กรณี (ข้อ 2) | ถูกทั้ง 33 | ถูกทั้ง 33 |

**ที่ผู้เขียนอ้างตรงกับที่วัดได้:** 49 ข้อ, ทั้งสอง `--stage` ผ่าน, import จาก `hackathon/` ได้ และ F4/F5 อยู่ใน README §7 (บรรทัด 196-197)

## 2. ผลรายข้อ

| ข้อ | ผล | หลักฐาน |
|---|---|---|
| **R1** กฎตัดช่วงปุ่ม | **ปิด** | README:47-48 นิยาม `ended_at` และ `audio_duration_s = nframes / 16000` แล้วเปลี่ยนกฎเป็น `0 <= t_s <= audio_duration_s` ซึ่งตรงกับ `validate_session.py:334` ส่วนกฎเดิม `received_at <= ended_at` ไม่เหลือใน README · ลองโดยเขียนกฎของ `pi/` ตาม README ตรงตัว: **กรณีเดิม** (เสียง 5.0 วินาที, `ended_at` +6.5, กดที่ +6.0) เหตุการณ์ถูกทิ้งและ upload ผ่าน · **ขอบ** -0.5/0/4.999999/5.0/5.000001/6.5/7.0 เก็บไว้ 3 ตัวตามที่ควร (0, 4.999999, 5.0) และ upload ผ่าน · `nframes=80001` (5.0000625 วินาที) และ `started_at` มีไมโครวินาที: 5.000062 เก็บไว้, 5.000063 ถูกทิ้ง และ upload ผ่าน (ปัดไมโครวินาทีไม่ทำให้ขัดกัน) · `ended_at` +7.0 (ขอบค่าคลาดเคลื่อน) กดที่ 6.99 ถูกทิ้ง · `ended_at` สั้นกว่าเสียง กดที่ 4.5 ถูกเก็บไว้ · ผลจากกฎเดิมยังถูกปัดตก (ตัวตรวจไม่ได้หละหลวมลง) · มีเทสต์ใหม่ `test_r1_button_press_during_ended_at_overshoot_after_audio_end` |
| **F1** 4xx อื่น | **ปิด** | README:79-80 เขียนว่า "เฉพาะ `400` และ `422` ที่ถือว่าผิดถาวร" รหัสอื่นทั้งหมด (`404`, `413`, `5xx`, เน็ตหลุด, timeout) ให้ส่งซ้ำ และ README:184 เขียนตรงกัน |
| **F2** slug ของ `session_id` | **ปิด** | มี `make_session_id()`/`slugify_session_part()` (`validate_session.py:149-162`) และ README:18, :172 อ้างสูตรเดียวกัน ส่วน `schedule.schema.json` และ `SCHEDULE_CODE_RE` บังคับ `^[A-Za-z0-9][A-Za-z0-9 _-]*$` · ✅ ผ่าน: `"CS 101"`→`cs101`, `"SEC-01"`→`sec01`, `"cs_101 "` · ✅ ปัดตก: `วท101`, `ก`, ขึ้นต้นด้วยช่องว่าง, `-`, `\n` ต่อท้าย, ตัวเลขเต็มความกว้าง `１`, `""`, `.`, `İ` · ลองสุ่ม 3,000 สตริงที่ผ่าน schedule ทุกตัวสร้าง `session_id` ที่ผ่าน `SESSION_ID_RE` · ปัด `started_at` ที่เป็น UTC และรับ `ZoneInfo("Asia/Bangkok")` |
| **F3** ไม่มี header | **ปิด** | `validate_upload` บังคับ `require_header=True` และไม่มีค่าเริ่มต้นของ `x_session_id` (`validate_session.py:649-663`) · `None` และ `""` ได้ `X-Session-Id: header is required` · `" "`, ช่องว่างต่อท้าย, ตัวพิมพ์ใหญ่, `\n` ถูกปัดตก · README:72 บอกให้ตอบ 400 พร้อมข้อความนี้ · CLI `--stage upload` ที่ไม่ใส่ `--session-id` ยังข้ามการตรวจ header ได้ (ใช้ตรวจบน Pi) และ `--session-id ""` ได้ exit 1 |
| **F6** วิธี import | **ปิด** | README:63-70 มีตัวอย่างโค้ด รันได้จริงทั้งจาก `hackathon/` และใช้ `PYTHONPATH=hackathon` บน Windows และ Linux |
| F4, F5 | จดเป็นงานติดตามแล้ว | README §7 มอบ F4 ให้ T3a/T3b และ F5 ให้ T1 (คงสถานะ `received`, ใส่ `error`, ไม่ส่งการ์ด) |

### ของเดิม (M1-M6) ไม่พัง

ทำกรณีเดิมซ้ำแล้วได้ผลเหมือนรอบ 2:

| ข้อ | ผล |
|---|---|
| M1 | wav ที่ตัดเหลือ 1,044 ไบต์ → `truncated or mismatched PCM data (header declares 160000 bytes, read 1000 bytes)` |
| M2 | `ended_at` +2 ชม. → `differs from audio.wav duration 5.000s by more than 2.0s` |
| M3 | ไม่มี `status.json` แล้ว `validate_upload` ผ่าน ส่วน `validate_session_dir` ได้ `status.json: file is missing` |
| M6 | `seq: 1.0` → `1.0 is not of type 'integer'` |

ส่วน M4 (ฝั่ง T4) ไม่ได้ถูกแก้ และ M5 ยังอยู่ครบใน README:78-80

- **เทสต์:** มี 49 ข้อ เพิ่ม 2 ข้อ (`test_r1_…` และ `test_f2_…`) ส่วน `test_validate_upload_mode_and_cli_stage` เข้มขึ้น เพราะตอนนี้ตรวจว่า `None`/`""` ต้องถูกปฏิเสธ ไม่พบ `skip`, `xfail`, `TODO` หรือ `FIXME`
- **ขอบเขต:** `git diff HEAD` ว่าง มีแค่ไฟล์ untracked ชุดเดิม ไม่มี `*.wav`, `__pycache__` หรือ `.venv` ที่จะถูก commit

## 3. PLAN.md ของสาขารวมกับ README

- **ช่อง upload** (`pomfret/hackathon/PLAN.md:52`) **ตรงกับประโยคที่เสนอทุกคำ** และตรงกับ README §3:
  - 200 เมื่อผ่าน `validate_upload` (รวม upload ซ้ำ)
  - 400/422 พร้อม `errors` ทำให้ Pi ย้ายไป `failed/` และไม่ส่งซ้ำ
  - รหัสอื่น เน็ตหลุด หรือ timeout ให้ส่งซ้ำ
- **เกณฑ์ T3a** (`PLAN.md:126`) **ตรงกับที่เสนอ:**
  - ลบเสียงเมื่อได้ 200
  - ย้ายไป `failed/` เมื่อได้ 400/422
  - ลบไฟล์ค้างคิวหรือใน `failed/` เมื่อเกินกำหนด

  ทั้งหมดนี้ตรงกับ README:78-80
- **หมายเหตุลำดับ merge:** การแก้ PLAN ใน `pomfret` ยังไม่ commit และ `PLAN.md` ในสาขานี้ยังเป็นข้อความเก่า ("ตอบ 200 เสมอ…") แต่ README:184 อ้างว่า "อัปเดตใน `PLAN.md` ข้อ 4 แล้ว" ดังนั้นต้อง merge การแก้ PLAN ก่อนหรือพร้อมกับ T0 ไม่อย่างนั้นสองไฟล์จะขัดกันชั่วคราว

## 4. ติดตาม (ไม่บล็อก merge)

**F7. ตัวอย่างและ fixture มี `session_id` ไม่ตรงสูตรของ README**
- ที่มา: `examples/valid/session/session.json` และ `make_fixtures.py:51,55` ใช้ `session_id` `20261207-090000-cs101-01` คู่กับ `"section": "1"` แต่ `make_session_id(started_at, "CS101", "1")` ได้ `20261207-090000-cs101-1`
- ตัวตรวจไม่ได้ตรวจว่า `session_id` สร้างจาก `started_at`/`course`/`section` จริง จึงยังผ่าน
- ผลกระทบ: ไม่ทำให้งานถัดไปสร้างผิด เพราะ `pi/` ใช้ `make_session_id` และ `pipeline/` สนใจแค่รูปแบบและการตรงกันข้ามไฟล์ แต่ถ้า T3a เขียนเทสต์เทียบกับ fixture จะสับสน
- แก้: เปลี่ยน `section` ในตัวอย่างและค่าเริ่มต้นของ fixture เป็น `"01"` (หรือเปลี่ยน id เป็น `-1`) และอาจเพิ่มการตรวจ `session_id == make_session_id(...)` ใน `validate_session_data`

F4 (วัดค่าคลาดเคลื่อนกับคาบ 90 นาทีจริง) และ F5 (คาบที่ไม่มีเสียงพูด) ยังเปิดอยู่ตาม README §7

## ตรวจไม่ได้

- **Python 3.11:** เครื่องนี้มีแค่ 3.13 และ 3.14 (เหมือนรอบ 2)
- **Raspberry Pi จริงและการอัด 90 นาที:** ยังไม่มีเครื่อง (F4)
