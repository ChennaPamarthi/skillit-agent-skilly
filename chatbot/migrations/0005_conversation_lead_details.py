from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("chatbot", "0004_drivefolderconfig")]

    operations = [
        migrations.AddField(
            model_name="conversation",
            name="first_name",
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name="conversation",
            name="email",
            field=models.EmailField(blank=True, max_length=254),
        ),
        migrations.AddField(
            model_name="conversation",
            name="phone",
            field=models.CharField(blank=True, max_length=32),
        ),
        migrations.AddField(
            model_name="conversation",
            name="lead_sent_to_crm",
            field=models.BooleanField(default=False),
        ),
    ]
