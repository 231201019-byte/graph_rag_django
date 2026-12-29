from django.test import TestCase
from django.contrib.auth.models import User
from .models import OTPVerification


class OTPVerificationTestCase(TestCase):
    def test_otp_generation(self):
        otp_code = OTPVerification.generate_otp()
        self.assertEqual(len(otp_code), 6)
        self.assertTrue(otp_code.isdigit())
    
    def test_otp_expiry(self):
        from django.utils import timezone
        from datetime import timedelta
        
        otp = OTPVerification.objects.create(
            email='test@example.com',
            otp_code='123456'
        )
        self.assertFalse(otp.is_expired())
        
        # Simulate 16 minutes passing
        otp.created_at = timezone.now() - timedelta(minutes=16)
        otp.save()
        self.assertTrue(otp.is_expired())
