from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone
from decimal import Decimal
from datetime import date
import uuid


class Campaign(models.Model):
    DISCOUNT_TYPE_CHOICES = [
        ('cart', 'Cart Discount'),
        ('delivery', 'Delivery Discount'),
    ]
    
    DISCOUNT_VALUE_TYPE_CHOICES = [
        ('percentage', 'Percentage'),
        ('fixed', 'Fixed Amount'),
    ]
    
    CAMPAIGN_STATUS_CHOICES = [
        ('active', 'Active'),
        ('paused', 'Paused'),
        ('expired', 'Expired'),
        ('budget_exhausted', 'Budget Exhausted'),
    ]
    
    SPONSOR_TYPE_CHOICES = [
        ('product_group', 'Product Group'),
        ('vendor', 'Vendor'),
    ]
    
    # Basic Information
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, null=True)
    
    # Discount Configuration
    discount_type = models.CharField(max_length=10, choices=DISCOUNT_TYPE_CHOICES)
    discount_value_type = models.CharField(max_length=10, choices=DISCOUNT_VALUE_TYPE_CHOICES)
    discount_value = models.DecimalField(max_digits=10, decimal_places=2)
    maximum_discount_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    minimum_cart_value = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    
    # Campaign Constraints
    start_date = models.DateField()
    end_date = models.DateField()
    total_budget = models.DecimalField(max_digits=15, decimal_places=2)
    used_budget = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))
    max_transactions_per_customer_per_day = models.IntegerField(default=1)
    
    # Sponsor Information
    sponsor_type = models.CharField(max_length=15, choices=SPONSOR_TYPE_CHOICES)
    sponsor_id = models.CharField(max_length=100, help_text="Product group ID or Vendor ID")
    
    # Customer Targeting
    is_customer_specific = models.BooleanField(default=False)
    target_customers = models.ManyToManyField(User, blank=True, related_name='targeted_campaigns')
    
    # Status and Metadata
    status = models.CharField(max_length=20, choices=CAMPAIGN_STATUS_CHOICES, default='active')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_campaigns')
    
    class Meta:
        db_table = 'campaigns'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'start_date', 'end_date']),
            models.Index(fields=['discount_type']),
            models.Index(fields=['sponsor_type', 'sponsor_id']),
        ]
    
    def clean(self):
        super().clean()
        
        # Validate date range
        if self.start_date and self.end_date:
            if self.start_date > self.end_date:
                raise ValidationError("Start date cannot be later than end date")
        
        # Validate discount value based on type
        if self.discount_value_type == 'percentage':
            if self.discount_value <= 0 or self.discount_value > 100:
                raise ValidationError("Percentage discount must be between 0 and 100")
        else:
            if self.discount_value <= 0:
                raise ValidationError("Fixed discount amount must be greater than 0")
        
        # Validate budget
        if self.total_budget <= 0:
            raise ValidationError("Total budget must be greater than 0")
        
        if self.used_budget > self.total_budget:
            raise ValidationError("Used budget cannot exceed total budget")
    
    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
    
    @property
    def is_active(self):
        # Check if campaign is currently active
        today = date.today()
        return (
            self.status == 'active' and
            self.start_date <= today <= self.end_date and
            self.used_budget < self.total_budget
        )
    
    @property
    def remaining_budget(self):
        # Get remaining budget
        return self.total_budget - self.used_budget
    
    def is_customer_eligible(self, customer):
        # Check if a customer is eligible for this campaign
        if not self.is_customer_specific:
            return True
        return self.target_customers.filter(id=customer.id).exists()
    
    def calculate_discount(self, cart_value, delivery_charge=Decimal('0.00')):
        #  Calculate discount amount based on campaign configuration
        if not self.is_active:
            return Decimal('0.00')
        
        # Check minimum cart value requirement
        if cart_value < self.minimum_cart_value:
            return Decimal('0.00')
        
        # Determine base amount for discount calculation
        if self.discount_type == 'cart':
            base_amount = cart_value
        else:  # delivery
            base_amount = delivery_charge
        
        # Calculate discount
        if self.discount_value_type == 'percentage':
            discount = (base_amount * self.discount_value) / 100
        else:  # fixed
            discount = self.discount_value
        
        # Apply maximum discount limit if set
        if self.maximum_discount_amount:
            discount = min(discount, self.maximum_discount_amount)
        
        # Ensure discount doesn't exceed available budget
        discount = min(discount, self.remaining_budget)
        
        return discount
    
    def update_budget_usage(self, discount_amount):
        # Update used budget after a successful discount application
        self.used_budget += discount_amount
        if self.used_budget >= self.total_budget:
            self.status = 'budget_exhausted'
        self.save(update_fields=['used_budget', 'status'])
    
    def __str__(self):
        return f"{self.name} ({self.discount_type} - {self.status})"


class CustomerCampaignUsage(models.Model):
    # Track customer usage of campaigns per day to enforce daily transaction limits
    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='campaign_usages')
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name='customer_usages')
    usage_date = models.DateField()
    transaction_count = models.IntegerField(default=0)
    total_discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'customer_campaign_usage'
        unique_together = ['customer', 'campaign', 'usage_date']
        indexes = [
            models.Index(fields=['usage_date']),
            models.Index(fields=['customer', 'usage_date']),
        ]
    
    def can_use_campaign(self):
        # Check if customer can still use this campaign today
        return self.transaction_count < self.campaign.max_transactions_per_customer_per_day
    
    def record_usage(self, discount_amount):
        # Record a new usage of the campaign
        self.transaction_count += 1
        self.total_discount_amount += discount_amount
        self.save()
    
    def __str__(self):
        return f"{self.customer.username} - {self.campaign.name} - {self.usage_date}"


class CampaignTransaction(models.Model):
    # Record individual transactions where campaigns were applied
    TRANSACTION_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('refunded', 'Refunded'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name='transactions')
    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='campaign_transactions')
    
    # Transaction Details
    order_id = models.CharField(max_length=100, unique=True)
    cart_value = models.DecimalField(max_digits=10, decimal_places=2)
    delivery_charge = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2)
    final_amount = models.DecimalField(max_digits=10, decimal_places=2)
    
    # Status and Metadata
    status = models.CharField(max_length=10, choices=TRANSACTION_STATUS_CHOICES, default='pending')
    transaction_date = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Additional fields for tracking
    user_agent = models.TextField(blank=True, null=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    
    class Meta:
        db_table = 'campaign_transactions'
        ordering = ['-transaction_date']
        indexes = [
            models.Index(fields=['customer', 'transaction_date']),
            models.Index(fields=['campaign', 'status']),
            models.Index(fields=['order_id']),
        ]
    
    def mark_completed(self):
        # Mark transaction as completed
        self.status = 'completed'
        self.completed_at = timezone.now()
        self.save(update_fields=['status', 'completed_at'])
        
        # Update campaign budget
        self.campaign.update_budget_usage(self.discount_amount)
    
    def mark_failed(self):
        # Mark transaction as failed
        self.status = 'failed'
        self.save(update_fields=['status'])
    
    def refund(self):
        # Process refund for this transaction
        if self.status != 'completed':
            raise ValidationError("Can only refund completed transactions")
        
        self.status = 'refunded'
        self.save(update_fields=['status'])
        
        # Restore campaign budget
        self.campaign.used_budget -= self.discount_amount
        if self.campaign.status == 'budget_exhausted':
            self.campaign.status = 'active'
        self.campaign.save(update_fields=['used_budget', 'status'])
    
    def __str__(self):
        return f"Transaction {self.order_id} - {self.campaign.name} - ${self.discount_amount}"
