"""
Hand-written migration — adds ComplaintResponse table.
Entirely additive; no existing tables or data are modified.
"""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('complaints', '0002_add_malayalam_language'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='ComplaintResponse',
            fields=[
                (
                    'id',
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name='ID',
                    ),
                ),
                (
                    'complaint',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name='owner_responses',
                        to='complaints.complaint',
                        verbose_name='complaint',
                    ),
                ),
                (
                    'owner',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name='complaint_responses',
                        to=settings.AUTH_USER_MODEL,
                        verbose_name='restaurant owner',
                    ),
                ),
                (
                    'response_text',
                    models.TextField(verbose_name='response text'),
                ),
                (
                    'submitted_at',
                    models.DateTimeField(auto_now_add=True, db_index=True),
                ),
                (
                    'updated_at',
                    models.DateTimeField(auto_now=True),
                ),
            ],
            options={
                'verbose_name': 'complaint response',
                'verbose_name_plural': 'complaint responses',
                'ordering': ['-submitted_at'],
            },
        ),
        migrations.AddConstraint(
            model_name='complaintresponse',
            constraint=models.UniqueConstraint(
                fields=['complaint', 'owner'],
                name='unique_response_per_owner_per_complaint',
            ),
        ),
    ]
