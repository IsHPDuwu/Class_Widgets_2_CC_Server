import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from .models import Organization, Group, ConfigPolicy, Device
import jwt
from django.conf import settings

@pytest.fixture
def api_client():
    return APIClient()

@pytest.fixture
def test_org():
    return Organization.objects.create(name="Test Org")

@pytest.fixture
def test_group(test_org):
    return Group.objects.create(org=test_org, name="Test Group")

@pytest.fixture
def test_device(test_group):
    # A generic device, using the helper generation directly in test or manually setting token
    device_id = "test-device-uuid"
    payload = {'device_id': device_id}
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm='HS256')
    return Device.objects.create(
        id=device_id,
        group=test_group,
        device_name="My Device",
        device_token=token
    )

@pytest.mark.django_db
class TestDeviceAPIs:

    def test_pair_device(self, api_client, test_group):
        url = reverse('pair')
        data = {
            'pairing_code': test_group.pairing_code,
            'device_name': 'New Student iPad'
        }

        response = api_client.post(url, data, format='json')
        assert response.status_code == status.HTTP_200_OK
        assert 'device_id' in response.data
        assert 'device_token' in response.data
        assert response.data['group_name'] == test_group.name

        device = Device.objects.get(id=response.data['device_id'])
        assert device.device_name == 'New Student iPad'

    def test_pair_invalid_code(self, api_client):
        url = reverse('pair')
        data = {
            'pairing_code': 'INVALID',
            'device_name': 'iPad'
        }
        response = api_client.post(url, data, format='json')
        # 'INVALID' is max_length=6 in serializer, so it gets dropped before logic or hits NOT_FOUND
        assert response.status_code in [status.HTTP_400_BAD_REQUEST, status.HTTP_404_NOT_FOUND]

    def test_heartbeat(self, api_client, test_device):
        url = reverse('heartbeat')

        # Unauthenticated
        response = api_client.post(url)
        # Without any auth header, DRF might return 401 or 403 depending on default authenticators,
        # but since we only have DeviceTokenAuthentication, it should return 403 Forbidden since it couldn't authenticate.
        assert response.status_code in (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN)

        # Authenticated
        api_client.credentials(HTTP_AUTHORIZATION='Bearer ' + test_device.device_token)

        # Make it appear offline and old
        test_device.status = 'offline'
        test_device.save()

        response = api_client.post(url)
        assert response.status_code == status.HTTP_200_OK

        test_device.refresh_from_db()
        assert test_device.status == 'online'

    def test_sync(self, api_client, test_device, test_group):
        url = reverse('sync')
        api_client.credentials(HTTP_AUTHORIZATION='Bearer ' + test_device.device_token)

        # Server has updated schedule
        test_group.schedule_version = 5
        test_group.schedule_json = {"data": "test"}
        test_group.save()

        # Set up a policy
        ConfigPolicy.objects.create(
            group=test_group,
            policy_version=3,
            overrides={"theme": "dark"}
        )

        # Client sends old versions
        response = api_client.get(url, HTTP_X_SCHEDULE_VERSION='1', HTTP_X_POLICY_VERSION='1')
        assert response.status_code == status.HTTP_200_OK
        assert 'schedule' in response.data
        assert response.data['schedule']['version'] == 5
        assert 'config_policy' in response.data
        assert response.data['config_policy']['version'] == 3

        test_device.refresh_from_db()
        assert test_device.last_schedule_version == 5
        assert test_device.last_policy_version == 3

        # Client sends up-to-date versions
        response = api_client.get(url, HTTP_X_SCHEDULE_VERSION='5', HTTP_X_POLICY_VERSION='3')
        assert response.status_code == status.HTTP_304_NOT_MODIFIED
