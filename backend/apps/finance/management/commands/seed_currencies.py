from django.core.management.base import BaseCommand
from apps.finance.models import Currency


CURRENCIES = [
    ("AFN", "Afghan Afghani", "؋", 2),
    ("USD", "US Dollar", "$", 2),
    ("EUR", "Euro", "€", 2),
    ("GBP", "Pound Sterling", "£", 2),
    ("PKR", "Pakistani Rupee", "₨", 2),
    ("IRR", "Iranian Rial", "﷼", 2),
    ("AED", "UAE Dirham", "د.إ", 2),
    ("SAR", "Saudi Riyal", "﷼", 2),
    ("TRY", "Turkish Lira", "₺", 2),
    ("CNY", "Chinese Yuan", "¥", 2),
    ("INR", "Indian Rupee", "₹", 2),
    ("CAD", "Canadian Dollar", "C$", 2),
    ("AUD", "Australian Dollar", "A$", 2),
    ("CHF", "Swiss Franc", "CHF", 2),
    ("RUB", "Russian Ruble", "₽", 2),
    ("KWD", "Kuwaiti Dinar", "د.ك", 3),
    ("QAR", "Qatari Riyal", "ر.ق", 2),
    ("JPY", "Japanese Yen", "¥", 0),
]


class Command(BaseCommand):
    help = "Create or update the standard NEXORA currency catalog."

    def handle(self, *args, **options):
        created = 0
        updated = 0
        for code, name, symbol, decimal_places in CURRENCIES:
            _, was_created = Currency.objects.update_or_create(
                code=code,
                defaults={
                    "name": name,
                    "symbol": symbol,
                    "decimal_places": decimal_places,
                    "is_active": True,
                },
            )
            created += int(was_created)
            updated += int(not was_created)
        self.stdout.write(self.style.SUCCESS(
            f"Currency catalog ready. Created: {created}; updated: {updated}."
        ))
