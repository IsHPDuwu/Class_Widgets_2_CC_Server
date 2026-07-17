from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import PairDeviceView, SyncView, HeartbeatView, UnpairView, GroupViewSet

router = DefaultRouter()
router.register(r'groups', GroupViewSet, basename='group')

urlpatterns = [
    path('pair', PairDeviceView.as_view(), name='pair'),
    path('sync', SyncView.as_view(), name='sync'),
    path('heartbeat', HeartbeatView.as_view(), name='heartbeat'),
    path('unpair', UnpairView.as_view(), name='unpair'),
    path('', include(router.urls)),
]
