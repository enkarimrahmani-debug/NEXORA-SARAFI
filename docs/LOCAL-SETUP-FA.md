# راه‌اندازی محلی NEXORA SARAFI در ویندوز

این راهنما برای اجرای نسخه توسعه روی Windows و PowerShell است. قبل از اجرا، آخرین کد را از شاخه `main` دریافت کنید.

## ۱) دریافت آخرین نسخه

```powershell
cd "D:\New folder\NEXORA-SARAFI"
git pull origin main
```

اگر Git اعلام کرد فایل محلی تغییر کرده، از `git reset --hard` یا `git stash pop` استفاده نکنید؛ ابتدا تغییرات محلی را بررسی کنید.

## ۲) آماده‌سازی Backend

```powershell
cd "D:\New folder\NEXORA-SARAFI\backend"
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py makemigrations organizations branches accounts finance
python manage.py migrate
python manage.py seed_currencies
```

اگر هنوز حساب مدیر ندارید:

```powershell
python manage.py createsuperuser
```

سپس Backend را اجرا کنید:

```powershell
python manage.py runserver 127.0.0.1:8000
```

## ۳) اجرای Frontend

یک پنجره جدید PowerShell باز کنید:

```powershell
cd "D:\New folder\NEXORA-SARAFI\frontend"
npm install
npm run dev
```

مرورگر را در آدرس زیر باز کنید:

`http://127.0.0.1:5173`

## ۴) شروع کار

1. با حسابی که در Django ایجاد کرده‌اید وارد شوید.
2. در اولین ورود، نام سازمان صرافی و شعبه نخست را ثبت کنید.
3. از بخش صندوق‌ها، صندوق‌های مورد نیاز هر شعبه و ارز را ایجاد کنید.
4. موجودی افتتاحیه را هنگام ایجاد صندوق وارد کنید یا از endpoint افتتاحیه استفاده کنید.
5. نرخ‌های خرید و فروش ارز را ثبت کنید.
6. سپس پیش‌نویس معامله بسازید و با مجوز `accounting.post` آن را در دفتر مالی ثبت کنید.

## ۵) بررسی سلامت و آزمایش

در یک پنجره دیگر:

```powershell
cd "D:\New folder\NEXORA-SARAFI\backend"
.\.venv\Scripts\Activate.ps1
python manage.py check
python manage.py test
```

این دستورات هنوز در محیط توسعه کاربر اجرا نشده‌اند. قبل از استفاده واقعی، خروجی آن‌ها باید بررسی و خطاها اصلاح شود.

## وضعیت و محدودیت‌ها

- دیتابیس پیش‌فرض توسعه SQLite است؛ برای استقرار چندکاربره و production، PostgreSQL پیشنهاد می‌شود.
- migrationهای مدل‌های جدید باید با `makemigrations` ساخته و commit شوند.
- آزمون‌های خودکار نوشته شده‌اند اما هنوز اجرا نشده‌اند.
- ماژول‌های حسابداری پیشرفته، حواله، منابع انسانی، همگام‌سازی آفلاین، اپ موبایل، اعلان ایمیلی و برخی عملیات CRUD هنوز کامل نشده‌اند.
- این نسخه را تا پایان آزمایش امنیت، حسابداری و بازیابی نسخه پشتیبان برای پول واقعی استفاده نکنید.
