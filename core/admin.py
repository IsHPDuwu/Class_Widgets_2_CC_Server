from django.contrib import admin
from .models import Organization, Group, ConfigPolicy, Device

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
