from django.conf import settings
from django.contrib.postgres.operations import TrigramExtension
from django.contrib.postgres.indexes import GinIndex
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone
import apps.marketplace.validators
from datetime import timedelta


def grant_legacy_verification_grace(apps, schema_editor):
    """Keep existing reviewed listings live while they receive a fresh check."""
    Lawyer = apps.get_model('marketplace', 'LawyerProfile')
    Firm = apps.get_model('marketplace', 'FirmProfile')
    Check = apps.get_model('marketplace', 'ProfessionalVerificationCheck')
    now = django.utils.timezone.now()
    expires_at = now + timedelta(days=90)

    for model, target_field, subject in (
        (Lawyer, 'lawyer_id', 'advocate_status'),
        (Firm, 'firm_id', 'firm_status'),
    ):
        profiles = model.objects.filter(verified_badge_active=True, status='approved')
        model.objects.filter(pk__in=profiles.values('pk')).update(
            verification_status='verified',
            verification_checked_at=now,
            verification_expires_at=expires_at,
        )
        Check.objects.bulk_create([
            Check(
                **{target_field: profile.pk},
                subject=subject,
                status='verified',
                source_name='Legacy Sheria marketplace review',
                source_reference='90-day migration grace; fresh verification required',
                checked_at=now,
                expires_at=expires_at,
                notes='Created automatically from an active legacy verification badge.',
            )
            for profile in profiles.iterator()
        ], batch_size=500)


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('marketplace', '0015_roster_notification_kinds'),
    ]

    operations = [
        TrigramExtension(),
        migrations.AddField(model_name='marketplaceapplication', name='qualification_summary', field=models.CharField(blank=True, max_length=255)),
        migrations.AddField(model_name='marketplaceapplication', name='professional_role', field=models.CharField(blank=True, max_length=150)),
        migrations.AddField(model_name='marketplaceapplication', name='employer_or_institution', field=models.CharField(blank=True, max_length=200)),
        migrations.AddField(model_name='marketplaceapplication', name='marketplace_terms_accepted_at', field=models.DateTimeField(blank=True, null=True)),
        migrations.AlterField(model_name='marketplaceapplication', name='applicant_type', field=models.CharField(choices=[('advocate', 'Advocate'), ('legal_professional', 'Legal professional (not an advocate)'), ('firm', 'Law Firm')], db_index=True, max_length=20)),

        migrations.AddField(model_name='lawyerprofile', name='professional_kind', field=models.CharField(choices=[('advocate', 'Advocate of the High Court of Kenya'), ('legal_professional', 'Legal professional (not an advocate)')], db_index=True, default='advocate', max_length=24)),
        migrations.AddField(model_name='lawyerprofile', name='admission_number', field=models.CharField(blank=True, max_length=64)),
        migrations.AddField(model_name='lawyerprofile', name='practising_year', field=models.PositiveSmallIntegerField(blank=True, null=True)),
        migrations.AddField(model_name='lawyerprofile', name='qualification_summary', field=models.CharField(blank=True, max_length=255)),
        migrations.AddField(model_name='lawyerprofile', name='employer_or_institution', field=models.CharField(blank=True, max_length=200)),
        migrations.AddField(model_name='lawyerprofile', name='service_modes', field=models.JSONField(blank=True, default=list)),

        migrations.AddField(model_name='firmprofile', name='registration_number', field=models.CharField(blank=True, max_length=80)),
        migrations.AddField(model_name='firmprofile', name='professional_indemnity_expires_at', field=models.DateField(blank=True, null=True)),
        migrations.AddField(model_name='firmprofile', name='remote_consultation_available', field=models.BooleanField(db_index=True, default=False)),
        migrations.AlterField(model_name='lawyerprofile', name='profile_photo', field=models.ImageField(blank=True, help_text='Public image — served from MEDIA_ROOT.', null=True, upload_to='marketplace/lawyers/photos/', validators=[apps.marketplace.validators.validate_public_image_extension, apps.marketplace.validators.validate_public_image_size, apps.marketplace.validators.validate_safe_file_signature])),
        migrations.AlterField(model_name='firmprofile', name='logo', field=models.ImageField(blank=True, help_text='Public image — served from MEDIA_ROOT.', null=True, upload_to='marketplace/firms/logos/', validators=[apps.marketplace.validators.validate_public_image_extension, apps.marketplace.validators.validate_public_image_size, apps.marketplace.validators.validate_safe_file_signature])),

        *[
            operation
            for model_name in ('lawyerprofile', 'firmprofile')
            for operation in (
                migrations.AddField(model_name=model_name, name='verification_status', field=models.CharField(choices=[('unverified', 'Not verified'), ('pending', 'Verification pending'), ('verified', 'Verified'), ('expired', 'Verification expired'), ('failed', 'Verification unsuccessful'), ('suspended', 'Verification suspended')], db_index=True, default='unverified', max_length=20)),
                migrations.AddField(model_name=model_name, name='verification_checked_at', field=models.DateTimeField(blank=True, null=True)),
                migrations.AddField(model_name=model_name, name='verification_expires_at', field=models.DateTimeField(blank=True, db_index=True, null=True)),
                migrations.AddField(model_name=model_name, name='accepting_new_clients', field=models.BooleanField(db_index=True, default=True)),
                migrations.AddField(model_name=model_name, name='typical_response_hours', field=models.PositiveSmallIntegerField(blank=True, null=True)),
                migrations.AddField(model_name=model_name, name='offers_pro_bono', field=models.BooleanField(db_index=True, default=False)),
                migrations.AddField(model_name=model_name, name='pending_public_changes', field=models.JSONField(blank=True, default=dict)),
                migrations.AddField(model_name=model_name, name='pending_changes_submitted_at', field=models.DateTimeField(blank=True, null=True)),
            )
        ],

        migrations.AddField(model_name='legalrequest', name='urgency', field=models.CharField(choices=[('routine', 'No immediate deadline'), ('soon', 'Within two weeks'), ('urgent', 'Within 72 hours'), ('emergency', 'Immediate risk or deadline')], db_index=True, default='routine', max_length=16)),
        migrations.AddField(model_name='legalrequest', name='deadline_at', field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name='legalrequest', name='matter_stage', field=models.CharField(blank=True, max_length=120)),
        migrations.AddField(model_name='legalrequest', name='court_or_tribunal', field=models.CharField(blank=True, max_length=180)),
        migrations.AddField(model_name='legalrequest', name='opposing_parties', field=models.TextField(blank=True)),
        migrations.AddField(model_name='legalrequest', name='budget_range', field=models.CharField(blank=True, max_length=80)),
        migrations.AddField(model_name='legalrequest', name='pro_bono_requested', field=models.BooleanField(default=False)),
        migrations.AddField(model_name='legalrequest', name='preferred_contact_method', field=models.CharField(blank=True, max_length=20)),
        migrations.AddField(model_name='legalrequest', name='accessibility_needs', field=models.TextField(blank=True)),
        migrations.AddField(model_name='legalrequest', name='ai_summary', field=models.TextField(blank=True)),
        migrations.AddField(model_name='legalrequest', name='ai_summary_consent', field=models.BooleanField(default=False)),
        migrations.AddField(model_name='legalrequest', name='conflict_check_consent', field=models.BooleanField(default=False)),
        migrations.AddField(model_name='legalrequest', name='engagement_stage', field=models.CharField(choices=[('requested', 'Request sent'), ('conflict_check', 'Conflict check'), ('consultation_proposed', 'Consultation proposed'), ('consultation_scheduled', 'Consultation scheduled'), ('consultation_complete', 'Consultation completed'), ('engaged', 'Engagement confirmed'), ('not_engaged', 'No engagement'), ('completed', 'Matter completed')], db_index=True, default='requested', max_length=32)),
        migrations.AddField(model_name='legalrequest', name='consultation_at', field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name='legalrequest', name='consultation_mode', field=models.CharField(blank=True, max_length=20)),
        migrations.AddField(model_name='legalrequest', name='engagement_confirmed_at', field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name='legalrequest', name='completed_at', field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name='legalrequest', name='expires_at', field=models.DateTimeField(blank=True, db_index=True, null=True)),
        migrations.AlterField(
            model_name='notification',
            name='kind',
            field=models.CharField(
                choices=[
                    ('request_received', 'New client request'), ('request_accepted', 'Request accepted'),
                    ('request_declined', 'Request declined'), ('message_received', 'New message'),
                    ('review_received', 'New review'), ('profile_approved', 'Profile approved'),
                    ('profile_rejected', 'Profile not approved'), ('profile_info_requested', 'More information needed'),
                    ('profile_suspended', 'Profile suspended'), ('badge_activated', 'Verified badge activated'),
                    ('roster_advocate_approved', 'Advocate added to your firm'),
                    ('roster_advocate_rejected', 'Advocate not added'),
                    ('consultation_proposed', 'Consultation proposed'),
                    ('engagement_confirmed', 'Engagement confirmed'),
                    ('matter_completed', 'Matter completed'),
                    ('verification_expiring', 'Verification expiring'),
                ],
                db_index=True,
                max_length=32,
            ),
        ),

        migrations.CreateModel(
            name='ProfessionalVerificationCheck',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('subject', models.CharField(choices=[('advocate_status', 'Advocate practising status'), ('legal_qualification', 'Legal qualification and role'), ('firm_status', 'Law firm status')], max_length=32)),
                ('status', models.CharField(choices=[('unverified', 'Not verified'), ('pending', 'Verification pending'), ('verified', 'Verified'), ('expired', 'Verification expired'), ('failed', 'Verification unsuccessful'), ('suspended', 'Verification suspended')], max_length=20)),
                ('source_name', models.CharField(max_length=160)),
                ('source_url', models.URLField(blank=True)),
                ('source_reference', models.CharField(blank=True, max_length=160)),
                ('practising_year', models.PositiveSmallIntegerField(blank=True, null=True)),
                ('checked_at', models.DateTimeField(db_index=True, default=django.utils.timezone.now)),
                ('expires_at', models.DateTimeField(blank=True, db_index=True, null=True)),
                ('notes', models.TextField(blank=True)),
                ('checked_by', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL)),
                ('firm', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='verification_checks', to='marketplace.firmprofile')),
                ('lawyer', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='verification_checks', to='marketplace.lawyerprofile')),
            ],
            options={'db_table': 'marketplace_professional_verification_checks', 'ordering': ['-checked_at', '-id']},
        ),
        migrations.AddConstraint(model_name='professionalverificationcheck', constraint=models.CheckConstraint(condition=models.Q(models.Q(('firm__isnull', True), ('lawyer__isnull', False)), models.Q(('firm__isnull', False), ('lawyer__isnull', True)), _connector='OR'), name='mp_verification_targets_one_profile')),
        migrations.AddIndex(model_name='professionalverificationcheck', index=models.Index(fields=['lawyer', '-checked_at'], name='mp_verify_lawyer_date_idx')),
        migrations.AddIndex(model_name='professionalverificationcheck', index=models.Index(fields=['firm', '-checked_at'], name='mp_verify_firm_date_idx')),
        migrations.AddIndex(model_name='lawyerprofile', index=GinIndex(fields=['display_name'], name='mp_lawyer_name_trgm', opclasses=['gin_trgm_ops'])),
        migrations.AddIndex(model_name='firmprofile', index=GinIndex(fields=['name'], name='mp_firm_name_trgm', opclasses=['gin_trgm_ops'])),
        migrations.AddIndex(model_name='firmprofile', index=GinIndex(fields=['trading_name'], name='mp_firm_trade_trgm', opclasses=['gin_trgm_ops'])),
        migrations.RunPython(grant_legacy_verification_grace, noop_reverse),
    ]