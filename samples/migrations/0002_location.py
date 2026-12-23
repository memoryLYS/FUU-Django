from django.db import migrations, models
from django.utils.translation import gettext_lazy as _

def seed_locations(apps, schema_editor):
    Sample = apps.get_model('samples', 'Sample')
    StockLog = apps.get_model('samples', 'StockLog')
    Location = apps.get_model('samples', 'Location')
    names = set(Sample.objects.exclude(location='').values_list('location', flat=True))
    names.update(StockLog.objects.exclude(from_location='').values_list('from_location', flat=True))
    names.update(StockLog.objects.exclude(to_location='').values_list('to_location', flat=True))
    for name in names:
        if name and name.strip():
            Location.objects.get_or_create(name=name.strip())


class Migration(migrations.Migration):
    dependencies = [('samples', '0001_initial')]
    operations = [
        migrations.CreateModel(
            name='Location',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=100, unique=True, verbose_name=_('Location 名称'))),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name=_('创建时间'))),
            ],
            options={'ordering': ['name'], 'verbose_name': 'Location', 'verbose_name_plural': 'Locations'},
        ),
        migrations.RunPython(seed_locations, migrations.RunPython.noop),
    ]
