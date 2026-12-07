# ผลตรวจ T0 (สัญญาข้อมูล)

**ผู้ตรวจ:** Claude `claude-opus-5-5` (QA/Verifier) · 7 ธ.ค. 2026
**สิ่งที่ตรวจ:** ไฟล์ที่ยังไม่ commit ในสาขา `OmesCT/s6-contracts`: `hackathon/.gitignore` และ `hackathon/contracts/**` (26 ไฟล์) เทียบกับ `PLAN.md` ข้อ 3, 4, 6, 8 และ `reviews/plan-v2.md` ข้อ N1, N3, L-b, L-c

## คำตัดสิน: ไม่ผ่าน (ต้องแก้ 6 ข้อก่อน merge)

- เกณฑ์เสร็จของ T0 ผ่าน: `pytest` ผ่าน 38 ข้อจากสำเนาที่สร้างใหม่ ตรงกับที่ผู้เขียนบอก
- โครงใช้ได้ดี: schema ครบทุกชนิด ตรวจเวลา +07:00 ได้แน่น อ่าน UTF-8 แบบเข้มงวด และไม่มี wav, cache, ความลับ หรือ TODO หลุดเข้าไป
- แต่ตัวตรวจยังปล่อยของผิดผ่าน 3 กรณีที่จะเจอจริง (wav ถูกตัดท้าย, `ended_at` ไม่ตรงกับความยาวเสียง, ตัวเลข `1.0` ในช่องจำนวนเต็ม) และสัญญายังมีช่องว่าง 3 จุดที่ T3a กับ T4 ต้องเดาเอง (รอยต่อปุ่มกับ `pi/`, ไม่มีโหมดตรวจฝั่ง upload, สิ่งที่ Pi ต้องทำเมื่อได้ 4xx)
- **เรื่องสำคัญที่สุด:** รอยต่อระหว่าง `buttons/pi_reader/` กับ `pi/` (ข้อ N1 ใน plan-v2) ยังปิดไม่ครบ T3a และ T4 ทำขนานกันคนละ worktree จึงจะเลือกที่อยู่ไฟล์ วิธีกันซ้ำ และสูตร `t_s` กันเอง (ข้อ M4)

## 1. หลักฐาน: รันเกณฑ์เสร็จเอง

ทำบนสำเนาที่สะอาด (`git archive HEAD` + ไฟล์ untracked เฉพาะที่ไม่ถูก ignore) ไว้ใน scratchpad นอก worktree ใช้ venv ใหม่ Python 3.13.17 บน Windows 11 ไม่ได้แตะ `.venv` ของผู้เขียน

| คำสั่ง | ผล |
|---|---|
| `python -m venv …; pip install -r hackathon/contracts/requirements.txt` | ได้ `jsonschema 4.26.0` และ `rfc3339-validator 0.1.4` (ทำให้ตรวจ `format: date-time` ได้จริง) และ `pytest 9.2.0` |
| `python -m pytest hackathon/contracts -q -p no:cacheprovider` | **38 passed, 1 warning** โดย warning เป็น `UnicodeDecodeError` ใน `test_cli_make_fixtures_and_validate_session` ดูข้อ S3 |
| `python make_fixtures.py <dir>` | exit 0 |
| `python validate_session.py <dir>` | `OK`, exit 0 |
| `validate_session.py` กับตัวอย่าง valid ทั้ง 7 ไฟล์ | `OK` ทุกไฟล์ |
| `validate_session.py` กับตัวอย่าง invalid ทั้ง 7 ไฟล์ | `INVALID`, exit 1 ทุกไฟล์ |
| `validate_session.py examples/valid/session` (ตรวจทั้งโฟลเดอร์) | exit 1 `audio.wav: file is missing` ตามคาด เพราะไม่ commit wav แต่แปลว่าไม่มีเทสต์ใดตรวจตัวอย่างข้ามไฟล์ (ข้อ S9) |
| `git status --porcelain --ignored -uall` | untracked มีแค่ `hackathon/.gitignore` และ 25 ไฟล์ใน `contracts/` ส่วน `.venv/`, `__pycache__/`, `.pytest_cache/` ถูก ignore ทั้งหมด |

## 2. ลองทำให้ตัวตรวจปล่อยของผิดผ่าน

ใช้สคริปต์สร้าง fixture แล้วแก้ทีละจุด 65 กรณี (8-bit, 0 เฟรม และ `summary.json` หาย มาจากเทสต์ของผู้เขียน) ✅ = ปัดตก (ถูกต้อง) ❌ = ปล่อยผ่าน (ผิด)

| กลุ่ม | ✅ ปัดตก | ❌ ปล่อยผ่าน |
|---|---|---|
| `session_id` | ไม่ตรงกันระหว่างไฟล์และใน `events[*]` | `"…-01\n"` (ขึ้นบรรทัดใหม่ท้าย) ทุกไฟล์ · `"CON"` (ชื่อจองของ Windows) |
| wav | 48 kHz, stereo, 24-bit, 8-bit, RIFF เสีย, 0 เฟรม, ไฟล์หาย | **ไฟล์ถูกตัดท้าย:** 1,044 ไบต์ แต่ header บอก 5 วินาที ได้ `duration = 5.0` ไม่มี error |
| `t_s` | ติดลบ, เกินความยาวเสียง, สตริง, `true`, `NaN`, `1e400` | (เท่ากับความยาวพอดีผ่าน ซึ่งถูกต้อง) |
| เวลา | ไม่มีโซน, `Z`, `+00:00`, `+0700`, เว้นวรรคแทน `T`, `24:00`, `02-30`, เลขไทย, `\n` ท้าย | `ended_at` ช้ากว่า `started_at` 2 ชั่วโมงทั้งที่เสียงยาว 5 วินาที |
| สถานะ | `pending` | `sent` แต่ `sent_at: null` · `received` แต่มี `sent_at` |
| ควิซ | 4 ข้อ, 6 ข้อ, `answer` 4, −1, `"1"`, ตัวเลือก 3 ตัว | **`answer: 1.0`** · `seq: 1.0` |
| segment | ไม่เรียง, `start == end` | `start: 9999` ในเสียง 5 วินาที · `topics[].start` และ `confusion_peaks` เกินความยาวเสียง · `segments: []` ตอน `processed` · `text: "   "` |
| ไฟล์หาย | `session.json`, `confusion.json`, `status.json`, `transcript.json`, `summary.json` | |
| encoding | UTF-16, cp874 (TIS-620), UTF-8 มี BOM | (ภาษาไทย UTF-8 ผ่าน ซึ่งถูกต้อง) · key ซ้ำ `session_id` ตัวหลังชนะเงียบ ๆ |
| `button_events.jsonl` | ไม่มีโซน, BOM, บรรทัดสุดท้ายขาด (ไฟดับ) | `(desk_id, seq)` ซ้ำ · `received_at` ย้อนเวลา · `desk_id: "สมชาย ใจดี"` · `seq: 1.0` |
| `schedule.json` | `end < start`, `day: "Monday"` | คาบซ้อนกันวันเดียวกัน · `start: "09:00\n"` |

## 3. ข้อบกพร่อง (เรียงตามความรุนแรง)

### ต้องแก้ก่อน merge (6 ข้อ)

**M1. wav ที่ถูกตัดท้ายผ่าน และความยาวที่ได้มาจาก header ไม่ใช่ข้อมูลจริง** · `validate_session.py:279-306`
- วิธีทำให้เกิด: สร้าง fixture แล้วตัด `audio.wav` เหลือ 1,044 ไบต์ จะได้ `validate_wav_file` → `(5.0, [])` ทำให้ `t_s` ถึง 5.0 ผ่านทั้งที่เสียงจริงยาว 0.03 วินาที
- ผลกระทบ: PLAN ข้อ 8 ระบุว่าไฟดับทำให้ไฟล์เสียได้ และ T3a ต้องทดสอบรีสตาร์ตกลางคัน T1 จะตอบ 200 แล้ว Pi จะลบต้นฉบับทิ้ง
- แก้: ตรวจว่า `os.path.getsize` ≥ `44 + nframes * channels * sampwidth` หรืออ่าน `readframes(nframes)` แล้วเทียบความยาว ถ้าไม่ครบให้เป็น error และเพิ่มเทสต์

**M2. ไม่ได้ตรวจว่า `ended_at − started_at` ตรงกับความยาวเสียง** · `validate_session.py:112-124`, `346-371`
- วิธีทำให้เกิด: ตั้ง `ended_at` เป็น `11:00` ในเสียงยาว 5 วินาที แล้วตัวตรวจปล่อยผ่าน
- ผลกระทบ: เป็นทางเดียวที่เครื่องจะจับได้ว่า Pi ใช้ `started_at` ผิดนิยาม (เช่นใช้เวลาเริ่มคาบตามตาราง) ซึ่งเป็นแกนของ N1 และ H1
- แก้: ใน `validate_session_dir` ตรวจ `abs((ended_at - started_at).total_seconds() - audio_duration_s) <= 2.0` (ตั้งค่าคลาดเคลื่อนเป็นค่าคงที่ที่มีชื่อ และเขียนไว้ใน README) แล้วเพิ่มเทสต์

**M3. ไม่มีโหมดตรวจของที่ upload ทำให้ T3a และฝั่งรับของ T1 ใช้ตัวตรวจไม่ได้** · `validate_session.py:373-378`, README §2
- วิธีทำให้เกิด: สร้าง fixture แบบ `--status received` แล้วลบ `status.json` (สภาพโฟลเดอร์บน Pi ก่อนส่ง) ตัวตรวจคืน exit 1 `status.json: file is missing`
- ผลกระทบ: `status.json` เป็นของฝั่งประมวลผล แต่ตัวตรวจบังคับให้มีเสมอ T3a จึงตรวจของที่ตัวเองสร้างไม่ได้ ส่วน T1 ต้องเรียงกฎ 400/422 ใน README §2 เอง สุดท้ายสองฝั่งจะตรวจไม่เหมือนกัน
- แก้: เพิ่ม `validate_upload(session_dir, x_session_id=None)` ที่ตรวจแค่ 3 ไฟล์ของ upload และ `X-Session-Id` และเพิ่ม CLI `--stage upload|processed` แล้วให้ README §2 ชี้ไปที่ฟังก์ชันนี้

**M4. รอยต่อ `button_events.jsonl` → `confusion.json` ยังไม่ระบุพอ (N1 ปิดไม่ครบ)** · README บรรทัด 15, 24, ข้อ 1.1
- ที่ขาด:
  1. ที่อยู่ไฟล์บน Pi (แนะนำให้กำหนดจาก env var เช่น `S6_BUTTON_EVENTS`) ใครเขียน ใครลบ และหมุนไฟล์หรือไม่
  2. เขียนแบบต่อท้ายทีละบรรทัดแล้ว flush หรือไม่ และ `pi/` ต้องข้ามบรรทัดสุดท้ายที่ยังเขียนไม่จบ ตอนนี้ตัวตรวจปัดตกทั้งไฟล์
  3. ความหมายของ `seq`: นับต่อ `desk_id` หรือไม่ รีเซ็ตเมื่อ ESP32 รีบูตหรือไม่ และใครกันซ้ำ (T4 เขียนว่า "กันซ้ำด้วย `seq`") ถ้ารีเซ็ตแล้วกันซ้ำด้วย `(desk_id, seq)` การกดจริงหลังรีบูตจะหาย
  4. `received_at` ใช้นาฬิกาของ Pi ตอนได้บรรทัดจาก serial
  5. กฎตัดช่วง `started_at <= received_at <= ended_at`, สูตร `t_s = (received_at - started_at).total_seconds()` และให้ `events` เรียงตาม `t_s`
- ผลกระทบ: T3a และ T4 ทำขนานกันคนละ worktree แต่ละฝั่งจะเลือกเอง แล้ว T5/T4b จะประกอบกันไม่ได้ ซึ่งเป็นปัญหาเดิมของ H3 และ N1
- แก้: เพิ่มหัวข้อ "รอยต่อปุ่มกับ `pi/`" ใน README ตาม 5 ข้อข้างบน และถ้ากำหนดว่าไฟล์ผ่านการกันซ้ำแล้ว ให้ตัวตรวจปัดตก `(desk_id, seq)` ที่ซ้ำ

**M5. README เปลี่ยนกฎ "ตอบ 200 เสมอเมื่อได้รับครบ" แต่ไม่บอกว่า Pi ต้องทำอะไรเมื่อได้ 4xx** · README บรรทัด 45, 48
- PLAN ข้อ 4 เขียนว่า "ตอบ 200 เสมอเมื่อได้รับครบ" ส่วน README เพิ่ม "ผ่านการตรวจ" และให้ตอบ 400/422 ซึ่งดีกว่า แต่ T3a ไม่รู้ว่าจะส่งซ้ำหรือเลิกส่ง ถ้าส่งซ้ำ ไฟล์เสียจะวนในคิวจนครบกำหนดลบ
- แก้: เขียนให้ชัดว่า "4xx = ข้อมูลผิดถาวร Pi ไม่ส่งซ้ำ ย้ายไปโฟลเดอร์ `failed/` และลบตามกำหนดวันเดิม · 5xx/เน็ตหลุด/timeout = ส่งซ้ำตามคิว" และระบุว่า body ของ 4xx มี `errors: [...]` แล้วแจ้ง Product Lead ว่าข้อนี้ต่างจาก PLAN

**M6. ช่องจำนวนเต็มรับ `1.0`** · `schemas/summary.schema.json:81` (`answer`), `button_event.schema.json:14`, `confusion.schema.json:33` (`seq`), `summary.schema.json` (`count`)
- วิธีทำให้เกิด: ตั้ง `"answer": 1.0` แล้วตัวตรวจปล่อยผ่าน เพราะ JSON Schema ถือว่า `1.0` เป็น integer แต่ Python ได้ `float` เมื่อ T2/T4b ทำ `choices[answer]` จะเกิด `TypeError`
- ผลกระทบ: ควิซมาจาก LLM ซึ่งอาจส่ง `1.0` ได้ และตัวตรวจมีไว้กันเรื่องแบบนี้
- แก้: ใน `validate_session.py` ตรวจเพิ่มว่าทุกช่อง integer เป็น `int` และไม่ใช่ `bool` หรือใช้ `TypeChecker` ที่ไม่รับ float แล้วเพิ่มเทสต์ทั้ง `answer` และ `seq`

### ควรแก้ (ไม่บล็อก merge)

**S1. เวลาใน transcript/summary ไม่ได้ตรวจกับความยาวเสียงเลย** · `validate_session.py:188-254`
- `segments[].start = 9999`, `topics[].start` และ `confusion_peaks` ที่เกินความยาวเสียงผ่านหมด แต่ข้อสมมติ 6 เขียนว่ายอมแค่ "เกินเล็กน้อย"
- แก้: ส่ง `audio_duration_s` เข้าไปด้วย ให้ `start < duration` และ `end <= duration + 1.0` (ค่าคลาดเคลื่อนมีชื่อ) ใช้กับ segment, topic และ peak

**S2. `status.json` ไม่ตรวจว่าเวลาเข้ากับสถานะ** · `validate_session.py:257-276`
- `sent` + `sent_at: null` และ `received` + `sent_at` ผ่าน ทั้งที่ T1 ใช้ไฟล์นี้กันส่ง webhook ซ้ำ
- แก้: `processed` ต้องมี `processed_at`, `sent` ต้องมี `sent_at`, ฟิลด์ของขั้นที่ยังไม่ถึงต้องเป็น `null` และเวลาต้องเรียงกัน

**S3. CLI บน Windows พิมพ์ด้วย cp874 ไม่ใช่ UTF-8** · `validate_session.py:453-459`
- `locale.getpreferredencoding()` = `cp874` เมื่อ stderr ถูก pipe ข้อความไทยใน error จะออกเป็น cp874 เทสต์ `test_cli_make_fixtures_and_validate_session` อ่านเป็น UTF-8 จึงเกิด `UnicodeDecodeError` ใน thread (warning ที่เห็น) ถ้าเครื่องเป็น cp1252 จะ crash ด้วย `UnicodeEncodeError` และ T1 ที่เรียกผ่าน subprocess ก็จะเจอแบบเดียวกัน
- แก้: ต้น `main()` เรียก `sys.stdout.reconfigure(encoding="utf-8")` และ `sys.stderr.reconfigure(encoding="utf-8")` แล้วรัน pytest ด้วย `-W error::pytest.PytestUnhandledThreadExceptionWarning`

**S4. `session_id` ไม่เข้มพอสำหรับชื่อโฟลเดอร์และ header** · `schemas/*.schema.json` (pattern `^…$`), README ข้อสมมติ 2
- jsonschema ใช้ `re.search` ของ Python ซึ่ง `$` จับก่อน `\n` ตัวสุดท้ายได้ จึงปล่อย `"…-01\n"` ผ่าน (`schedule.start` ก็เป็นแบบเดียวกัน) ยังรับ `CON`/`NUL` ที่ Windows สร้างโฟลเดอร์ไม่ได้ และ `ABC` กับ `abc` ชนกันบน NTFS
- ยังไม่ได้กำหนดรูปแบบมาตรฐานว่าใครสร้างและสร้างอย่างไร
- แก้: ใช้ `re.fullmatch` ในตัวตรวจ ใช้ pattern ตัวพิมพ์เล็ก เช่น `^[0-9]{8}-[0-9]{6}-[a-z0-9]+-[a-z0-9]+$` (`YYYYMMDD-HHMMSS-<course>-<section>` ตามตัวอย่าง) และให้ T3a สร้างค่านี้จาก `started_at`

**S5. `desk_id` รับชื่อคนได้** · `schemas/button_event.schema.json`, ข้อสมมติ 4
- `"สมชาย ใจดี"` ผ่าน ทั้งที่ PLAN ระบุว่า "โต๊ะ ไม่ใช่คน" (กฎข้อ 8)
- แก้: ใช้ pattern เช่น `^desk-[0-9]{2,3}$` ทั้งใน `button_event` และ `confusion`

**S6.** `segments: []` ตอน `processed` และ `text`/`title` ที่มีแต่ช่องว่างผ่าน · แก้: ใช้ `"pattern": "\\S"` กับข้อความ ส่วน segment ว่างจะยอมหรือไม่ให้ตัดสินแล้วเขียนไว้

**S7.** BOM ถูกปัดตกด้วยข้อความที่ไม่ได้อธิบาย แต่ `schedule.json` เป็นไฟล์ที่คนกรอก และ PowerShell 5.1 (`Set-Content -Encoding utf8`) เขียน BOM · แก้: อ่าน `schedule.json` ด้วย `utf-8-sig` หรือเขียนใน README ว่าห้ามมี BOM

**S8.** README §3 ไม่ได้บอกว่า `send` คืนค่าอะไรเมื่อ `status == "sent"` อยู่แล้ว ไม่ได้ตั้งชื่อ env var ของ webhook, key และปลายทาง และไม่พูดถึง `S6_DATA_DIR` (PLAN ข้อ 6) · แก้: ให้คืน 0 โดยไม่ส่ง (หรือใช้รหัสแยก) ตั้งชื่อ env var ไว้ก่อนเพื่อไม่ให้ T2 กับ T5 ตั้งคนละชื่อ และบอกว่า `make_fixtures.py` ควรเขียนลงใต้ `$S6_DATA_DIR`

**S9.** ไม่มีเทสต์ตรวจตัวอย่างใน `examples/valid/session/` ข้ามไฟล์ เพราะไม่มี wav · แก้: ในเทสต์ให้คัดลอกตัวอย่างไปที่ `tmp_path` สร้าง wav 5 วินาทีด้วย `make_fixtures.write_synthetic_wav` แล้วเรียก `validate_session_dir`

**S10 (ต่ำ).** คาบซ้อนกันใน `schedule.json` ผ่าน · `str.splitlines()` ใน `validate_button_events_file` ตัดบรรทัดที่ U+2028 ซึ่ง JSON ยอมให้มีในสตริง (ให้ใช้ `split("\n")`) · key ซ้ำใน JSON ตัวหลังชนะเงียบ ๆ (ใช้ `object_pairs_hook` ปัดตกได้)

## 4. ตรงกับ PLAN.md ข้อ 4 หรือไม่

| รายการ | ผล |
|---|---|
| `schedule.json` | ตรง |
| `session.json` + `started_at` = ตัวอย่างเสียงแรก | ตรง (README บรรทัด 22 และ description ของ schema) แต่ยังไม่มีอะไรบังคับ (M2) |
| `audio.wav` 16 kHz mono 16-bit | ตรง ยกเว้นไฟล์ถูกตัดท้าย (M1) |
| `button_events.jsonl` | ฟิลด์ตรง รอยต่อยังไม่พอ (M4) |
| `confusion.json` ต้องมีเสมอ, `events: []` | ตรง ตัวตรวจบังคับให้มีไฟล์ และมีเทสต์ `events: []` |
| upload: ชื่อ 3 ไฟล์ (L-c), `X-Session-Id`, ส่งซ้ำได้ | ตรง แต่เปลี่ยนกฎ 200 (M5) และไม่มีตัวตรวจฝั่ง upload (M3) |
| สถานะ `received → processed → sent`, `sent` ส่งครั้งเดียว | ตรง (README บรรทัด 49-54) เหลือเรื่องเวลาไม่เข้ากับสถานะ (S2) |
| `send <session_dir>`, exit 0 เมื่อ webhook รับ, `pipeline/` บันทึกสถานะ | ตรง (README §3) เหลือ S8 |
| `transcript.json`, `summary.json` | ตรง ยกเว้นขอบเขตเวลา (S1) |
| L-b (`ensure_ascii=False`, วัดไบต์จริง) | เขียนไว้ใน README บรรทัด 65 และ `make_fixtures.py` ใช้ `ensure_ascii=False` |
| N3 (ไม่ commit wav) | ตรง สร้างตอนรัน และ `*.wav` ถูก ignore |
| `teams_payload.json` | อยู่นอกขอบเขตตามแผน (T0b) |

## 5. ข้อสมมติใน `contracts/README.md` §5

| # | เรื่อง | ตัดสิน |
|---|---|---|
| 1 | `session_id` ระดับบนสุดในทุกไฟล์ | **รับ** ทำให้ `events: []` ยังผูกกับ session ได้ |
| 2 | pattern ของ `session_id` | **รับแบบมีเงื่อนไข** ต้องแก้ S4 (`fullmatch`, ตัวพิมพ์เล็ก, รูปแบบมาตรฐาน) เพราะเหตุผลที่อ้างว่า "ปลอดภัยบน Windows" ยังไม่จริง |
| 3 | `schedule.json` (`mon…sun`, `HH:MM`, `section` เป็นสตริง) | **รับ** เติมว่าเวลาเป็นเวลาท้องถิ่น +07:00 และห้ามคาบซ้อน |
| 4 | `desk_id` เป็นสตริงไม่ว่าง | **รับแบบมีเงื่อนไข** ต้องมี pattern (S5) ไม่อย่างนั้นข้อความ "ไม่ใช่คน" ไม่มีอะไรบังคับ |
| 5 | `status.json` และฟิลด์ | **รับ** เติมกฎความสอดคล้อง (S2) |
| 6 | ขอบเขตเวลาของ transcript/summary | **ไม่รับตามที่เขียน** ข้อความบอกว่ายอม "เกินเล็กน้อย" แต่โค้ดไม่ตรวจเลย ต้องมีค่าคลาดเคลื่อนที่ตั้งชื่อไว้ (S1) ส่วนกฎการเรียงและการยอมให้ทับซ้อนรับได้ |
| 7 | ชื่อฟิลด์ multipart = ชื่อไฟล์ | **รับ** |
| 8 | `python -m teams send <session_dir>` จาก `hackathon/` | **รับแบบมีเงื่อนไข** ต้องระบุ exit code เมื่อส่งไปแล้ว และชื่อ env var (S8) |

## 6. T1, T2, T3a, T4 ใช้ได้โดยไม่ต้องเดาหรือไม่

| งาน | ใช้ได้ | ต้องเดา / ขาด |
|---|---|---|
| T1 `pipeline/` | schema ของ transcript/summary/status, `make_fixtures.py` สร้าง wav ได้ (แก้ N3 แล้ว), กฎส่งซ้ำ | ตัวตรวจฝั่ง upload (M3), body ของ 4xx (M5), ขอบเขตเวลา (S1) |
| T2 `teams/` | วิธีเรียก, exit code, `ensure_ascii=False` | รอ T0b อยู่แล้ว เหลือ exit code เมื่อ `sent` แล้วและชื่อ env var (S8) |
| T3a `pi/` | `schedule.json`, `session.json`, รูปแบบ wav, กฎ session ใหม่เมื่อรีสตาร์ต | วิธีตัดช่วง/สูตร `t_s`/ที่อยู่ไฟล์ปุ่ม (M4), เมื่อได้ 4xx (M5), ตรวจของตัวเอง (M3), รูปแบบ `session_id` (S4), ต้องซ่อม header wav หลังไฟดับก่อนส่ง (M1) |
| T4 `buttons/` | ฟิลด์ของ `button_events.jsonl` | ที่อยู่ไฟล์, ความหมายของ `seq` และใครกันซ้ำ (M4), รูปแบบ `desk_id` (S5) |

## 7. ขอบเขตไฟล์และความสะอาด

- **ขอบเขต:** ผ่าน ไฟล์ใหม่มีแค่ `hackathon/.gitignore` และ `hackathon/contracts/**` ไม่มีไฟล์ที่ track อยู่ถูกแก้ (`git diff HEAD` ว่าง)
- **wav/cache:** ผ่าน ไม่มี `*.wav` ใน untracked ส่วน `.venv/` (3,084 ไฟล์), `__pycache__/` และ `.pytest_cache/` ถูก ignore (`git check-ignore -v` ยืนยัน `hackathon/.gitignore:7:*.wav` และ `:10:.venv/`)
- **ความลับ/ข้อมูลส่วนบุคคล:** ผ่าน ไม่พบ key, token, URL หรือชื่อคน ตัวอย่างใช้ `desk-01` และเนื้อหาสังเคราะห์
- **TODO/เทสต์ที่ปิด:** ผ่าน ไม่พบ `TODO`, `FIXME`, `skip`, `xfail`
- **Windows/Linux:** Windows ผ่านแต่มี S3 ส่วน Linux **ตรวจไม่ได้** เพราะไม่มีเครื่อง Linux ในรอบนี้ โค้ดใช้ `pathlib` และไม่มีคำสั่งเฉพาะ OS จึงน่าจะใช้ได้ แต่ยังไม่มีหลักฐาน

## ตรวจไม่ได้

- **Python 3.11:** README ระบุ 3.11+ แต่เครื่องนี้มีแค่ 3.13 ใน 3.11 โมดูล `wave` อ่าน `WAVE_FORMAT_EXTENSIBLE` ไม่ได้ (รองรับตั้งแต่ 3.12) ถ้า `arecord`/`sox` บน Pi เขียน header แบบนี้ ตัวตรวจจะปัดตก ให้ T3b ตรวจด้วยไฟล์จริงจาก UM2
- **Linux/Raspberry Pi:** ยังไม่ได้รัน
