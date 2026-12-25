from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("website", "0012_publication_receipt"),
    ]

    operations = [
        migrations.AddField(
            model_name="meeting",
            name="captions_path",
            field=models.CharField(blank=True, default="", editable=False, max_length=80),
        ),
        migrations.AddField(
            model_name="meeting",
            name="captions_release_sha256",
            field=models.CharField(blank=True, default="", editable=False, max_length=64),
        ),
    ]
