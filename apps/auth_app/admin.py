from django.contrib import admin
from .models import OTPVerification


@admin.register(OTPVerification)
class OTPVerificationAdmin(admin.ModelAdmin):
    list_display = ['email', 'otp_code', 'created_at', 'is_verified']
    list_filter = ['created_at', 'is_verified']
    search_fields = ['email']
    readonly_fields = ['created_at']
