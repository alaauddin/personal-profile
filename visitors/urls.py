from django.urls import path

from . import views

app_name = 'visitors'

urlpatterns = [
    path('notifications/', views.setup, name='setup'),
    path('notifications/register/', views.register, name='register'),
    path('notifications/test/', views.test, name='test'),
]
