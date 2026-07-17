import jwt
from django.conf import settings
from rest_framework import authentication
from rest_framework import exceptions
from .models import Device

class DeviceTokenAuthentication(authentication.BaseAuthentication):
    def authenticate(self, request):
        auth_header = request.META.get('HTTP_AUTHORIZATION')
        if not auth_header:
            return None

        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != 'bearer':
            return None

        token = parts[1]

        try:
            payload = jwt.decode(token, settings.SECRET_KEY, algorithms=['HS256'])
        except jwt.ExpiredSignatureError:
            raise exceptions.AuthenticationFailed('Token has expired')
        except jwt.InvalidTokenError:
            raise exceptions.AuthenticationFailed('Invalid token')

        device_id = payload.get('device_id')
        if not device_id:
            raise exceptions.AuthenticationFailed('Invalid token payload')

        try:
            device = Device.objects.get(id=device_id)
        except Device.DoesNotExist:
            raise exceptions.AuthenticationFailed('Device not found or unpaired')

        # Verify token matches current device_token
        if device.device_token != token:
            raise exceptions.AuthenticationFailed('Token has been revoked or overwritten')

        return (device, token)
