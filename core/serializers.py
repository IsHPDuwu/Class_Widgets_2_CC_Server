from rest_framework import serializers
from .models import Device, Group, ConfigPolicy, Organization

class DeviceSerializer(serializers.ModelSerializer):
    status = serializers.CharField(source='current_status', read_only=True)

    class Meta:
        model = Device
        fields = ['id', 'device_name', 'last_schedule_version', 'last_policy_version', 'last_seen', 'status']

class GroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = Group
        fields = ['id', 'org', 'name', 'pairing_code', 'schedule_version']
        read_only_fields = ['id', 'pairing_code', 'schedule_version']

class GroupScheduleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Group
        fields = ['schedule_json', 'schedule_version']
        read_only_fields = ['schedule_version']

class DevicePairSerializer(serializers.Serializer):
    pairing_code = serializers.CharField(max_length=6)
    device_name = serializers.CharField(max_length=255)

class PolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = ConfigPolicy
        fields = ['overrides', 'locked_keys', 'schedule_readonly', 'policy_version']

class SyncResponseSerializer(serializers.Serializer):
    schedule = serializers.DictField(required=False)
    config_policy = PolicySerializer(required=False)
