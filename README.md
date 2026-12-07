# NEXORA SARAFI

سامانه مدیریت صرافی با پشتیبانی از دری، پشتو و انگلیسی؛ طراحی‌شده با رویکرد Offline-first و معماری Hybrid.

## اسناد مهم
- [وضعیت واقعی و کارهای باقی‌مانده](docs/PROJECT-STATUS.md)
- [راهنمای راه‌اندازی ویندوز](docs/LOCAL-SETUP-FA.md)
- [مشخصات نهایی محصول](docs/FINAL-PROJECT-SPECIFICATION.md)

## ساختار
- `backend/`: API و منطق سرور با Django و Django REST Framework
- `frontend/`: رابط کاربری React و Vite
- `database/`: اسناد و طرح‌های دیتابیس
- `ai/`: مستندات و کدهای آینده هوش مصنوعی
- `sync/`: طراحی همگام‌سازی آفلاین
- `security/`: سیاست‌ها و مستندات امنیت
- `docs/`: مستندات محصول و معماری
- `tests/`: آزمایش‌های یکپارچه

## شروع Backend (Windows PowerShell)
```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
py manage.py check
py manage.py runserver
```
Backend در `http://127.0.0.1:8000/` اجرا می‌شود.

## شروع Frontend
نیاز به نصب Node.js LTS دارد:
```powershell
cd frontend
npm install
npm run dev
```

## وضعیت فعلی پیاده‌سازی

در مخزن فعلی، پایه‌های زیر پیاده‌سازی شده‌اند:
- ورود و خروج با نشست Django و محافظت CSRF
- سازمان‌ها، عضویت کاربران، شعبه‌ها، نقش‌ها و مجوزهای سازمانی
- جداسازی داده‌ها بر اساس سازمان و محدودیت دسترسی شعبه
- مشتریان، ارزها، نرخ‌ها، صندوق‌ها و معاملات پیش‌نویس
- ثبت نهایی معاملات با دفتر دوطرفه و گردش برگشت از طریق سند معکوس
- مانده صندوق‌ها، گزارش معاملات، داشبورد و رویدادهای امنیتی زنجیره‌ای
- رابط React راست‌به‌چپ و خروجی CSV برای فهرست‌ها

بخش‌هایی مانند همگام‌سازی آفلاین واقعی، اپلیکیشن‌های Android/iOS، چندزبانه‌سازی کامل، قابلیت‌های AI، اتصال کامل همه صفحات و عملیات گسترده حسابداری/منابع بشری هنوز نیازمند توسعه‌اند. داده‌های نمونه در صفحات متصل‌نشده ممکن است نمایشی باشند.

## راه‌اندازی Backend در Windows PowerShell

از ریشه پروژه:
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

Backend در `http://127.0.0.1:8000/` اجرا می‌شود. اگر از نسخه دیگری از Python استفاده می‌کنی، دستور ساخت محیط مجازی را مطابق همان نسخه تغییر بده.

## راه‌اندازی Frontend

در پنجره جداگانه PowerShell:
```powershell
cd frontend
npm install
npm run dev
```

## PostgreSQL و استقرار

برای استفاده با PostgreSQL، در فایل `.env` مقدار `DB_ENGINE=postgres` را تنظیم و مقادیر `DB_NAME`، `DB_USER`، `DB_PASSWORD`، `DB_HOST` و `DB_PORT` را تکمیل کن. برای استقرار عمومی:
- `DJANGO_DEBUG=False`
- یک `DJANGO_SECRET_KEY` تصادفی و محرمانه تعیین کن
- `DJANGO_ALLOWED_HOSTS` را به دامنه‌های واقعی محدود کن
- `DJANGO_CSRF_TRUSTED_ORIGINS` را با مبدأهای HTTPS واقعی تکمیل کن
- HTTPS را در سرور تنظیم کن و `DJANGO_SECURE_SSL_REDIRECT=True` را فعال نگه دار
- از پایگاه داده و فایل‌های پشتیبان نسخه پشتیبان رمزگذاری‌شده تهیه کن

## بررسی کیفیت

Migrationهای اولیه در مخزن ثبت شده‌اند؛ اگر مدل‌ها تغییر کرد، ابتدا با `python manage.py makemigrations` فایل migration جدید بساز و آن را همراه تغییر مدل commit کن. CI نبودن migrationهای لازم را بررسی می‌کند.


آخرین اجرای کامل تأییدشده برای commit `90bfc84` موفق بوده است: 59 تست Backend، بررسی Django، بررسی migrationها و ساخت Frontend. تغییرات صرفاً مستنداتی بعد از آن ثبت شده‌اند. موفقیت CI جایگزین اجرای محلی و بازبینی مستقل امنیت/حسابداری نیست. پس از نصب وابستگی‌ها:
```powershell
cd backend
python manage.py test
```

این نسخه هنوز پیش از استفاده با پول واقعی یا داده‌های حساس مشتری، به اجرای کامل تست‌ها، بازبینی مستقل امنیت و حسابداری، تنظیم PostgreSQL، پشتیبان‌گیری و بررسی الزامات قانونی محل فعالیت نیاز دارد.
