# Smart Floor 6 — Data Contracts (`contracts/`)

สเปกกลางของรูปแบบข้อมูล (JSON Schema Draft 2020-12), ตัวอย่างข้อมูล, ตัวสร้างไฟล์ตัวอย่าง และตัวตรวจสำหรับงาน T1–T7 ในโครงการ Smart Floor 6 (อ้างอิง `hackathon/PLAN.md` ข้อ 3, 4, 6, 8)

> หมายเหตุ: `teams_payload.json` อยู่นอกขอบเขตของชุดนี้ (เป็นงาน **T0b** หลังจากทดสอบ flow จริงและหน้าตาการ์ดในเฟส 0/0.5 แล้ว)

---

## 1. ผังโฟลเดอร์และชื่อไฟล์

### 1.1 ไฟล์นอกโฟลเดอร์ session
| ไฟล์ | เส้นทาง/ต้นทาง → ปลายทาง | Schema | คำอธิบาย |
|---|---|---|---|
| `schedule.json` | คนกรอก → `pi/` | `schemas/schedule.schema.json` | ตารางสอนรายสัปดาห์ (`[{day, start, end, course, section}]`) เวลาท้องถิ่น `+07:00` ห้ามคาบซ้อนในวันเดียวกัน (รองรับทั้ง UTF-8 และ UTF-8 with BOM) |
| `button_events.jsonl` | `buttons/pi_reader/` → `pi/` | `schemas/button_event.schema.json` | เหตุการณ์กดปุ่มงงแบบ JSON Lines (UTF-8 ไม่มี BOM) บรรทัดละ `{desk_id, seq, received_at}` |

### 1.2 โครงสร้างโฟลเดอร์ session (`<session_dir>`)
แต่ละคาบ (หรือแต่ละช่วงการอัดใหม่เมื่อรีสตาร์ตกลางคาบ) ใช้ `session_id` ใหม่รูปแบบ `YYYYMMDD-HHMMSS-<course>-<section>` (ตัวพิมพ์เล็กทั้งหมด สร้างโดย `pi/` ด้วย `make_session_id(started_at, course, section)` ซึ่งแปลง `course`/`section` เป็น slug ด้วย `re.sub(r"[^a-z0-9]", "", value.lower())`) และเก็บในโฟลเดอร์แยก:

```text
<sessions_root>/<session_id>/
├── session.json       # started_at = นาฬิกา Pi ของตัวอย่างเสียงแรก, ended_at = นาฬิกา Pi ตอนเขียนตัวอย่างเสียงสุดท้าย
├── audio.wav          # เสียง 16 kHz, mono (1 ch), 16-bit PCM ตามเวลาจริง (audio_duration_s = nframes / 16000, ห้าม commit)
├── confusion.json     # เหตุการณ์ปุ่มงงที่ตัดช่วงตาม session เรียงตาม t_s (ไม่มีการกดให้ events: [])
├── status.json        # สถานะฝั่งประมวลผล: received -> processed -> sent
├── transcript.json    # ถอดเสียงแบบมีเวลาเริ่ม-จบ (มีเมื่อ status >= processed)
└── summary.json       # สรุปเนื้อหา ศัพท์ ควิซ 5 ข้อ และช่วงที่งง (มีเมื่อ status >= processed)
```

---

## 2. รอยต่อปุ่มงงกับ `pi/` (`buttons/pi_reader/` → `pi/`)

1. **ตำแหน่งไฟล์และความเป็นเจ้าของ:**
   - กำหนด path ของ `button_events.jsonl` ด้วย environment variable `S6_BUTTON_EVENTS` (เช่น `/var/lib/smartfloor6/button_events.jsonl` บน Pi)
   - `buttons/pi_reader/` เป็นผู้เขียน (append) เพียงรายเดียว · `pi/` เป็นผู้เปิดอ่านแบบ read-only เท่านั้น
   - การดูแลขนาดไฟล์/ลบบรรทัดเก่า: `buttons/pi_reader/` (หรือสคริปต์ดูแลรอบวันตอนไม่มีคาบ) สามารถตัด/หมุนไฟล์เมื่อพ้นกำหนดเก็บข้อมูล (เช่น 7 วัน) โดยไม่ลบระหว่างคาบเรียน
2. **วิธีเขียนและการอ่านแบบปลอดภัยต่อไฟดับ/เขียนพร้อมกัน:**
   - `buttons/pi_reader/` เปิดไฟล์โหมด append (`"a"`, `encoding="utf-8"`, ไม่มี BOM) เขียน 1 JSON object ต่อ 1 บรรทัดลงท้ายด้วย `\n` แล้วเรียก `flush()` ทันทีทุกครั้ง
   - ฝั่ง `pi/` ตอนอ่านไฟล์ตอนจบคาบ: หากบรรทัดสุดท้ายยังไม่จบด้วย `\n` หรือ parse JSON ไม่ผ่าน (กรณี `pi_reader/` กำลังเขียนค้างหรือไฟดับระหว่างเขียน) ให้ **ข้ามบรรทัดสุดท้ายที่ยังไม่สมบูรณ์** ได้อย่างปลอดภัย (ส่วน `validate_session.py` ใช้ตรวจไฟล์ที่สมบูรณ์จึงปฏิเสธบรรทัดเสียทั้งไฟล์)
3. **ความหมายของ `seq` และการกันซ้ำ:**
   - `seq` เป็นจำนวนเต็ม `>= 0` นับเพิ่มทีละ 1 **ต่อปุ่ม (`desk_id`)** (รูปแบบ `^desk-[0-9]{2,3}$` ไม่ระบุตัวตนบุคคล) และอนุญาตให้รีเซ็ตกลับไป `0` หรือ `1` ได้เมื่อ ESP32 รีบูตหรือเปลี่ยนถ่าน
   - **`buttons/pi_reader/`** เป็นผู้กันซ้ำแพ็กเก็ต ESP-NOW ที่ส่งซ้ำเนื่องจากรอ ACK ก่อนเขียนลง `button_events.jsonl` โดยตัด `(desk_id, seq)` ที่ซ้ำกับค่าล่าสุดของ `desk_id` นั้นภายในหน้าต่างส่งซ้ำ `BUTTON_DEDUP_WINDOW_S = 10.0` วินาที (ไม่กันซ้ำข้ามหลายชั่วโมง เพื่อไม่ให้การกดจริงหลัง ESP32 รีบูตหายไป)
4. **นาฬิกาของ `received_at`:**
   - `buttons/pi_reader/` ประทับเวลา `received_at` จาก**นาฬิกาของ Raspberry Pi** (`+07:00`, ISO 8601) ณ วินาทีที่อ่านบรรทัดจาก USB serial สำเร็จ
5. **การตัดช่วงและสูตร `t_s` ใน `pi/`:**
   - นิยามเวลาอ้างอิงของไฟล์เสียง: `started_at` = เวลานาฬิกา Pi ของตัวอย่างเสียงแรก, `ended_at` = เวลานาฬิกา Pi ตอนเขียนตัวอย่างเสียงสุดท้าย, และ `audio_duration_s = nframes / 16000`
   - เมื่อปิด session `pi/` คำนวณ `t_s = (received_at - started_at).total_seconds()` สำหรับเหตุการณ์จาก `S6_BUTTON_EVENTS` และ**เก็บเฉพาะเหตุการณ์ที่ `0 <= t_s <= audio_duration_s`** (กฎเดียวกับตัวตรวจ) เหตุการณ์ที่อยู่หลังเสียงจบ (`t_s > audio_duration_s`) ให้**ทิ้ง ห้ามปัดค่า** แล้วเรียงลำดับ `events` ตาม `t_s` จากน้อยไปมาก
   - ต้องสร้าง `confusion.json` เสมอ แม้ไม่มีเหตุการณ์ใดในช่วงเวลาดังกล่าวให้ส่ง `"events": []`

---

## 3. สัญญาของ `POST /sessions` (`pi/` → `pipeline/`)

- **Endpoint:** `POST /sessions`
- **Content-Type:** `multipart/form-data`
- **Header บังคับ:** `X-Session-Id: <session_id>`
- **ฟิลด์ multipart (file parts):**
  - `session.json` — ไฟล์ JSON ตาม `schemas/session.schema.json`
  - `audio.wav` — ไฟล์เสียง WAV 16 kHz, mono, 16-bit PCM ที่สมบูรณ์ (หาก Pi ไฟดับกลางคาบแล้วกู้ไฟล์ขึ้นมา T3a ต้องซ่อมขนาดใน WAV header ให้ตรงข้อมูลจริงก่อนส่ง)
  - `confusion.json` — ไฟล์ JSON ตาม `schemas/confusion.schema.json`

### การตรวจสอบฝั่งผู้รับ (วิธี import และใช้งานใน `pipeline/`)
รัน `pipeline/` จากโฟลเดอร์ `hackathon/` (หรือกำหนด `PYTHONPATH=hackathon`) แล้ว import ตัวตรวจได้โดยตรง:

```python
from contracts.validate_session import validate_upload

errors = validate_upload(session_dir, request.headers.get("X-Session-Id"))
```

- หากไม่มี header `X-Session-Id` (`None` หรือ `""`) `validate_upload` จะปฏิเสธทันทีโดยค่าเริ่มต้น (`require_header=True`) และ `pipeline/` ต้องตอบ HTTP **`400`** พร้อม JSON `{"errors": ["X-Session-Id: header is required"]}`
- ฟังก์ชันจะตรวจครบทั้ง:
  1. มีไฟล์ `session.json`, `audio.wav`, `confusion.json` ครบทั้ง 3 ไฟล์ และ `X-Session-Id` ตรงกับ `session_id` ใน `session.json`, `confusion.json` และทุก item ใน `confusion.json.events`
  2. schema ทุกไฟล์ (ชนิด `integer` ไม่รับ float เช่น `1.0` หรือ `bool`), โซนเวลา `+07:00`, `started_at <= ended_at`, ความยาว `(ended_at - started_at)` ต่างจากความยาว `audio.wav` จริงไม่เกิน `DURATION_TOLERANCE_S = 2.0` วินาที, ข้อมูล PCM ใน `audio.wav` ไม่ถูกตัดท้าย และ `0 <= t_s <= audio_duration_s` พร้อมเรียงลำดับ `t_s`

### รหัสตอบกลับและพฤติกรรมฝั่ง Pi
- **`200 OK`** (`{"session_id": "<id>", "status": "<current_status>"}`): ได้รับครบ 3 ไฟล์และผ่าน `validate_upload` แล้ว (รวมถึงกรณี upload ซ้ำ) → Pi ลบ `audio.wav` และงานในคิวฝั่ง Pi ได้ทันที
- **`400` / `422`** (`{"errors": ["..."]}`): **เฉพาะ `400` และ `422` ที่ถือว่าผิดถาวร** (เช่น ขาด `X-Session-Id`, schema ผิด, WAV เสีย/ถูกตัดท้าย) → **Pi ห้ามส่งซ้ำ** ให้ย้ายโฟลเดอร์ session ไปที่ `failed/` บน Pi แล้วลบทิ้งตามกำหนดวันเดียวกับคิวไฟล์
- **รหัสอื่นทั้งหมด (`404`, `413`, `5xx`, เน็ตหลุด, timeout)**: ให้ถือว่าผิดพลาดชั่วคราว → Pi คงไว้ในคิวและส่งซ้ำตามรอบ retry จนกว่าจะได้ `200` หรือเกินกำหนดวันเก็บไฟล์

### สถานะและการส่งซ้ำฝั่งประมวลผล (Idempotency)
- เก็บสถานะต่อ `session_id` ใน `status.json`: `received → processed → sent`
- กรณี upload ซ้ำด้วย `session_id` เดิม:
  - ห้ามรีเซ็ตหรือเขียนทับงานที่ทำสำเร็จแล้ว
  - `received`: ทำต่อตั้งแต่ขั้นถอดเสียง/สรุป → ส่ง Teams
  - `processed`: ข้ามการถอดเสียง/สรุป แล้วทำต่อขั้นส่ง Teams
  - `sent`: **ห้ามส่ง webhook ซ้ำ** และตอบ `200 OK` ทันที

---

## 4. สัญญาของคำสั่ง `send <session_dir>` (`pipeline/` → `teams/`)

- **รูปแบบการเรียก:** `python -m teams send <session_dir>` (รันจากโฟลเดอร์ `hackathon/` หรือกำหนด `PYTHONPATH`)
- **อินพุตที่อ่านจาก `<session_dir>` (UTF-8):** `session.json`, `summary.json`, `status.json`
- **ตัวแปรสภาพแวดล้อม (Environment Variables):** ห้าม hardcode ค่าลับ/URL ลงในโค้ดหรือ commit
  - `S6_TEAMS_WEBHOOK_URL` — URL ของ Teams Workflows HTTP trigger
  - `S6_TEAMS_WEBHOOK_KEY` — secret key ที่ส่งใน body ของ payload
  - `S6_TEAMS_TARGET` — รหัสปลายทาง/โหมดทดสอบ (ถ้ามีแยกทีมจริงกับทีมทดสอบ)
  - `S6_DATA_DIR` — โฟลเดอร์นอกรีโปสำหรับเก็บเสียงจำลองและข้อมูลทดสอบ (ตาม `PLAN.md` ข้อ 6)
- **กฎกันส่งซ้ำและขนาด payload:**
  - ตรวจ `status.json` ก่อนส่ง: หาก `status == "sent"` ให้**ไม่ส่ง webhook ซ้ำ** และคืน **exit code `0`**
  - สร้าง JSON ด้วย `ensure_ascii=False` และตรวจขนาดไบต์ UTF-8 ของ payload จริงไม่เกิน 24 KB (รายละเอียด schema ในงาน T0b)
- **ค่าคืนกลับ (Exit Code) และความรับผิดชอบ:**
  - คืน **exit code `0`** เมื่อ webhook ตอบรับสำเร็จ (HTTP 2xx) หรือ `status == "sent"` อยู่แล้ว
  - คืน **exit code ไม่ใช่ `0`** เมื่อข้อมูลไม่ครบ, payload เกินขนาด, env var หาย หรือ webhook error/timeout
  - `pipeline/` เป็นผู้เรียกคำสั่งนี้และอัปเดต `status.json` เป็น `sent` (พร้อม `sent_at` และ `updated_at`) เมื่อคำสั่งคืน exit code `0` เท่านั้น

---

## 5. วิธีติดตั้งและรัน (Windows และ Linux / Raspberry Pi)

ต้องใช้ **Python 3.11 ขึ้นไป** (หมายเหตุ: Python 3.11 ไม่รองรับ `WAVE_FORMAT_EXTENSIBLE` ในโมดูล `wave` ของ stdlib จึงต้องตั้งค่าตัวอัดบน Pi ให้เขียน WAV PCM มาตรฐานและทดสอบใน T3b)

### สร้าง virtual environment และติดตั้งแพ็กเกจ
**Windows (PowerShell):**
```powershell
python -m venv hackathon/contracts/.venv
hackathon/contracts/.venv/Scripts/Activate.ps1
pip install -r hackathon/contracts/requirements.txt
```

**Linux / Raspberry Pi:**
```bash
python3 -m venv hackathon/contracts/.venv
source hackathon/contracts/.venv/bin/activate
pip install -r hackathon/contracts/requirements.txt
```

### สร้างโฟลเดอร์ session ตัวอย่าง (รวม `audio.wav` สังเคราะห์)
> ห้าม commit ไฟล์ `*.wav` ลง git (ถูกกันไว้ใน `hackathon/.gitignore`) หากต้องการเก็บเสียงตัวอย่างไว้ใช้นอกรีโป ให้สร้างลงใต้ `$S6_DATA_DIR`

```bash
python hackathon/contracts/make_fixtures.py /tmp/sample_session
```
(บน Windows ใช้ปลายทางเช่น `$env:TEMP\sample_session` หรือ `$env:S6_DATA_DIR\sample_session`)

ตัวเลือกเสริมของ `make_fixtures.py`:
- `--session-id <id>` กำหนด `session_id` รูปแบบ `YYYYMMDD-HHMMSS-<course>-<section>`
- `--duration <seconds>` ความยาว `audio.wav` สังเคราะห์ (ค่าเริ่มต้น `5.0`, ขั้นต่ำ `4.0`)
- `--status received|processed|sent` สถานะของ `status.json` ที่สร้าง (ค่าเริ่มต้น `processed`)

### รันตัวตรวจ (Validator CLI)
```bash
# ตรวจโฟลเดอร์ฝั่ง upload (3 ไฟล์: session.json, audio.wav, confusion.json)
python hackathon/contracts/validate_session.py --stage upload --session-id 20261207-090000-cs101-01 /tmp/sample_session

# ตรวจโฟลเดอร์หลังประมวลผลครบ (ทั้ง 6 ไฟล์)
python hackathon/contracts/validate_session.py --stage processed /tmp/sample_session

# ตรวจอัตโนมัติตาม status.json (ค่าเริ่มต้น)
python hackathon/contracts/validate_session.py /tmp/sample_session

# ตรวจไฟล์เดี่ยว
python hackathon/contracts/validate_session.py hackathon/contracts/examples/valid/schedule.json
python hackathon/contracts/validate_session.py --type button_events hackathon/contracts/examples/valid/button_events.jsonl
```

### รันเทสต์ (`pytest`)
```bash
pytest hackathon/contracts
```

---

## 6. ข้อสมมติ (Assumptions) สำหรับจุดที่ `PLAN.md` ข้อ 4 ไม่ได้ระบุละเอียดหรือปรับให้ชัด

1. **ฟิลด์ `session_id` ระดับบนสุดใน `confusion.json`, `transcript.json`, `summary.json` และ `status.json`:**
   `PLAN.md` ข้อ 4 ระบุ `session_id` ไว้ในสมาชิกของ `confusion.json.events` และไม่ได้เขียนไว้ในแถวของ `transcript.json` / `summary.json` แต่กำหนดว่าถ้าไม่มีการกดปุ่มให้ส่ง `events: []` และให้ตรวจ `session_id` ตรงกันทุกไฟล์ จึงกำหนดให้มี `session_id` ที่ระดับบนสุดของไฟล์ JSON ประจำ session ทุกไฟล์
2. **รูปแบบมาตรฐานและการสร้าง `session_id`:**
   - จำกัดรูปแบบเป็น `^[0-9]{8}-[0-9]{6}-[a-z0-9]+-[a-z0-9]+$` (`YYYYMMDD-HHMMSS-<course>-<section>` ตัวพิมพ์เล็กทั้งหมด) และตรวจด้วย `re.fullmatch` เพื่อไม่ให้ชนชื่อจองของ Windows (`CON`, `NUL`), ไม่ชน case บน NTFS และไม่รับ `\n` ต่อท้าย
   - สูตรสร้างจาก `schedule.json`: ใช้ `make_session_id(started_at, course, section)` ใน `contracts/validate_session.py` ซึ่งแปลง `course` และ `section` ด้วย `re.sub(r"[^a-z0-9]", "", value.lower())` (เช่น `"CS 101"` → `"cs101"`)
3. **รูปแบบข้อมูลใน `schedule.json`:**
   - `day` ใช้รหัส `mon`–`sun`, `start`/`end` ใช้รูปแบบ `HH:MM` (เวลาท้องถิ่น `+07:00`) โดย `start < end` และห้ามคาบซ้อนกันในวันเดียวกัน
   - `course` และ `section` เป็นสตริงที่ตรงกับ `^[A-Za-z0-9][A-Za-z0-9 _-]*$` เพื่อให้แปลงเป็น `<course>`/`<section>` ใน `session_id` ได้เสมอ (ค่าที่เป็นภาษาไทยล้วนหรือไม่มี `[A-Za-z0-9]` จะถูกปฏิเสธตั้งแต่ตรวจ `schedule.json`)
4. **รูปแบบของ `desk_id`:**
   กำหนด pattern `^desk-[0-9]{2,3}$` เพื่อบังคับว่าต้องเป็นรหัสโต๊ะ ไม่ใช่ชื่อหรือรหัสระบุตัวบุคคลตามกฎข้อ 8
5. **ไฟล์ `status.json` และความสอดคล้องของเวลา:**
   เก็บใน `<session_dir>/status.json` โดยมี `session_id`, `status`, `updated_at` และฟิลด์เสริม `received_at`, `processed_at`, `sent_at`, `error`; สถานะ `received` ห้ามมี `processed_at`/`sent_at`, สถานะ `processed` ต้องมี `processed_at` และ `sent_at` เป็น `null`, สถานะ `sent` ต้องมีทั้ง `processed_at` และ `sent_at` และลำดับเวลาต้องไม่ย้อนหลัง
6. **ขอบเขตเวลาของ `transcript.json` และ `summary.json` และความคลาดเคลื่อนที่ยอมรับ:**
   - `DURATION_TOLERANCE_S = 2.0` วินาที สำหรับตรวจ `abs((ended_at - started_at) - audio_duration_s) <= 2.0`
   - `TIMESTAMP_TAIL_TOLERANCE_S = 1.0` วินาที สำหรับ `transcript.json` (`segments` ต้องไม่ว่างเมื่อ `processed`/`sent`, `start < end`, เรียงตาม `start`, `start < audio_duration_s` และ `end <= audio_duration_s + 1.0`) และ `summary.json` (`topics[].start < audio_duration_s`, `confusion_peaks` ต้องมี `start < end`, `start < audio_duration_s`, `end <= audio_duration_s + 1.0` และเรียงตาม `start`)
7. **การตอบกลับ `400`/`422` บน `POST /sessions` (ปรับให้ตรงกับ `PLAN.md` แล้ว):**
   รับแล้วตามผลตรวจรอบ 2 (`t0-review-2.md`) และอัปเดตใน `PLAN.md` ข้อ 4 แล้ว: ตอบ `200 OK` เมื่อได้รับครบ 3 ไฟล์และผ่าน `validate_upload`, ตอบ `400`/`422` พร้อม JSON `{"errors": [...]}` เมื่อข้อมูลผิดถาวร (Pi ย้ายไป `failed/` และไม่ส่งซ้ำ) ส่วนรหัสอื่นทั้งหมด (เช่น `404`, `413`, `5xx`, เน็ตหลุด, timeout) ให้ Pi ส่งซ้ำตามคิว
8. **ชื่อฟิลด์ multipart ของ `POST /sessions`:**
   ใช้ชื่อฟิลด์ตรงตามชื่อไฟล์ใน `PLAN.md` คือ `session.json`, `audio.wav` และ `confusion.json`
9. **การเรียก `teams/` และตัวแปรสภาพแวดล้อม:**
   เรียกผ่าน `python -m teams send <session_dir>` จาก `hackathon/` คืน exit `0` ทั้งกรณีส่งสำเร็จและกรณี `status == "sent"` อยู่แล้ว และใช้ `S6_TEAMS_WEBHOOK_URL`, `S6_TEAMS_WEBHOOK_KEY`, `S6_TEAMS_TARGET`, `S6_DATA_DIR`, `S6_BUTTON_EVENTS` เป็นชื่อ env var มาตรฐานร่วมกัน
10. **JSON เข้มงวดและการจัดการ BOM:**
    ปฏิเสธเลข float (เช่น `1.0`) และ boolean ในช่อง `integer`, ปฏิเสธ duplicate key ใน JSON, ใช้ `split("\n")` ใน `.jsonl` และอนุญาต UTF-8 BOM เฉพาะ `schedule.json` เท่านั้น (ไฟล์อื่นต้องเป็น UTF-8 ไม่มี BOM)

---

## 7. งานติดตามสำหรับเฟสถัดไป (Follow-ups จาก `t0-review-2.md`)

- **สำหรับ T3a / T3b (F4):** ให้ T3b วัดค่า `(ended_at - started_at) - nframes / 16000` จากการอัด 90 นาทีจริงกับ UM2 เพื่อยืนยันว่า `DURATION_TOLERANCE_S = 2.0` วินาทีเพียงพอ และให้ T3a รัน `validate_upload` ฝั่ง Pi ก่อนส่งพร้อมแสดงสถานะ `failed/` บน LED/OLED
- **สำหรับ T1 (F5):** เนื่องจาก `transcript.schema.json` บังคับ `segments` `minItems: 1` และ `summary.schema.json` บังคับ `topics` + `quiz` 5 ข้อ หากคาบใดไม่มีเสียงพูดเลย (เช่น ไมค์ปิด) ให้ T1 คงสถานะ `received` ไว้และบันทึกสาเหตุลงฟิลด์ `error` ใน `status.json` โดยไม่ส่งการ์ดเข้า Teams
