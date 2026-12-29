from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
import random
import string

class OTPVerification(models.Model):
    email = models.EmailField()
    otp_code = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    is_verified = models.BooleanField(default=False)
    
    class Meta:
        ordering = ['-created_at']
    
    def is_expired(self):
        """Check if OTP is older than 15 minutes"""
        expiry_time = self.created_at + timezone.timedelta(minutes=15)
        return timezone.now() > expiry_time
    
    @staticmethod
    def generate_otp():
        """Generate a 6-digit OTP"""
        return ''.join(random.choices(string.digits, k=6))
    
    def __str__(self):
        return f"OTP for {self.email}"
