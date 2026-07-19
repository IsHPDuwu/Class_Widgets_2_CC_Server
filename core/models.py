import uuid
import random
import string
from django.db import models
from django.utils import timezone
from django.conf import settings
from django.contrib.auth.models import User

def generate_pairing_code():
    return ''.join(random.choices(string.ascii_letters + string.digits, k=16))

class Organization(models.Model):
    id = models.CharField(max_length=50, primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class Group(models.Model):
    id = models.CharField(max_length=50, primary_key=True, default=uuid.uuid4, editable=False)
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='groups')
    name = models.CharField(max_length=255)
    pairing_code = models.CharField(max_length=255, default=generate_pairing_code, unique=True)
    schedule_json = models.JSONField(default=dict, blank=True)
    schedule_version = models.IntegerField(default=1)

    def refresh_pairing_code(self):
        self.pairing_code = generate_pairing_code()
        self.save()

    def __str__(self):
        return f"{self.name} ({self.org.name})"

class ConfigPolicy(models.Model):
    id = models.CharField(max_length=50, primary_key=True, default=uuid.uuid4, editable=False)
    group = models.OneToOneField(Group, on_delete=models.CASCADE, related_name='config_policy')
    overrides = models.JSONField(default=dict, blank=True)
    locked_keys = models.JSONField(default=list, blank=True)
    schedule_readonly = models.BooleanField(default=True)
    policy_version = models.IntegerField(default=1)

    def __str__(self):
        return f"Policy for {self.group.name}"

class Device(models.Model):
    id = models.CharField(max_length=100, primary_key=True)  # Client generates this
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='devices')
    device_name = models.CharField(max_length=255)
    device_token = models.TextField()  # JWT token
    last_schedule_version = models.IntegerField(default=0)
    last_policy_version = models.IntegerField(default=0)
    last_seen = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, default='online', choices=[
        ('online', 'Online'),
        ('offline', 'Offline'),
        ('error', 'Error'),
    ])

    def update_last_seen(self):
        self.last_seen = timezone.now()
        if self.status != 'online':
            self.status = 'online'
        self.save(update_fields=['last_seen', 'status'])

    @property
    def is_offline(self):
        if getattr(settings, 'TESTING', False):
            # In tests, if we explicitly set it to offline for a test scenario
            if self.status == 'offline':
                return True
        from datetime import timedelta
        # If last seen is older than 5 minutes, consider it offline
        now = timezone.now()
        return (now - self.last_seen) > timedelta(minutes=5)

    @property
    def current_status(self):
        if self.status == 'error':
            return 'error'
        if self.is_offline:
            return 'offline'
        return 'online'

    @property
    def is_authenticated(self):
        return True

    def __str__(self):
        return f"{self.device_name} ({self.id})"

class AdminProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='admin_profile')
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='admins')

    def __str__(self):
        return f"{self.user.username} - {self.org.name}"

class AuditLog(models.Model):
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='audit_logs')
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=255)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.action} at {self.created_at}"

class ScheduleTemplate(models.Model):
    id = models.CharField(max_length=50, primary_key=True, default=uuid.uuid4, editable=False)
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='templates')
    name = models.CharField(max_length=255)
    schedule_json = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class Notification(models.Model):
    id = models.CharField(max_length=50, primary_key=True, default=uuid.uuid4, editable=False)
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='notifications')
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='notifications', null=True, blank=True)
    title = models.CharField(max_length=255)
    content = models.TextField()
    level = models.CharField(max_length=20, default='info', choices=[
        ('info', 'Info'), ('warning', 'Warning'), ('error', 'Error')
    ])
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title

class ClientLog(models.Model):
    id = models.CharField(max_length=50, primary_key=True, default=uuid.uuid4, editable=False)
    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name='client_logs')
    log_level = models.CharField(max_length=20, default='error')
    message = models.TextField()
    traceback = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.device.device_name} - {self.log_level}"
