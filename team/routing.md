# การจัดสรรบทบาท: agent, โมเดล, effort

ตรวจรหัสโมเดลด้วย `orca agent models --agent <id> --json` เมื่อ 2026-12-06 (Orca 1.4.291)

**ผู้ใช้กำหนด 2026-12-07:** Worker (ผู้เขียนโค้ด) = Antigravity `gemini-4-hydrogen` `high` (เดิมกำหนด `xhigh` แต่ Orca ปฏิเสธ ผู้ใช้เลือก `high`) · Reviewer = Claude `claude-opus-5-5` `high` · ทำงานโดยแตก worktree ต่อหนึ่งงาน

| บทบาท | `--agent` | `--model` | `--effort` | สถานะ |
|---|---|---|---|---|
| Product Lead | (เซสชันหลักที่คุยกับผู้ใช้) | ตั้งด้วย `/model` แนะนำ `claude-opus-5-5` | – | ใช้งานได้ |
| UX/UI Designer | `claude` | `claude-sonnet-5-5` | `high` | รหัสโมเดลยืนยันแล้ว |
| Embedded/IoT Engineer | `antigravity` | `gemini-4-hydrogen` | `high` | รหัสโมเดลยืนยันแล้ว |
| Full-stack Engineer | `antigravity` | `gemini-4-hydrogen` | `high` | รหัสโมเดลยืนยันแล้ว |
| AI/Data Engineer | `antigravity` | `gemini-4-hydrogen` | `high` | รหัสโมเดลยืนยันแล้ว (OpenCode ใช้เฉพาะเมื่อผู้ใช้สั่ง ดู "สถานะ OpenCode") |
| QA/Verifier (Review) | `claude` | `claude-opus-5-5` | `high` | รหัสโมเดลยืนยันแล้ว |
| Docs & Pitch Writer | `claude` | `claude-sonnet-5-5` | `high` | รหัสโมเดลยืนยันแล้ว |

หมายเหตุ
- Orca รับ `--effort` ของ `claude` แล้ว (ทดสอบ 2026-12-07) ส่วน `antigravity` `gemini-4-hydrogen` ใช้ `high` ได้ แต่ `xhigh` ถูกปฏิเสธ (2026-12-07) แม้ `orca agent models` จะแสดงว่ามี ถ้าค่าอื่นถูกปฏิเสธ ให้แจ้งผู้ใช้ก่อนเปลี่ยน
- Worker ทุกบทบาทใช้โมเดลเดียวกัน จึงใช้โควตา Antigravity ก้อนเดียวกัน ถ้าชนลิมิตให้แจ้งผู้ใช้ ห้ามสลับโมเดลเอง
- **ห้ามเลือก Fable** รายการโมเดลของ `claude` มี `claude-fable-*` และ alias `fable` อยู่ ห้ามใช้ทั้งหมด

## คำสั่ง Orca สำเร็จรูป

```text
# ผู้เขียนโค้ด: worktree ใหม่ต่อหนึ่งงาน
orca orchestration worker-start --spec-file <spec> --worktree new-child --name <task> --base-branch <สาขารวม> --agent antigravity --model gemini-4-hydrogen --effort high --json

# ผู้ตรวจ: เปิด Claude ใน worktree ของงานนั้น (คนละตระกูลกับผู้เขียน)
orca orchestration worker-start --spec-file <review-spec> --worktree <selector ของงานนั้น> --agent claude --model claude-opus-5-5 --effort high --json
```

**worktree ใหม่เห็นเฉพาะไฟล์ที่ commit แล้ว** ต้อง commit สาขารวม (ในเครื่อง ไม่ push) ก่อนแตกงาน และ commit ต้องได้รับอนุญาตจากผู้ใช้ (กฎข้อ 12)

โครงของ `<brief>` ทุกครั้ง: `อ่าน hackathon/AGENTS.md และ hackathon/team/roles/<บทบาท>.md ก่อนเริ่ม` → งานที่ต้องทำ → สิ่งที่ต้องส่งมอบ → วิธีตรวจว่าเสร็จ → สิ่งที่ห้ามทำ

## สถานะ OpenCode

- **ใช้งานได้ผ่าน Orca แล้ว (แก้เมื่อ 2026-12-06):** `orca agent models --agent opencode` แสดงโมเดลฟรี 12 รุ่นตามรายการด้านล่าง ยืนยันแล้ว ส่วน **การเขียนโค้ดจริงผ่าน OpenCode ยังไม่ได้ทดสอบ** ต้องทดสอบเทียบรุ่นก่อนใช้กับงานจริง
- ติดตั้งด้วย `npm i -g opencode-ai` (1.19.6, MIT) ปัญหาเดิมคือ CLI นี้อ่านฐานข้อมูลกลาง `~/.local/share/opencode/opencode.db` ไม่ได้ เพราะฐานข้อมูลถูกสร้างโดย OpenCode 2.4.5 ที่ OpenBot ฝังไว้ (error: "Database is not empty and has no session table")
- **วิธีแก้:** ไฟล์ shim `opencode`, `opencode.cmd`, `opencode.ps1` ใน `%APPDATA%\npm` ตั้ง `XDG_DATA_HOME`, `XDG_CONFIG_HOME`, `XDG_STATE_HOME`, `XDG_CACHE_HOME` ไปที่ `~/.opencode-orca/` ข้อมูลจึงแยกจาก OpenBot และฐานข้อมูลของ OpenBot ไม่ถูกแตะ (ตรวจแล้ว: เวลาแก้ไขไม่เปลี่ยน) ฝั่ง PowerShell คืนค่าตัวแปรหลังรัน
- **คืนสภาพเดิม:** ไฟล์ shim เดิมอยู่ที่ `~/.opencode-orca/shim-backup/` คัดลอกกลับไปที่ `%APPDATA%\npm` หรือรัน `npm uninstall -g opencode-ai`
- **ถ้าอัปเดตแพ็กเกจ `opencode-ai` แล้ว OpenCode ใช้ใน Orca ไม่ได้อีก** แปลว่า npm เขียนทับ shim ให้แก้ shim ซ้ำตามวิธีด้านบน
- **ไม่ใช้ API key (ผู้ใช้เลือก 2026-12-06):** รุ่นฟรีใช้ได้โดยไม่ต้องมี key ไม่มี key ในระบบ รุ่นเสียเงินจึงไม่โผล่ในรายการ
- เมื่อใช้ได้แล้ว รุ่นแรกที่ลองคือ `opencode/big-pickle` แล้วเทียบกับอีก 1-2 รุ่นด้วยงานเล็กชิ้นเดียวกัน ให้ QA ตัดสิน และใช้ข้อมูลจำลองเท่านั้น (กฎข้อ 9)
- **ฟรีเท่านั้น (ผู้ใช้กำหนด 2026-12-06):** อนุญาตเฉพาะรหัสที่ลงท้าย `-free` และ `opencode/big-pickle` ตรงกับนิยามรุ่นฟรีที่ OpenBot ใช้ รุ่นที่ตอนนี้เห็นว่าเข้าเงื่อนไข ได้แก่ `beam-free`, `big-pickle`, `deepseek-v4.1-flash-free`, `flint-40b-free`, `glm-5.3-flash-free`, `hy4-flash-free`, `iceman-free`, `inkling-2-small-free`, `longcat-2.5-free`, `mimo-v2.6-flash-free`, `nemotron-3.5-lightning-free`, `nemotron-3.5-super-vl-free` (ทั้งหมดขึ้นต้น `opencode/`) ถ้า key ทำให้มีรุ่นเสียเงินโผล่ในรายการ ห้ามเลือก
- **API key ห้ามอยู่ในรีโป ในแชต หรือใน prompt ของเอเจนต์** เก็บในที่เก็บ credential ของ OpenCode หรือ environment variable เท่านั้น

## ทางเลือก: subagent ของ OMC (ไม่ต้องมี worktree แยก)
ถ้างานฝั่ง Claude เบา (ตรวจแผน ตรวจเอกสาร ตรวจ diff เล็ก) ใช้ `verifier`, `code-reviewer`, `designer`, `writer` ของ OMC แทนการเปิด worker Claude แยกได้ ห้ามส่ง `model=fable`
