# waleed-vbr-mcp

**اللغة:** [English](README.md) | العربية

خادم **بروتوكول نموذج اللغة (MCP)** خفيف يمنح المساعدات الذكية وصولاً للقراءة فقط
إلى خادم **Veeam Backup & Replication** عبر واجهة REST الأصلية الخاصة به.
بدون SDK من Veeam، وبدون حاويات (containers)، وبدون أي بيانات اعتماد داخل الكود.

## لماذا

خوادم "Veeam MCP" المجتمعية تظهر وتختفي. هذا الخادم يتكون من نحو 200 سطر
من Python بسيط الاعتماديات يتحدث مباشرةً مع واجهة VBR REST الموثقة
(`https://<server>:9419/api/v1/...`، مصادقة Bearer عبر `/api/oauth2/token`)،
حتى تكون أنت مالك للواجهة بأكملها وتتمكن من تدقيق كل سطر قبل أن يلمس
بنية النسخ الاحتياطي لديك.

المشروع المرافق: [waleed-vone-mcp](https://github.com/xWaLeEdOoOx/waleed-vone-mcp)
(يغطي بيانات المراقبة والتقارير في Veeam ONE).

## الأدوات

| الأداة | نقطة النهاية | الغرض |
|---|---|---|
| `veeam_connection_test` | `/api/oauth2/token` | التحقق من الاتصال وبيانات الاعتماد |
| `veeam_job_states` | `/api/v1/jobs/states` | حالة المهام، آخر نتيجة، التقدم، موعد التشغيل القادم |
| `veeam_task_sessions` | `/api/v1/taskSessions` | سجل جلسات النسخ والاستعادة والتكرار وفحص الفيروسات |
| `veeam_automation_sessions` | `/api/v1/automation/sessions` | جلسات البنية التحتية والأتمتة |
| `veeam_repositories` | `/backupInfrastructure/repositories/states` | سعة وحالة مستودعات النسخ |
| `veeam_backups` | `/backups` | النسخ المخزنة لكل مهمة (الحجم، الحالة) |
| `veeam_restore_points` | `/restorePoints` | نقاط الاستعادة المتاحة |
| `veeam_session_details` | `/sessions/{id}` | تفاصيل كاملة لجلسة واحدة |
| `veeam_session_logs` | `/taskSessions/{id}/logs` | سجل المهمة — سبب فشلها |
| `veeam_managed_servers` | `/backupInfrastructure/managedServers` | خوادم vCenter/Hyper-V والوكلاء |
| `veeam_proxies` | `/backupInfrastructure/proxies/states` | حالات وأدوار البروكسي |
| `veeam_malware_events` | `/malwareDetection/events` | إصابات الفحص من الفيروسات/الفدية |
| `veeam_license` | `/license` + `/license/capacity` | الترخيص واستخدام السعة |

جميع الأدوات **للقراءة فقط** بحكم التصميم. ابدأ بأقل صلاحيات ممكنة في Veeam
مثل دور *Veeam Backup Viewer*.

## الإعداد

```bash
git clone https://github.com/<you>/waleed-vbr-mcp.git
cd waleed-vbr-mcp
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
cp .env.example .env   # ثم عدّل: المضيف، المستخدم، كلمة المرور
```

المتطلبات على جانب Veeam:

1. تفعيل خدمة REST API على خادم النسخ الاحتياطي (المنفذ 9419 افتراضياً؛ 443 في الإصدار 13.1 وأحدث).
2. حساب محلي في Veeam بدور للقراءة فقط (الأدوار المخصصة **غير مسموح**
   لمصادقة Token — استخدم دوراً مدمجاً مثل *Veeam Backup Viewer*).
3. السماح في جدار الحماية للاتصال بمنفذ 9419 من مضيف MCP.
4. إذا كان الخادم يستخدم شهادة موقعة ذاتياً (self-signed)، اضبط
   `VEEAM_VERIFY_TLS=false` (أو الأفضل: استبدل الشهادة بشهادة موثوقة في الإنتاج).

## إعداد عميل MCP (stdio)

أي عميل MCP يعمل. مثال للتسجيل في Claude Desktop أو MetaMCP عبر stdio:

```json
{
  "mcpServers": {
    "veeam": {
      "command": "/path/to/waleed-vbr-mcp/.venv/bin/veeam-mcp",
      "env": {
        "VEEAM_HOST": "backup01.example.com",
        "VEEAM_PORT": "9419",
        "VEEAM_USER": "veeam-ro",
        "VEEAM_PASSWORD": "***",
        "VEEAM_VERIFY_TLS": "true"
      }
    }
  }
}
```

أو تشغيله مباشرةً: `python -m veeam_mcp.server`.

### نقل Streamable HTTP

بدلاً من stdio، يمكن للخادم تقديم Streamable HTTP على `http://HOST:PORT/mcp`:

```bash
MCP_TRANSPORT=http MCP_HOST=127.0.0.1 MCP_PORT=8801 .venv/bin/veeam-mcp
```

نقطة HTTP **لا تحتوي على مصادقة** — أبقها على loopback أو ضعها خلف وسيط بروكسي
يضيف المصادقة. المنفذ الافتراضي 8801 (و8802 في مشروع VONE المرافق) بحيث يمكن
تشغيلهما جنباً إلى جنب.

لـ MetaMCP: سجّل هذا الأمر كمصدر (upstream server)، ثم اعرض نقطة MetaMCP
المجمّعة لعملائك كالمعتاد.

## ملاحظات أمنية

- بيانات الاعتماد تأتي **فقط** من متغيرات البيئة / `.env` (وملف `.env` مستثنى من git).
- يتم الاحتفاظ بالرموز (tokens) في الذاكرة فقط، وتحديثها عند انتهاء صلاحيتها، وعدم تسجيلها في السجلات أبداً.
- الخادم تنفيذ طلبات GET فقط — لا يستطيع بدء أو إيقاف أو استرجاع أي مهام.

## الترخيص

MIT
