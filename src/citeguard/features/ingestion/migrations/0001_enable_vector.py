from django.db import migrations


class Migration(migrations.Migration):
    initial = True
    dependencies = []  # noqa: RUF012 - Django migration API uses mutable class attributes
    operations = [  # noqa: RUF012 - Django migration API uses mutable class attributes
        migrations.RunSQL(
            "CREATE EXTENSION IF NOT EXISTS vector;",
            reverse_sql="DROP EXTENSION IF EXISTS vector;",
        )
    ]
