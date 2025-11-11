from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from decimal import Decimal
from datetime import date, timedelta

from .models import Campaign


class CampaignTest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='test', password='test')
        self.client.force_authenticate(user=self.user)
        
        self.campaign_data = {
            'name': 'Test Campaign',
            'description': 'Test',
            'discount_type': 'cart',
            'discount_value_type': 'percentage',
            'discount_value': Decimal('10.00'),
            'minimum_cart_value': Decimal('50.00'),
            'start_date': date.today(),
            'end_date': date.today() + timedelta(days=30),
            'total_budget': Decimal('1000.00'),
            'max_transactions_per_customer_per_day': 2,
            'sponsor_type': 'vendor',
            'sponsor_id': 'vendor123'
        }
    
    def test_create_campaign(self):
        response = self.client.post(reverse('campaign-list'), self.campaign_data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
    
    def test_list_campaigns(self):
        response = self.client.get(reverse('campaign-list'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
    
    def test_available_campaigns(self):
        data = self.campaign_data.copy()
        data['created_by'] = self.user
        Campaign.objects.create(**data)
        response = self.client.get(reverse('campaign-available'), {'cart_value': '100'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
