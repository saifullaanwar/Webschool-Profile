from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # 1. Tambahkan URL untuk Otentikasi Djoser (Login, Logout, dll)
    # Endpoint ini akan mencakup: /api/auth/token/login/, /api/auth/logout/, dll.
    path('api/auth/', include('djoser.urls.authtoken')), 

    # 2. URL untuk Endpoint Aplikasi (Tugas, Submissions, dll)
    # Semua endpoint core akan diakses via /api/
    path('api/', include('core.urls')), 
]
