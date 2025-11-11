from rest_framework import serializers
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import date
from decimal import Decimal
from .models import Campaign, CustomerCampaignUsage, CampaignTransaction


class UserSerializer(serializers.ModelSerializer):
    """Serializer for User model"""
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']
        read_only_fields = ['id']


class CampaignSerializer(serializers.ModelSerializer):
    """Serializer for Campaign model with full CRUD support"""
    target_customers = UserSerializer(many=True, read_only=True)
    target_customer_ids = serializers.ListField(
        child=serializers.IntegerField(),
        write_only=True,
        required=False,
        allow_empty=True
    )
    remaining_budget = serializers.DecimalField(max_digits=15, decimal_places=2, read_only=True)
    is_active = serializers.BooleanField(read_only=True)
    created_by = UserSerializer(read_only=True)
    
    class Meta:
        model = Campaign
        fields = [
            'id', 'name', 'description', 'discount_type', 'discount_value_type',
            'discount_value', 'maximum_discount_amount', 'minimum_cart_value',
            'start_date', 'end_date', 'total_budget', 'used_budget', 'remaining_budget',
            'max_transactions_per_customer_per_day', 'sponsor_type', 'sponsor_id',
            'is_customer_specific', 'target_customers', 'target_customer_ids',
            'status', 'is_active', 'created_at', 'updated_at', 'created_by'
        ]
        read_only_fields = ['id', 'used_budget', 'created_at', 'updated_at', 'created_by']
    
    def validate(self, data):
        """Custom validation for campaign data"""
        # Validate date range
        start_date = data.get('start_date')
        end_date = data.get('end_date')
        if start_date and end_date and start_date > end_date:
            raise serializers.ValidationError("Start date cannot be later than end date")
        
        # Validate discount value based on type
        discount_value_type = data.get('discount_value_type')
        discount_value = data.get('discount_value')
        
        if discount_value_type == 'percentage':
            if discount_value and (discount_value <= 0 or discount_value > 100):
                raise serializers.ValidationError("Percentage discount must be between 0 and 100")
        elif discount_value_type == 'fixed':
            if discount_value and discount_value <= 0:
                raise serializers.ValidationError("Fixed discount amount must be greater than 0")
        
        # Validate budget
        total_budget = data.get('total_budget')
        if total_budget and total_budget <= 0:
            raise serializers.ValidationError("Total budget must be greater than 0")
        
        # Validate customer targeting
        is_customer_specific = data.get('is_customer_specific', False)
        target_customer_ids = data.get('target_customer_ids', [])
        
        if is_customer_specific and not target_customer_ids:
            raise serializers.ValidationError(
                "Target customer IDs are required when campaign is customer-specific"
            )
        
        if not is_customer_specific and target_customer_ids:
            raise serializers.ValidationError(
                "Cannot specify target customers for non-customer-specific campaigns"
            )
        
        return data
    
    def create(self, validated_data):
        """Create campaign with target customers"""
        target_customer_ids = validated_data.pop('target_customer_ids', [])
        validated_data['created_by'] = self.context['request'].user
        
        campaign = Campaign.objects.create(**validated_data)
        
        if target_customer_ids:
            target_customers = User.objects.filter(id__in=target_customer_ids)
            campaign.target_customers.set(target_customers)
        
        return campaign
    
    def update(self, instance, validated_data):
        """Update campaign with target customers"""
        target_customer_ids = validated_data.pop('target_customer_ids', None)
        
        # Update campaign fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        
        # Update target customers if provided
        if target_customer_ids is not None:
            target_customers = User.objects.filter(id__in=target_customer_ids)
            instance.target_customers.set(target_customers)
        
        return instance


class CampaignListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for campaign listing"""
    remaining_budget = serializers.DecimalField(max_digits=15, decimal_places=2, read_only=True)
    is_active = serializers.BooleanField(read_only=True)
    target_customer_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Campaign
        fields = [
            'id', 'name', 'discount_type', 'discount_value', 'discount_value_type',
            'start_date', 'end_date', 'total_budget', 'remaining_budget',
            'status', 'is_active', 'sponsor_type', 'is_customer_specific',
            'target_customer_count', 'created_at'
        ]
    
    def get_target_customer_count(self, obj):
        """Get count of target customers"""
        return obj.target_customers.count() if obj.is_customer_specific else None


class CustomerCampaignUsageSerializer(serializers.ModelSerializer):
    """Serializer for customer campaign usage tracking"""
    customer = UserSerializer(read_only=True)
    campaign = CampaignListSerializer(read_only=True)
    can_use = serializers.SerializerMethodField()
    
    class Meta:
        model = CustomerCampaignUsage
        fields = [
            'id', 'customer', 'campaign', 'usage_date', 'transaction_count',
            'total_discount_amount', 'can_use', 'created_at', 'updated_at'
        ]
    
    def get_can_use(self, obj):
        """Check if customer can still use this campaign"""
        return obj.can_use_campaign()


class CampaignTransactionSerializer(serializers.ModelSerializer):
    """Serializer for campaign transactions"""
    customer = UserSerializer(read_only=True)
    campaign = CampaignListSerializer(read_only=True)
    
    class Meta:
        model = CampaignTransaction
        fields = [
            'id', 'campaign', 'customer', 'order_id', 'cart_value',
            'delivery_charge', 'discount_amount', 'final_amount',
            'status', 'transaction_date', 'completed_at'
        ]
        read_only_fields = ['id', 'transaction_date', 'completed_at']


class DiscountCalculationRequestSerializer(serializers.Serializer):
    """Serializer for discount calculation request"""
    cart_value = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0)
    delivery_charge = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=0, default=Decimal('0.00')
    )
    customer_id = serializers.IntegerField(required=False, allow_null=True)
    sponsor_type = serializers.ChoiceField(
        choices=Campaign.SPONSOR_TYPE_CHOICES,
        required=False,
        allow_null=True
    )
    sponsor_id = serializers.CharField(max_length=100, required=False, allow_null=True)
    
    def validate_customer_id(self, value):
        """Validate customer exists"""
        if value is not None:
            try:
                User.objects.get(id=value)
            except User.DoesNotExist:
                raise serializers.ValidationError("Customer with this ID does not exist")
        return value


class DiscountCalculationResponseSerializer(serializers.Serializer):
    """Serializer for discount calculation response"""
    available_campaigns = serializers.ListField(child=serializers.DictField())
    total_cart_discount = serializers.DecimalField(max_digits=10, decimal_places=2)
    total_delivery_discount = serializers.DecimalField(max_digits=10, decimal_places=2)
    total_discount = serializers.DecimalField(max_digits=10, decimal_places=2)
    final_cart_value = serializers.DecimalField(max_digits=10, decimal_places=2)
    final_delivery_charge = serializers.DecimalField(max_digits=10, decimal_places=2)
    final_total = serializers.DecimalField(max_digits=10, decimal_places=2)


class ApplyDiscountSerializer(serializers.Serializer):
    """Serializer for applying discounts to an order"""
    order_id = serializers.CharField(max_length=100)
    cart_value = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0)
    delivery_charge = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=0, default=Decimal('0.00')
    )
    customer_id = serializers.IntegerField()
    campaign_ids = serializers.ListField(
        child=serializers.CharField(),
        allow_empty=True,
        required=False
    )
    # Optional fields for tracking
    user_agent = serializers.CharField(max_length=500, required=False, allow_blank=True)
    ip_address = serializers.IPAddressField(required=False, allow_null=True)
    
    def validate_customer_id(self, value):
        """Validate customer exists"""
        try:
            User.objects.get(id=value)
        except User.DoesNotExist:
            raise serializers.ValidationError("Customer with this ID does not exist")
        return value
    
    def validate_order_id(self, value):
        """Validate order ID is unique"""
        if CampaignTransaction.objects.filter(order_id=value).exists():
            raise serializers.ValidationError("Order ID already exists")
        return value
    
    def validate_campaign_ids(self, value):
        """Validate campaign IDs exist and are active"""
        if value:
            existing_campaigns = Campaign.objects.filter(
                id__in=value,
                status='active'
            ).values_list('id', flat=True)
            
            existing_campaign_strs = [str(campaign_id) for campaign_id in existing_campaigns]
            invalid_ids = set(value) - set(existing_campaign_strs)
            
            if invalid_ids:
                raise serializers.ValidationError(
                    f"Invalid or inactive campaign IDs: {list(invalid_ids)}"
                )
        return value


class CampaignStatsSerializer(serializers.Serializer):
    """Serializer for campaign statistics"""
    total_campaigns = serializers.IntegerField()
    active_campaigns = serializers.IntegerField()
    expired_campaigns = serializers.IntegerField()
    budget_exhausted_campaigns = serializers.IntegerField()
    total_budget_allocated = serializers.DecimalField(max_digits=15, decimal_places=2)
    total_budget_used = serializers.DecimalField(max_digits=15, decimal_places=2)
    total_transactions = serializers.IntegerField()
    total_discount_given = serializers.DecimalField(max_digits=15, decimal_places=2)