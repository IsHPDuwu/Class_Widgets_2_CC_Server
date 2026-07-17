from django.contrib import admin
from .models import (
    Organization, Group, ConfigPolicy, Device,
    AdminProfile, AuditLog, ScheduleTemplate, Notification, ClientLog
)

@admin.register(AdminProfile)
class AdminProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'org')
    search_fields = ('user__username', 'org__name')

@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('id', 'action', 'user', 'org', 'created_at')
    list_filter = ('org', 'action')
    search_fields = ('user__username', 'action')
    readonly_fields = ('created_at',)

@admin.register(ScheduleTemplate)
class ScheduleTemplateAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'org', 'created_at')
    list_filter = ('org',)
    search_fields = ('name',)

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'org', 'group', 'level', 'created_at')
    list_filter = ('org', 'level')
    search_fields = ('title', 'content')

@admin.register(ClientLog)
class ClientLogAdmin(admin.ModelAdmin):
    list_display = ('id', 'device', 'log_level', 'created_at')
    list_filter = ('log_level', 'device__group__org')
    search_fields = ('device__device_name', 'message')
    readonly_fields = ('created_at',)


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'created_at')
    search_fields = ('name', 'id')

@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'org', 'pairing_code', 'schedule_version')
    search_fields = ('name', 'pairing_code', 'org__name')
    list_filter = ('org',)
    readonly_fields = ('schedule_version',)

@admin.register(ConfigPolicy)
class ConfigPolicyAdmin(admin.ModelAdmin):
    list_display = ('id', 'group', 'schedule_readonly', 'policy_version')
    search_fields = ('group__name',)
    readonly_fields = ('policy_version',)

@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ('id', 'device_name', 'group', 'status', 'last_seen', 'last_schedule_version', 'last_policy_version')
    search_fields = ('device_name', 'id', 'group__name')
    list_filter = ('status', 'group')
    readonly_fields = ('last_seen',)
