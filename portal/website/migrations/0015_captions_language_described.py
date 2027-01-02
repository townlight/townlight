from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("website", "0014_records_requests"),
    ]

    operations = [
        migrations.AddField(
            model_name="meeting",
            name="captions_language",
            field=models.CharField(blank=True, default="", editable=False, max_length=16),
        ),
        migrations.AddField(
            model_name="meeting",
            name="described_path",
            field=models.CharField(blank=True, default="", editable=False, max_length=80),
        ),
        migrations.AddField(
            model_name="meeting",
            name="described_release_sha256",
            field=models.CharField(blank=True, default="", editable=False, max_length=64),
        ),
    ]
