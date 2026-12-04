from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0021_disable_admin_phone_login'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='user',
            name='fcm_token',
        ),
    ]
