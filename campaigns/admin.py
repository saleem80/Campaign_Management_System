from django.contrib import admin
from django.utils.html import format_html
from django.db.models import Sum
from .models import Campaign, CustomerCampaignUsage, CampaignTransaction


@admin.register(Campaign)
class CampaignAdmin(admin.ModelAdmin):
    """Admin interface for Campaign model"""
    
    list_display = [
        'name', 'discount_type', 'discount_value_display', 'status',
        'start_date', 'end_date', 'budget_info', 'is_active', 'created_at'
    ]
    list_filter = [
        'status', 'discount_type', 'discount_value_type', 'sponsor_type',
        'is_customer_specific', 'start_date', 'end_date', 'created_at'
    ]
    search_fields = ['name', 'description', 'sponsor_id']
    readonly_fields = ['id', 'used_budget', 'remaining_budget', 'is_active', 'created_at', 'updated_at']
    filter_horizontal = ['target_customers']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'name', 'description', 'status', 'created_by')
        }),
        ('Discount Configuration', {
            'fields': ('discount_type', 'discount_value_type', 'discount_value', 
                      'maximum_discount_amount', 'minimum_cart_value')
        }),
        ('Campaign Constraints', {
            'fields': ('start_date', 'end_date', 'total_budget', 'used_budget', 
                      'remaining_budget', 'max_transactions_per_customer_per_day')
        }),
        ('Sponsor Information', {
            'fields': ('sponsor_type', 'sponsor_id')
        }),
        ('Customer Targeting', {
            'fields': ('is_customer_specific', 'target_customers')
        }),
        ('Metadata', {
            'fields': ('is_active', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def discount_value_display(self, obj):
        """Display discount value with type"""
        if obj.discount_value_type == 'percentage':
            return f"{obj.discount_value}%"
        return f"${obj.discount_value}"
    discount_value_display.short_description = 'Discount Value'
    
    def budget_info(self, obj):
        """Display budget information with progress"""
        used_percentage = (obj.used_budget / obj.total_budget * 100) if obj.total_budget > 0 else 0
        
        if used_percentage >= 90:
            color = 'red'
        elif used_percentage >= 70:
            color = 'orange'
        else:
            color = 'green'
        
        return format_html(
            '<span style="color: {};">${} / ${} ({}%)</span>',
            color,
            obj.used_budget,
            obj.total_budget,
            round(used_percentage, 1)
        )
    budget_info.short_description = 'Budget Usage'
    
    def get_queryset(self, request):
        """Optimize queryset with select_related"""
        queryset = super().get_queryset(request)
        return queryset.select_related('created_by').prefetch_related('target_customers')
    
    def save_model(self, request, obj, form, change):
        """Set created_by when creating new campaign"""
        if not change:  # Creating new object
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(CustomerCampaignUsage)
class CustomerCampaignUsageAdmin(admin.ModelAdmin):
    """Admin interface for CustomerCampaignUsage model"""
    
    list_display = [
        'customer_info', 'campaign_name', 'usage_date', 'transaction_count',
        'total_discount_amount', 'can_use_display', 'updated_at'
    ]
    list_filter = ['usage_date', 'campaign__discount_type', 'campaign__status']
    search_fields = ['customer__username', 'customer__email', 'campaign__name']
    readonly_fields = ['created_at', 'updated_at']
    raw_id_fields = ['customer', 'campaign']
    
    def customer_info(self, obj):
        """Display customer information"""
        return f"{obj.customer.username} ({obj.customer.email})"
    customer_info.short_description = 'Customer'
    
    def campaign_name(self, obj):
        """Display campaign name with status"""
        return f"{obj.campaign.name} ({obj.campaign.status})"
    campaign_name.short_description = 'Campaign'
    
    def can_use_display(self, obj):
        """Display whether customer can still use campaign"""
        can_use = obj.can_use_campaign()
        color = 'green' if can_use else 'red'
        text = 'Yes' if can_use else 'No'
        return format_html('<span style="color: {};">{}</span>', color, text)
    can_use_display.short_description = 'Can Use Today'
    
    def get_queryset(self, request):
        """Optimize queryset"""
        queryset = super().get_queryset(request)
        return queryset.select_related('customer', 'campaign')


@admin.register(CampaignTransaction)
class CampaignTransactionAdmin(admin.ModelAdmin):
    """Admin interface for CampaignTransaction model"""
    
    list_display = [
        'order_id', 'customer_info', 'campaign_name', 'discount_amount',
        'final_amount', 'status_display', 'transaction_date'
    ]
    list_filter = ['status', 'campaign__discount_type', 'transaction_date']
    search_fields = ['order_id', 'customer__username', 'campaign__name']
    readonly_fields = [
        'id', 'transaction_date', 'completed_at'
    ]
    raw_id_fields = ['customer', 'campaign']
    
    fieldsets = (
        ('Transaction Information', {
            'fields': ('id', 'order_id', 'customer', 'campaign', 'status')
        }),
        ('Financial Details', {
            'fields': ('cart_value', 'delivery_charge', 'discount_amount', 'final_amount')
        }),
        ('Tracking Information', {
            'fields': ('user_agent', 'ip_address')
        }),
        ('Timestamps', {
            'fields': ('transaction_date', 'completed_at'),
            'classes': ('collapse',)
        }),
    )
    
    def customer_info(self, obj):
        """Display customer information"""
        return f"{obj.customer.username} ({obj.customer.email})"
    customer_info.short_description = 'Customer'
    
    def campaign_name(self, obj):
        """Display campaign name"""
        return obj.campaign.name
    campaign_name.short_description = 'Campaign'
    
    def status_display(self, obj):
        """Display status with color coding"""
        status_colors = {
            'pending': 'orange',
            'completed': 'green',
            'failed': 'red',
            'refunded': 'blue'
        }
        color = status_colors.get(obj.status, 'black')
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            color,
            obj.get_status_display()
        )
    status_display.short_description = 'Status'
    
    def get_queryset(self, request):
        """Optimize queryset"""
        queryset = super().get_queryset(request)
        return queryset.select_related('customer', 'campaign')
    
    actions = ['mark_completed', 'mark_failed']
    
    def mark_completed(self, request, queryset):
        """Mark selected transactions as completed"""
        updated = 0
        for transaction in queryset.filter(status='pending'):
            transaction.mark_completed()
            updated += 1
        
        self.message_user(
            request,
            f'{updated} transactions marked as completed.'
        )
    mark_completed.short_description = 'Mark selected transactions as completed'
    
    def mark_failed(self, request, queryset):
        """Mark selected transactions as failed"""
        updated = queryset.filter(status='pending').update(status='failed')
        
        self.message_user(
            request,
            f'{updated} transactions marked as failed.'
        )
    mark_failed.short_description = 'Mark selected transactions as failed'


# Admin site customization
admin.site.site_header = "Campaign Management System"
admin.site.site_title = "Campaign Admin"
admin.site.index_title = "Welcome to Campaign Management"
