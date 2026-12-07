from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("website", "0011_parks_catalog_operations"),
    ]

    operations = [
        migrations.AddField(
            model_name="publicationcursor",
            name="correlation_id",
            field=models.CharField(blank=True, default="", max_length=200),
        ),
        migrations.AddField(
            model_name="publicationcursor",
            name="receipt_id",
            field=models.UUIDField(blank=True, null=True),
        ),
    ]
