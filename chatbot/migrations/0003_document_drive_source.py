from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("chatbot", "0002_conversation_alter_document_processing_status_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="document",
            name="source_key",
            field=models.CharField(blank=True, db_index=True, default="", max_length=255),
        ),
        migrations.AddField(
            model_name="document",
            name="source_hash",
            field=models.CharField(blank=True, default="", max_length=64),
        ),
    ]
