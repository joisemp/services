from django.db import migrations


def disable_admin_phone_login(apps, schema_editor):
    User = apps.get_model('core', 'User')
    User.objects.filter(
        user_type__in=['central_admin', 'space_admin'],
        allow_phone_login=True,
    ).update(allow_phone_login=False)


def noop_reverse(apps, schema_editor):
    # Irreversible on purpose: we do not re-enable admin phone login.
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0020_rename_update_related_issue_to_related_ticket'),
    ]

    operations = [
        migrations.RunPython(disable_admin_phone_login, noop_reverse),
    ]
