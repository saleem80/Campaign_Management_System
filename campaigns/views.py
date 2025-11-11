from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from django.contrib.auth.models import User
from django.db.models import Q, F
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import logging

from .models import Campaign, CustomerCampaignUsage
from .serializers import (
    CampaignSerializer, CampaignListSerializer,
    DiscountCalculationRequestSerializer,
    DiscountCalculationResponseSerializer,
)

logger = logging.getLogger(__name__)


class StandardResultsSetPagination(PageNumberPagination):
    # Standard pagination for API responses
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class CampaignViewSet(viewsets.ModelViewSet):
    """
    Simple Campaign CRUD and available discounts endpoint
    
    Provides:
    - GET /campaigns/ - List all campaigns
    - GET /campaigns/{id}/ - Retrieve specific campaign
    - POST /campaigns/ - Create new campaign
    - PUT/PATCH /campaigns/{id}/ - Update campaign
    - DELETE /campaigns/{id}/ - Delete campaign
    
    Additional action:
    - GET /campaigns/available/ - Get available discount campaigns for given cart params
    """
    
    queryset = Campaign.objects.all()
    pagination_class = StandardResultsSetPagination
    permission_classes = [permissions.IsAuthenticated]
    
    def get_serializer_class(self):
        # Return appropriate serializer based on action
        if self.action == 'list':
            return CampaignListSerializer
        return CampaignSerializer
    
    def get_queryset(self):
        # Filter campaigns based on query parameters
        queryset = Campaign.objects.select_related('created_by').prefetch_related('target_customers')
        
        # Filter by status
        status_filter = self.request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        # Filter by discount type
        discount_type = self.request.query_params.get('discount_type')
        if discount_type:
            queryset = queryset.filter(discount_type=discount_type)
        
        # Filter by sponsor
        sponsor_type = self.request.query_params.get('sponsor_type')
        sponsor_id = self.request.query_params.get('sponsor_id')
        if sponsor_type:
            queryset = queryset.filter(sponsor_type=sponsor_type)
        if sponsor_id:
            queryset = queryset.filter(sponsor_id=sponsor_id)
        
        # Filter by active campaigns
        active_only = self.request.query_params.get('active_only')
        if active_only and active_only.lower() == 'true':
            today = date.today()
            queryset = queryset.filter(
                status='active',
                start_date__lte=today,
                end_date__gte=today
            )
        
        # Search by name
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(description__icontains=search)
            )
        
        return queryset
    
    @action(detail=False, methods=['get'], url_path='available', permission_classes=[permissions.AllowAny])
    def available(self, request):
        """
        GET /campaigns/available/?cart_value=100.00&delivery_charge=10.00&customer_id=1&sponsor_type=vendor&sponsor_id=vendor123
        Returns available discount campaigns and computed totals for provided cart params.
        """
        # Validate query parameters using existing serializer
        serializer = DiscountCalculationRequestSerializer(data=request.query_params)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        try:
            data = serializer.validated_data
            cart_value = data['cart_value']
            delivery_charge = data.get('delivery_charge', Decimal('0.00'))
            customer_id = data.get('customer_id')
            sponsor_type = data.get('sponsor_type')
            sponsor_id = data.get('sponsor_id')

            # Get customer if provided
            customer = None
            if customer_id:
                try:
                    customer = User.objects.get(id=customer_id)
                except User.DoesNotExist:
                    return Response({'error': 'Customer not found'}, status=status.HTTP_404_NOT_FOUND)

            # Base query for active campaigns within date and budget
            campaigns_query = Campaign.objects.filter(
                status='active',
                start_date__lte=date.today(),
                end_date__gte=date.today(),
                minimum_cart_value__lte=cart_value
            ).exclude(
                used_budget__gte=F('total_budget')
            )

            # Optional sponsor filters
            if sponsor_type:
                campaigns_query = campaigns_query.filter(sponsor_type=sponsor_type)
            if sponsor_id:
                campaigns_query = campaigns_query.filter(sponsor_id=sponsor_id)

            available_campaigns = []
            total_cart_discount = Decimal('0.00')
            total_delivery_discount = Decimal('0.00')

            def q2(x: Decimal) -> Decimal:
                return (x or Decimal('0.00')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

            for campaign in campaigns_query:
                # Customer eligibility
                if customer and not campaign.is_customer_eligible(customer):
                    continue

                # Daily usage limit
                if customer:
                    usage, _ = CustomerCampaignUsage.objects.get_or_create(
                        customer=customer,
                        campaign=campaign,
                        usage_date=date.today(),
                        defaults={'transaction_count': 0}
                    )
                    if not usage.can_use_campaign():
                        continue

                # Compute discount
                discount_amount = q2(campaign.calculate_discount(cart_value, delivery_charge))
                if discount_amount > 0:
                    available_campaigns.append({
                        'id': str(campaign.id),
                        'name': campaign.name,
                        'description': campaign.description,
                        'discount_type': campaign.discount_type,
                        'discount_value': str(campaign.discount_value),
                        'discount_value_type': campaign.discount_value_type,
                        'discount_amount': str(discount_amount),
                        'sponsor_type': campaign.sponsor_type,
                        'sponsor_id': campaign.sponsor_id,
                    })
                    if campaign.discount_type == 'cart':
                        total_cart_discount += discount_amount
                    else:
                        total_delivery_discount += discount_amount

            total_discount = q2(total_cart_discount + total_delivery_discount)
            final_cart_value = q2(cart_value - total_cart_discount)
            final_delivery_charge = q2(delivery_charge - total_delivery_discount)
            final_total = q2(final_cart_value + final_delivery_charge)

            response_data = {
                'available_campaigns': available_campaigns,
                'total_cart_discount': str(q2(total_cart_discount)),
                'total_delivery_discount': str(q2(total_delivery_discount)),
                'total_discount': str(q2(total_discount)),
                'final_cart_value': str(q2(final_cart_value)),
                'final_delivery_charge': str(q2(final_delivery_charge)),
                'final_total': str(q2(final_total)),
            }

            # Use response serializer for consistent schema
            response_serializer = DiscountCalculationResponseSerializer(data=response_data)
            response_serializer.is_valid(raise_exception=True)
            return Response(response_serializer.data)

        except Exception as e:
            logger = logging.getLogger(__name__)
            logger.error(f"Error fetching available discounts: {e}")
            return Response({'error': 'Failed to fetch available discounts'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
