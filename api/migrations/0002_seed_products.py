from decimal import Decimal

from django.db import migrations

PRODUCTOS = [
    ('Laptop Lenovo ThinkPad', Decimal('2500.00'), 10, 'Computo'),
    ('Mouse inalambrico', Decimal('45.90'), 50, 'Accesorios'),
    ('Teclado mecanico', Decimal('180.00'), 25, 'Accesorios'),
    ('Monitor 27" 4K', Decimal('899.00'), 8, 'Monitores'),
    ('Webcam HD 1080p', Decimal('120.50'), 30, 'Accesorios'),
]


def seed(apps, schema_editor):
    Product = apps.get_model('api', 'Product')
    for nombre, precio, stock, categoria in PRODUCTOS:
        Product.objects.get_or_create(
            nombre=nombre,
            defaults={'precio': precio, 'stock': stock, 'categoria': categoria},
        )


def unseed(apps, schema_editor):
    Product = apps.get_model('api', 'Product')
    Product.objects.filter(nombre__in=[p[0] for p in PRODUCTOS]).delete()


class Migration(migrations.Migration):
    dependencies = [('api', '0001_initial')]
    operations = [migrations.RunPython(seed, unseed)]
