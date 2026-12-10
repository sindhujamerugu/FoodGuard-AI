# Hand-written migration — adds RESTAURANT_CLAIM_APPROVED and
# RESTAURANT_CLAIM_REJECTED to the Notification.event_type choices.
#
# No data migration needed: existing records that used COMPLAINT_STATUS_CHANGED
# for claim events are preserved as-is; they were never broken, just
# semantically imprecise. New events will use the correct types from now on.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('notifications', '0003_add_feedback_event_types'),
    ]

    operations = [
        migrations.AlterField(
            model_name='notification',
            name='event_type',
            field=models.CharField(
                choices=[
                    ('REPORT_SUBMITTED', 'Report Submitted'),
                    ('REPORT_STATUS_CHANGED', 'Report Status Changed'),
                    ('AI_ANALYSIS_COMPLETED', 'AI Analysis Completed'),
                    ('COMPLAINT_SUBMITTED', 'Complaint Submitted'),
                    ('COMPLAINT_STATUS_CHANGED', 'Complaint Status Changed'),
                    ('ESCALATION_CREATED', 'Escalation Created'),
                    ('ESCALATION_UPDATED', 'Escalation Updated'),
                    ('OFFICER_ASSIGNED', 'Officer Assigned (Prototype)'),
                    ('OFFICER_ESCALATED', 'Complaint Escalated to Next Level (Prototype)'),
                    ('FEEDBACK_SUBMITTED', 'Feedback Submitted'),
                    ('FEEDBACK_APPROVED', 'Feedback Approved'),
                    ('FEEDBACK_REJECTED', 'Feedback Reviewed'),
                    ('RESTAURANT_CLAIM_APPROVED', 'Restaurant Claim Approved'),
                    ('RESTAURANT_CLAIM_REJECTED', 'Restaurant Claim Rejected'),
                ],
                db_index=True,
                max_length=30,
                verbose_name='event type',
            ),
        ),
    ]
