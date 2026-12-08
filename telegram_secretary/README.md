# منشی تلگرام — نسخهٔ آزمایشی

ربات تلگرام املاک که با مدل محلی Ollama کار می‌کند: مشتری فارسی می‌پرسد، برنامه
قبل از مدل فهرست املاک را قطعی جست‌وجو می‌کند، و مدل فقط جواب را جمله‌بندی می‌کند.
مسیر داده‌ها پیش‌فرض پوشهٔ پروژه است و با `SHERKAT_DATA_DIR` قابل تغییر است.

## فایل‌ها

| فایل | کار |
|---|---|
| `bot.py` | اتصال به Telegram با long polling، جلوگیری از پیام تکراری (`update_id`) و هرس تاریخچه در شروع |
| `core.py` | فقط مسیر دیتابیس + `dispatch()`؛ تصمیم می‌گیرد مدیر است یا مشتری |
| `admin_router.py` | پیام‌های مدیر: فرمان‌ها، سؤال سیستمی، فایل، املاک، یادداشت، در نهایت ایجنت |
| `customer_router.py` | پیام‌های مشتری: ثبت، اعلان به مدیر، ارجاع، یک نوبت مدل (بدون ابزار) |
| `property_service.py` | «آیا سؤال ملکی است؟» → جست‌وجو → جمله‌بندی مدل با fallback خام |
| `properties.py` | موتور جست‌وجو و فیلترها (فارسی/انگلیسی، اتاق/خواب، قیمت، شهر…) |
| `memory_service.py` | تاریخچه و de-duplication در SQLite + یادداشت‌های بلندمدت |
| `intents.py` | تشخیص قطعی نیت، با یک فهرست کلمه برای هر سطح سخت‌گیری |
| `prompts.py` | همهٔ پرامپت‌های مدل |
| `system_info.py` | جواب قطعی `/status`، مدل فعلی، محل فایل املاک، خواندن فایل صریح |
| `customer_flow.py` | مراحل مشتری (ثبت، اعلان، جست‌وجو، پاسخ) |
| `admin_commands.py` | دستورهای اسلش مدیر |
| `supervisor.py` | روشن/خاموش کردن ربات + چرخهٔ مدل Ollama (unload/load/حافظه) |
| `panel.py` | پنل کنترل Tkinter |
| `properties.xlsx` | فهرست املاک (شیت `properties` + شیت `راهنما`) |
| `business_info.txt` | اطلاعات کسب‌وکار برای پاسخ مشتری — **همین را ویرایش کنید** |
| `config.example.env` | الگوی تنظیمات؛ `config.env` را از آن بسازید (توکن در `.gitignore`) |
| `secretary.sqlite3` | خودکار ساخته می‌شود؛ پیام‌ها و حالت پاسخ‌دهی مشتریان |
| `memory.json` | حافظهٔ بلندمدت همین ربات، جدا از حافظهٔ خط فرمان |

### دربارهٔ `agent_local.py`

`agent_local.py` **کپی ایجنت نیست**. فقط پکیج مشترک `assistant_sandbox` را
import می‌کند (`from assistant_sandbox import assistant`) و همهٔ ابزارها، حافظه و
حلقهٔ مدل را از همان یک نسخه می‌گیرد؛ فقط محل فایل حافظه را به
`telegram_secretary/memory.json` تغییر می‌دهد تا آزمایش‌های ربات، حافظهٔ خط فرمان
را خراب نکنند. نسخهٔ کپی جدا نسازید: هر باگ باید در یک جا اصلاح شود.

## آماده‌سازی

```powershell
cd "E:\sherkat2_portable_fixed-4 ChatGPT+claude patch\sherkat2"
pip install -r requirements.txt
Copy-Item telegram_secretary\config.example.env telegram_secretary\config.env
notepad telegram_secretary\config.env      # TELEGRAM_BOT_TOKEN و ADMIN_CHAT_ID
notepad telegram_secretary\business_info.txt
```

`ADMIN_CHAT_ID` را با فرستادن `/id` از حساب خصوصی خودتان به ربات پیدا کنید.
توکن را در چت برای کسی نفرستید.

## اجرا

```powershell
python telegram_secretary\panel.py     # پنل: Start / Stop / Test model / Unload model
python telegram_secretary\bot.py       # اجرای مستقیم بدون پنل
```

- **Stop** فقط ربات را متوقف می‌کند؛ مدل در حافظهٔ Ollama می‌ماند.
- **Unload model** (ردیف «Model memory») مدل را با `ollama stop` آزاد می‌کند و
  RAM/VRAM را گزارش می‌دهد. هنگام تغییر مدل هم همین ترتیب خودکار اجرا می‌شود.

## فهرست املاک

`properties.xlsx` → شیت `properties`. فقط ردیف‌هایی که `وضعیت` آن‌ها **موجود**
یا **رزرو** است به مشتری می‌رسند. `اتاق` با `خواب` یکی نیست: «۲ اتاقه» یعنی
دقیقاً ۲ اتاق، و برای ملک تجاری `خواب` خالی می‌ماند. آدرس دقیق به مشتری نشان
داده نمی‌شود مگر مدیر بخواهد. سرسطرها را عوض نکنید.

## تست‌ها

```powershell
cd telegram_secretary
python test_bot.py
python test_architecture.py
python test_portability.py
python test_properties.py
cd ..\assistant_sandbox
python test_assistant.py
```

همه آفلاین‌اند: نه تلگرام، نه Ollama واقعی، و هیچ فایلی داخل پوشهٔ پروژه نمی‌سازند
(فایل‌های موقت فقط در پوشهٔ موقت سیستم).

## محدودیت‌های نسخهٔ آزمایشی

- پیام‌ها در SQLite محلی ثبت می‌شوند؛ صف ارسال پایدار و رسید تضمین‌شده نداریم.
  تاریخچه در شروع به ۲۰۰ پیام برای هر چت هرس می‌شود.
- پاسخ مدل می‌تواند نادرست باشد. اعداد و ملک‌ها از فایل خوانده می‌شوند، ولی جمله
  را مدل می‌سازد؛ قبل از استفاده با مشتری واقعی بازبینی کنید.
- فقط متن و چت خصوصی؛ تصویر/صدا، تقویم و CRM پیاده‌سازی نشده‌اند.
- long polling است: دو نسخهٔ هم‌زمان با یک توکن، یا همراه با webhook، کار نمی‌کند.
