# NEXORA SARAFI

سامانه مدیریت صرافی چندسازمانی با Backend مبتنی بر Django و رابط وب React/Vite.

## اسناد
- [وضعیت واقعی و کارهای باقی‌مانده](docs/PROJECT-STATUS.md)
- [راهنمای راه‌اندازی ویندوز](docs/LOCAL-SETUP-FA.md)
- [مشخصات محصول](docs/FINAL-PROJECT-SPECIFICATION.md)
- [گردش‌کار شمارش فزیکی صندوق](docs/CASHBOX-COUNTS.md)
- [گردش‌کار باز و بسته‌کردن شیفت صندوق](docs/CASHBOX-SHIFTS.md)
- [حساب‌های بانکی و تطبیق صورت‌حساب](docs/BANK-ACCOUNTS.md)\n- [ثبت مصارف و عواید نقدی](docs/CASH-VOUCHERS.md)
- [معماری Backend](docs/architecture/BACKEND-ARCHITECTURE.md)

## ساختار
- `backend/`: API و منطق سرور
- `frontend/`: رابط وب React
- `docs/`: مشخصات، وضعیت و راهنماها
- `database/`, `security/`, `sync/`, `ai/`: اسناد و طرح‌های توسعه

## راه‌اندازی محلی در Windows PowerShell

از ریشه پروژه، در ترمینال اول:

```powershell
Copy-Item .env.example .env
cd backend
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py check
python manage.py createsuperuser
python manage.py runserver
```

در ترمینال دوم:

```powershell
cd frontend
npm install
npm run dev
```

Backend در `http://127.0.0.1:8000/` و Vite در آدرسی که ترمینال نمایش می‌دهد اجرا می‌شود. برای ورود، حساب کاربری را با دستور `createsuperuser` بساز.

## تنظیم PostgreSQL

در فایل `.env` مقدار `DB_ENGINE=postgres` را تعیین و `DB_NAME`، `DB_USER`، `DB_PASSWORD`، `DB_HOST` و `DB_PORT` را تنظیم کن. پیش از استقرار عمومی باید کلید محرمانه یکتا، DEBUG خاموش، دامنه‌های مجاز محدود، HTTPS، پشتیبان‌گیری و بازیابی آزمایش‌شده تنظیم شوند.

## بررسی کیفیت

CI از Python 3.14 استفاده می‌کند و Migrationها، تست‌های Backend، بررسی Django و ساخت Frontend را اجرا می‌کند.

آخرین اجرای کامل کد تأییدشده: [GitHub Actions #47768470599](https://github.com/enkarimrahmani-debug/NEXORA-SARAFI/actions/runs/47768470599) — هر دو Job موفق؛ 97 تست Backend موفق، Migrationها بدون تغییر جاافتاده، اعمال Migrationها موفق، Django system check موفق و Frontend build موفق.

## محدودیت مهم

این مخزن هنوز محصول کامل یا آماده استفاده با پول واقعی نیست. همگام‌سازی آفلاین، اپ‌های Android/iOS، چندزبانه‌سازی کامل، AI، تسویه چندارزی و شبکه‌های بیرونی حواله، HR/Payroll، تطبیق حساب‌ها و بستن دوره مالی، بازبینی مستقل امنیت و الزامات قانونی هنوز نیازمند کار هستند. پیش از استفاده عملیاتی، بازبینی مستقل امنیت و حسابداری، PostgreSQL، پشتیبان‌گیری و بازیابی و بررسی مقررات محل فعالیت ضروری است.


## Cashbox operations

Physical cash count, shortage/overage reconciliation, and maker-checker shift opening/closing are implemented. See [Cashbox count workflow](docs/CASHBOX-COUNTS.md) and [Cashbox shift workflow](docs/CASHBOX-SHIFTS.md) for permissions, integrity controls, and ledger posting behavior.
