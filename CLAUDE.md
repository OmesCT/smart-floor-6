@AGENTS.md

## เฉพาะ Claude (มีผลภายใต้ hackathon/ เท่านั้น)

- **ทับกฎส่วนกลางข้อ "ส่งโค้ดไป `executor`"** ที่นี่โค้ดผลิตภัณฑ์เขียนโดยเอเจนต์ Antigravity ผ่าน Orca ใน worktree แยกต่องาน ตาม `team/routing.md` ไม่ใช่ `executor`
- **Claude ทำได้:** วางแผน ออกแบบ รีวิว ตรวจ ตัดสิน เขียนเอกสาร/สไลด์/สคริปต์ และแก้โค้ดเล็กน้อยเมื่อผู้ใช้อนุมัติ
- **บทบาทฝั่ง Claude** ใช้ได้ทั้ง Orca worker ใน worktree แยก หรือ subagent ของ OMC ที่มีอยู่แล้ว (`planner`, `designer`, `verifier`, `code-reviewer`, `writer`) เลือกตัวที่เบากว่าเมื่องานไม่ต้องใช้ worktree แยก
- **ห้ามส่ง `model=fable`** ให้ subagent ใดเด็ดขาด ใช้ `opus` หรือ `sonnet` ตามตารางใน `team/routing.md`
- กฎ "ผู้เขียนกับผู้ตรวจต้องแยกกัน" ของ OMC ยังใช้อยู่ และตรงกับกฎข้อ 3 ใน `AGENTS.md`
