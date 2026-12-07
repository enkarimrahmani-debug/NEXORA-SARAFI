# راه‌اندازی محلی NEXORA SARAFI در Windows / PowerShell

این راهنما برای اجرای نسخه توسعه شاخه `main` است. پیش از اجرا، تغییرات محلی خود را حفظ کنید و آخرین نسخه را دریافت نمایید.

## ۱. دریافت آخرین نسخه

```powershell
cd "D:\New folder\NEXORA-SARAFI"
git pull origin main
```

اگر Git درباره تغییرات محلی هشدار داد، قبل از هر reset یا stash، تغییرات را بررسی کنید.

## ۲. آماده‌سازی Backend

از پوشه backend اجرا کنید. اگر محیط مجازی پروژه از قبل ساخته شده، همان را فعال نمایید:

```powershell
cd "D:\New folder\NEXORA-SARAFI\backend"
if (Test-Path ".\.venv\Scripts\Activate.ps1") {
    .\.venv\Scripts\Activate.ps1
} elseif (Test-Path "..\.venv\Scripts\Activate.ps1") {
    ..\.venv\Scripts\Activate.ps1
} else {
    py -3.14 -m venv .venv
    .\.venv\Scripts\Activate.ps1
}
python -m pip install -r requirements.txt
```

فایل‌های migration اولیه اکنون در مخزن ثبت شده‌اند. برای آماده‌سازی دیتابیس فقط migrationهای موجود را اجرا کنید:

```powershell
python manage.py migrate
python manage.py seed_currencies
python manage.py check
```

اگر مسیر محیط مجازی تو متفاوت است، فقط دستور فعال‌سازی را با مسیر واقعی همان محیط جایگزین کن. پروژه برای Python 3.14 و Django 5.2 آزمایش CI دارد.

اگر هنوز حساب مدیر نداری:

```powershell
python manage.py createsuperuser
```

Backend را اجرا کن:

```powershell
python manage.py runserver 127.0.0.1:8000
```

## ۳. اجرای Frontend

یک پنجره جداگانه PowerShell باز کن:

```powershell
cd "D:\New folder\NEXORA-SARAFI\frontend"
npm install
npm run dev
```

مرورگر:

`http://127.0.0.1:5173`

## ۴. شروع کار

1. با حساب مدیر Django وارد شو.
2. در اولین ورود، نام سازمان صرافی و شعبه نخست را بساز.
3. از بخش صندوق‌ها، برای شعبه و ارزهای مورد نیاز صندوق بساز.
4. نرخ خرید و فروش ارز را ثبت کن.
5. مشتری را ثبت کن.
6. پیش‌نویس معامله ایجاد کن.
7. پس از بررسی اطلاعات و با مجوز مناسب، معامله را ثبت نهایی کن.
8. برای اصلاح معامله ثبت‌شده از عملیات برگشت با دلیل استفاده کن؛ رکورد دفترکل نباید مستقیم ویرایش یا حذف شود.
9. برای کارمندان، نقش و شعبه مجاز را جداگانه تعیین کن.

## ۵. اجرای بررسی‌ها

از پوشه backend:

```powershell
python manage.py check
python manage.py test
```

از پوشه frontend:

```powershell
npm run build
```

آخرین CI مخزن برای commit `b072bf2` موفق شده و 53 تست Backend را گذرانده است؛ اجرای محلی هنوز باید روی کمپیوتر خودت بررسی شود.

## ۶. دیتابیس و امنیت

- SQLite فقط برای توسعه محلی است.
- برای استقرار چندکاربره، PostgreSQL را تنظیم کن و متغیرهای `.env.example` را با مقادیر امن تکمیل کن.
- `DJANGO_DEBUG=False`، کلید محرمانه یکتا، دامنه‌های مجاز و HTTPS باید پیش از استقرار تنظیم شوند.
- فایل `.env` و رمزها را در Git ثبت نکن.
- پیش از استفاده عملیاتی، پشتیبان‌گیری و بازیابی آن را آزمایش کن.

## محدودیت‌های نسخه فعلی

حواله، معاشات و منابع انسانی، اپ Android/iOS، همگام‌سازی آفلاین، MFA، دعوت‌نامه ایمیلی و گزارش‌های پیشرفته هنوز تکمیل نشده‌اند. CI بررسی می‌کند که تغییرات مدل بدون فایل migration باقی نمانده باشند.

این نسخه را تا پایان بررسی امنیت، حسابداری و الزامات قانونی برای پول واقعی استفاده نکن.
