# NEXORA SARAFI

سامانه مدیریت صرافی با پشتیبانی از دری، پشتو و انگلیسی؛ طراحی‌شده با رویکرد Offline-first و معماری Hybrid.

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

## نکته
این بسته، اسکلت اولیه پروژه است؛ هنوز عملیات مالی واقعی، دیتابیس نهایی، احراز هویت تولیدی، همگام‌سازی و قابلیت‌های AI پیاده‌سازی نشده‌اند. قبل از استفاده واقعی باید طراحی امنیت، حسابداری و الزامات قانونی بازبینی و آزمایش شوند.
