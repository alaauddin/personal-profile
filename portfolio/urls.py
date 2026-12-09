from django.urls import path
from . import api, views

urlpatterns = [
    path('', views.home, name='home'),
    path('api/projects/', api.projects, name='api-projects'),
    path('api/projects/<int:pk>/', api.project_detail, name='api-project-detail'),
    path('api/projects/<int:pk>/image/', api.project_image, name='api-project-image'),
]
