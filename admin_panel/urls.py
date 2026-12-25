from django.urls import path

from admin_panel import views

app_name = 'admin_panel'

urlpatterns = [
    path('', views.dashboard_view, name='dashboard'),
    path('site-config/', views.site_config_view, name='site_config'),
    path('users/', views.user_list_view, name='users'),
    path('users/<int:pk>/', views.user_detail_view, name='user_detail'),
    path('users/<int:pk>/toggle/', views.user_toggle_view, name='user_toggle'),
    path('users/<int:pk>/delete/', views.user_delete_view, name='user_delete'),
    path('auth-logs/', views.auth_log_list_view, name='auth_logs'),
    path('auth-logs/clear/', views.auth_log_clear_view, name='auth_log_clear'),
]
