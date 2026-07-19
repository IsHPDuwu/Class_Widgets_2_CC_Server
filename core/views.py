import uuid
import jwt
from datetime import datetime, timedelta, timezone
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAdminUser
from django.db import transaction, models
from .models import Device, Group, ConfigPolicy, AuditLog, ScheduleTemplate, Notification, ClientLog
from .authentication import DeviceTokenAuthentication
from .serializers import (
    DevicePairSerializer,
    PolicySerializer,
    GroupSerializer,
    DeviceSerializer,
    GroupScheduleSerializer,
    ScheduleTemplateSerializer,
    NotificationSerializer,
    AuditLogSerializer,
    ClientLogSerializer,
    ClientLogCreateSerializer
)

class OrgBoundViewSet(viewsets.ModelViewSet):
    """Base ViewSet that automatically scopes querysets to the admin's organization."""
    permission_classes = [IsAdminUser]

    def get_queryset(self):
        if not hasattr(self.request.user, 'admin_profile'):
            # Fallback for superusers who might not have a profile, or return none
            if self.request.user.is_superuser:
                return self.queryset
            return self.queryset.none()
        org = self.request.user.admin_profile.org
        if self.queryset.model == Group:
            return self.queryset.filter(org=org)
        elif self.queryset.model == ScheduleTemplate:
            return self.queryset.filter(org=org)
        elif self.queryset.model == Notification:
            return self.queryset.filter(org=org)
        elif self.queryset.model == AuditLog:
            return self.queryset.filter(org=org)
        elif self.queryset.model == ClientLog:
            return self.queryset.filter(device__group__org=org)
        return self.queryset.none()

    def perform_create(self, serializer):
        if hasattr(self.request.user, 'admin_profile'):
            org = self.request.user.admin_profile.org
            serializer.save(org=org)
        else:
            serializer.save()

def generate_device_token(device_id):
    payload = {
        'device_id': device_id,
        'exp': datetime.now(timezone.utc) + timedelta(days=365*10) # long lived token
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm='HS256')

class PairDeviceView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = DevicePairSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        pairing_code = serializer.validated_data['pairing_code']
        device_name = serializer.validated_data['device_name']

        try:
            group = Group.objects.get(pairing_code=pairing_code)
        except Group.DoesNotExist:
            return Response({'error': 'Invalid pairing code'}, status=status.HTTP_404_NOT_FOUND)

        device_id = str(uuid.uuid4())
        device_token = generate_device_token(device_id)

        device = Device.objects.create(
            id=device_id,
            group=group,
            device_name=device_name,
            device_token=device_token
        )

        return Response({
            'device_id': device.id,
            'device_token': device.device_token,
            'group_name': group.name,
            'org_name': group.org.name
        }, status=status.HTTP_200_OK)

class SyncView(APIView):
    authentication_classes = [DeviceTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        device = request.user  # Authentication class returns Device as user

        try:
            client_schedule_ver = int(request.query_params.get('schedule_version', 0))
            client_policy_ver = int(request.query_params.get('policy_version', 0))
        except ValueError:
            return Response({'error': 'Invalid version parameters'}, status=status.HTTP_400_BAD_REQUEST)

        group = device.group
        server_schedule_ver = group.schedule_version

        try:
            policy = group.config_policy
            server_policy_ver = policy.policy_version
        except Group.config_policy.RelatedObjectDoesNotExist:
            policy = None
            server_policy_ver = 0

        response_data = {}
        schedule_updated = False
        policy_updated = False

        if client_schedule_ver < server_schedule_ver:
            response_data['schedule'] = {
                'version': server_schedule_ver,
                'data': group.schedule_json
            }
            device.last_schedule_version = server_schedule_ver
            schedule_updated = True

        if policy and client_policy_ver < server_policy_ver:
            response_data['config_policy'] = {
                'version': server_policy_ver,
                'overrides': policy.overrides,
                'locked_keys': policy.locked_keys,
                'schedule_readonly': policy.schedule_readonly
            }
            device.last_policy_version = server_policy_ver
            policy_updated = True

        if schedule_updated or policy_updated:
            device.save(update_fields=['last_schedule_version', 'last_policy_version'])
            return Response(response_data, status=status.HTTP_200_OK)

        return Response(status=status.HTTP_304_NOT_MODIFIED)

class HeartbeatView(APIView):
    authentication_classes = [DeviceTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        device = request.user
        device.update_last_seen()
        return Response({'status': 'ok'})

class UnpairView(APIView):
    authentication_classes = [DeviceTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        device = request.user
        device.delete()
        return Response({'status': 'unpaired'})

class ClientNotificationView(APIView):
    authentication_classes = [DeviceTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        device = request.user
        group = device.group
        # Fetch notifications that are either for this specific group or global for the org (group is null)
        notifications = Notification.objects.filter(org=group.org).filter(
            models.Q(group=group) | models.Q(group__isnull=True)
        ).order_by('-created_at')

        serializer = NotificationSerializer(notifications, many=True)
        return Response(serializer.data)

class ClientDiagnosticsView(APIView):
    authentication_classes = [DeviceTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ClientLogCreateSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(device=request.user)
            return Response({'status': 'uploaded'}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class GroupViewSet(OrgBoundViewSet):
    queryset = Group.objects.all()
    serializer_class = GroupSerializer

    def _log_audit(self, action, details=None):
        if hasattr(self.request.user, 'admin_profile'):
            AuditLog.objects.create(
                org=self.request.user.admin_profile.org,
                user=self.request.user,
                action=action,
                details=details or {}
            )

    @action(detail=True, methods=['post'])
    def refresh_code(self, request, pk=None):
        group = self.get_object()
        group.refresh_pairing_code()
        return Response({'pairing_code': group.pairing_code})

    @action(detail=True, methods=['get'])
    def devices(self, request, pk=None):
        group = self.get_object()
        devices = group.devices.all()
        serializer = DeviceSerializer(devices, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['delete'], url_path='devices/(?P<device_id>[^/.]+)')
    def remove_device(self, request, pk=None, device_id=None):
        group = self.get_object()
        try:
            device = group.devices.get(id=device_id)
            device.delete()
            self._log_audit('remove_device', {'device_id': device_id, 'group_id': group.id})
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Device.DoesNotExist:
            return Response({'error': 'Device not found'}, status=status.HTTP_404_NOT_FOUND)

    @action(detail=True, methods=['post'], url_path='kick_offline_devices')
    def kick_offline_devices(self, request, pk=None):
        group = self.get_object()
        offline_count = 0
        with transaction.atomic():
            for device in group.devices.all():
                if device.is_offline:
                    device.delete()
                    offline_count += 1

        self._log_audit('kick_offline_devices', {'group_id': group.id, 'kicked_count': offline_count})
        return Response({'kicked_count': offline_count}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['get', 'put'])
    def schedule(self, request, pk=None):
        group = self.get_object()

        if request.method == 'GET':
            serializer = GroupScheduleSerializer(group)
            return Response(serializer.data)

        elif request.method == 'PUT':
            serializer = GroupScheduleSerializer(group, data=request.data)
            if serializer.is_valid():
                serializer.save(schedule_version=group.schedule_version + 1)
                self._log_audit('update_schedule', {'group_id': group.id})
                return Response(serializer.data)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['get', 'put'])
    def policy(self, request, pk=None):
        group = self.get_object()

        try:
            policy = group.config_policy
        except ConfigPolicy.DoesNotExist:
            policy = None

        if request.method == 'GET':
            if policy:
                serializer = PolicySerializer(policy)
                return Response(serializer.data)
            return Response({'error': 'No policy configured for this group'}, status=status.HTTP_404_NOT_FOUND)

        elif request.method == 'PUT':
            if policy:
                serializer = PolicySerializer(policy, data=request.data)
                if serializer.is_valid():
                    serializer.save(policy_version=policy.policy_version + 1)
                    self._log_audit('update_policy', {'group_id': group.id})
                    return Response(serializer.data)
            else:
                serializer = PolicySerializer(data=request.data)
                if serializer.is_valid():
                    serializer.save(group=group, policy_version=1)
                    self._log_audit('create_policy', {'group_id': group.id})
                    return Response(serializer.data, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class ScheduleTemplateViewSet(OrgBoundViewSet):
    queryset = ScheduleTemplate.objects.all()
    serializer_class = ScheduleTemplateSerializer

class NotificationViewSet(OrgBoundViewSet):
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer

class AuditLogViewSet(viewsets.ReadOnlyModelViewSet, OrgBoundViewSet):
    queryset = AuditLog.objects.all()
    serializer_class = AuditLogSerializer

class ClientLogViewSet(viewsets.ReadOnlyModelViewSet, OrgBoundViewSet):
    queryset = ClientLog.objects.all()
    serializer_class = ClientLogSerializer
