from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    PairDeviceView, SyncView, HeartbeatView, UnpairView,
    ClientNotificationView, ClientDiagnosticsView,
    GroupViewSet, ScheduleTemplateViewSet, NotificationViewSet,
    AuditLogViewSet, ClientLogViewSet
)

router = DefaultRouter()
router.register(r'groups', GroupViewSet, basename='group')
router.register(r'templates', ScheduleTemplateViewSet, basename='template')
router.register(r'notifications', NotificationViewSet, basename='notification')
router.register(r'audit_logs', AuditLogViewSet, basename='audit_log')
router.register(r'diagnostics_logs', ClientLogViewSet, basename='client_log')

urlpatterns = [
    path('pair', PairDeviceView.as_view(), name='pair'),
    path('sync', SyncView.as_view(), name='sync'),
    path('heartbeat', HeartbeatView.as_view(), name='heartbeat'),
    path('unpair', UnpairView.as_view(), name='unpair'),
    path('notifications', ClientNotificationView.as_view(), name='client_notifications'),
    path('diagnostics', ClientDiagnosticsView.as_view(), name='client_diagnostics'),
    path('', include(router.urls)),
]
