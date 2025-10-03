"""
Django Admin para os models de assinaturas.

Configura interfaces administrativas otimizadas para gerenciar
planos, assinaturas e faturas.
"""

from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils.safestring import mark_safe
from .models import SubscriptionPlan, Subscription, Invoice, SubscriptionWebhook


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    """Admin para SubscriptionPlan."""
    
    list_display = [
        'name', 
        'amount_display', 
        'frequency_display',
        'trial_badge',
        'is_active', 
        'is_visible',
        'is_featured',
        'subscription_count',
        'created_at'
    ]
    
    list_filter = [
        'is_active',
        'is_visible',
        'is_featured',
        'frequency_type',
        'has_trial',
        'created_at',
    ]
    
    search_fields = [
        'name',
        'description',
        'mercadopago_plan_id',
    ]
    
    readonly_fields = [
        'mercadopago_plan_id',
        'created_at',
        'updated_at',
        'subscription_count',
    ]
    
    fieldsets = (
        ('Identificação', {
            'fields': (
                'name',
                'description',
                'mercadopago_plan_id',
            )
        }),
        ('Valores e Frequência', {
            'fields': (
                'amount',
                'currency',
                'frequency',
                'frequency_type',
            )
        }),
        ('Ciclo de Vida', {
            'fields': (
                'repetitions',
                'billing_day',
                'billing_day_proportional',
            )
        }),
        ('Período de Teste (Trial)', {
            'fields': (
                'has_trial',
                'trial_frequency',
                'trial_frequency_type',
            ),
            'classes': ('collapse',),
        }),
        ('Métodos de Pagamento', {
            'fields': (
                'allowed_payment_methods',
            ),
            'classes': ('collapse',),
        }),
        ('Visibilidade e Status', {
            'fields': (
                'is_active',
                'is_visible',
                'is_featured',
            )
        }),
        ('Recursos/Benefícios', {
            'fields': (
                'features',
            ),
            'classes': ('collapse',),
        }),
        ('URLs e Metadata', {
            'fields': (
                'back_url',
                'metadata',
            ),
            'classes': ('collapse',),
        }),
        ('Informações do Sistema', {
            'fields': (
                'subscription_count',
                'created_at',
                'updated_at',
            ),
            'classes': ('collapse',),
        }),
    )
    
    list_per_page = 20
    
    def amount_display(self, obj):
        """Exibe o valor formatado."""
        return format_html(
            '<strong style="color: #28a745;">R$ {:.2f}</strong>',
            obj.amount
        )
    amount_display.short_description = 'Valor'
    
    def frequency_display(self, obj):
        """Exibe frequência formatada."""
        freq_type = obj.get_frequency_type_display()
        return f'{obj.frequency} {freq_type}'
    frequency_display.short_description = 'Frequência'
    
    def trial_badge(self, obj):
        """Exibe badge de trial."""
        if obj.has_trial:
            trial_text = obj.get_trial_display()
            return format_html(
                '<span style="background: #ffc107; color: #000; padding: 3px 8px; border-radius: 3px; font-size: 11px;">{}</span>',
                trial_text
            )
        return '—'
    trial_badge.short_description = 'Trial'
    
    def subscription_count(self, obj):
        """Conta assinaturas vinculadas ao plano."""
        count = obj.subscriptions.count()
        if count > 0:
            url = reverse('admin:subscriptions_subscription_changelist') + f'?plan__id__exact={obj.id}'
            return format_html(
                '<a href="{}">{} assinatura(s)</a>',
                url, count
            )
        return '0 assinaturas'
    subscription_count.short_description = 'Assinaturas'


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    """Admin para Subscription."""
    
    list_display = [
        'id',
        'user_link',
        'plan_link',
        'status_badge',
        'current_amount_display',
        'next_billing_display',
        'payment_stats',
        'created_at',
    ]
    
    list_filter = [
        'status',
        'plan',
        'created_at',
        'next_billing_date',
    ]
    
    search_fields = [
        'mercadopago_subscription_id',
        'external_reference',
        'payer_email',
        'payer_identification',
        'user__email',
        'user__username',
    ]
    
    readonly_fields = [
        'mercadopago_subscription_id',
        'external_reference',
        'raw_response',
        'created_at',
        'updated_at',
        'cancelled_at',
        'payment_count',
        'failed_payment_count',
    ]
    
    fieldsets = (
        ('Identificação', {
            'fields': (
                'mercadopago_subscription_id',
                'external_reference',
            )
        }),
        ('Relacionamentos', {
            'fields': (
                'user',
                'plan',
            )
        }),
        ('Dados do Pagador', {
            'fields': (
                'payer_email',
                'payer_identification',
            )
        }),
        ('Cartão', {
            'fields': (
                'card_token_id',
                'card_last_four_digits',
            ),
            'classes': ('collapse',),
        }),
        ('Datas Importantes', {
            'fields': (
                'start_date',
                'end_date',
                'next_billing_date',
            )
        }),
        ('Status', {
            'fields': (
                'status',
                'status_detail',
                'current_amount',
            )
        }),
        ('Estatísticas', {
            'fields': (
                'payment_count',
                'failed_payment_count',
            )
        }),
        ('Dados Técnicos', {
            'fields': (
                'raw_response',
            ),
            'classes': ('collapse',),
        }),
        ('Informações do Sistema', {
            'fields': (
                'created_at',
                'updated_at',
                'cancelled_at',
            ),
            'classes': ('collapse',),
        }),
    )
    
    list_per_page = 20
    date_hierarchy = 'created_at'
    
    def user_link(self, obj):
        """Link para o usuário."""
        if obj.user:
            url = reverse('admin:auth_user_change', args=[obj.user.id])
            return format_html('<a href="{}">{}</a>', url, obj.user.email)
        return obj.payer_email
    user_link.short_description = 'Usuário'
    
    def plan_link(self, obj):
        """Link para o plano."""
        url = reverse('admin:subscriptions_subscriptionplan_change', args=[obj.plan.id])
        return format_html('<a href="{}">{}</a>', url, obj.plan.name)
    plan_link.short_description = 'Plano'
    
    def status_badge(self, obj):
        """Badge colorido para o status."""
        color = obj.get_status_display_color()
        colors_map = {
            'warning': '#ffc107',
            'success': '#28a745',
            'info': '#17a2b8',
            'danger': '#dc3545',
            'secondary': '#6c757d',
        }
        bg_color = colors_map.get(color, '#6c757d')
        return format_html(
            '<span style="background: {}; color: #fff; padding: 3px 10px; border-radius: 3px; font-size: 11px; font-weight: bold;">{}</span>',
            bg_color,
            obj.get_status_display()
        )
    status_badge.short_description = 'Status'
    
    def current_amount_display(self, obj):
        """Exibe valor atual."""
        return format_html('<strong>R$ {:.2f}</strong>', obj.current_amount)
    current_amount_display.short_description = 'Valor Atual'
    
    def next_billing_display(self, obj):
        """Exibe próxima cobrança."""
        if obj.next_billing_date:
            return obj.next_billing_date.strftime('%d/%m/%Y')
        return '—'
    next_billing_display.short_description = 'Próxima Cobrança'
    
    def payment_stats(self, obj):
        """Estatísticas de pagamento."""
        return format_html(
            '✅ {} | ❌ {}',
            obj.payment_count,
            obj.failed_payment_count
        )
    payment_stats.short_description = 'Aprovadas/Falhas'
    
    def has_delete_permission(self, request, obj=None):
        """Evita deletar assinaturas com pagamentos aprovados."""
        if obj and obj.payment_count > 0:
            return False
        return super().has_delete_permission(request, obj)


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    """Admin para Invoice."""
    
    list_display = [
        'id',
        'subscription_link',
        'amount_display',
        'due_date_display',
        'status_badge',
        'retry_badge',
        'payment_date_display',
        'created_at',
    ]
    
    list_filter = [
        'status',
        'due_date',
        'payment_date',
        'created_at',
    ]
    
    search_fields = [
        'mercadopago_payment_id',
        'subscription__mercadopago_subscription_id',
        'subscription__external_reference',
        'subscription__payer_email',
    ]
    
    readonly_fields = [
        'mercadopago_payment_id',
        'raw_response',
        'created_at',
        'updated_at',
        'retry_count',
        'last_retry_at',
    ]
    
    fieldsets = (
        ('Identificação', {
            'fields': (
                'mercadopago_payment_id',
                'subscription',
            )
        }),
        ('Valores', {
            'fields': (
                'amount',
                'currency',
            )
        }),
        ('Datas', {
            'fields': (
                'due_date',
                'payment_date',
            )
        }),
        ('Status', {
            'fields': (
                'status',
                'status_detail',
            )
        }),
        ('Tentativas', {
            'fields': (
                'retry_count',
                'last_retry_at',
            )
        }),
        ('Dados Técnicos', {
            'fields': (
                'raw_response',
            ),
            'classes': ('collapse',),
        }),
        ('Informações do Sistema', {
            'fields': (
                'created_at',
                'updated_at',
            ),
            'classes': ('collapse',),
        }),
    )
    
    list_per_page = 20
    date_hierarchy = 'due_date'
    
    def subscription_link(self, obj):
        """Link para a assinatura."""
        url = reverse('admin:subscriptions_subscription_change', args=[obj.subscription.id])
        return format_html(
            '<a href="{}">Assinatura #{}</a>',
            url,
            obj.subscription.id
        )
    subscription_link.short_description = 'Assinatura'
    
    def amount_display(self, obj):
        """Exibe valor."""
        return format_html('<strong>R$ {:.2f}</strong>', obj.amount)
    amount_display.short_description = 'Valor'
    
    def due_date_display(self, obj):
        """Exibe data de vencimento."""
        date_str = obj.due_date.strftime('%d/%m/%Y')
        if obj.is_overdue():
            return format_html(
                '<span style="color: #dc3545; font-weight: bold;">⚠️ {}</span>',
                date_str
            )
        return date_str
    due_date_display.short_description = 'Vencimento'
    
    def status_badge(self, obj):
        """Badge de status."""
        color = obj.get_status_display_color()
        colors_map = {
            'warning': '#ffc107',
            'success': '#28a745',
            'info': '#17a2b8',
            'danger': '#dc3545',
            'secondary': '#6c757d',
        }
        bg_color = colors_map.get(color, '#6c757d')
        return format_html(
            '<span style="background: {}; color: #fff; padding: 3px 10px; border-radius: 3px; font-size: 11px; font-weight: bold;">{}</span>',
            bg_color,
            obj.get_status_display()
        )
    status_badge.short_description = 'Status'
    
    def retry_badge(self, obj):
        """Badge de tentativas."""
        if obj.retry_count > 0:
            return format_html(
                '<span style="background: #dc3545; color: #fff; padding: 3px 8px; border-radius: 3px; font-size: 11px;">🔄 {}</span>',
                obj.retry_count
            )
        return '—'
    retry_badge.short_description = 'Tentativas'
    
    def payment_date_display(self, obj):
        """Exibe data de pagamento."""
        if obj.payment_date:
            return obj.payment_date.strftime('%d/%m/%Y %H:%M')
        return '—'
    payment_date_display.short_description = 'Data Pgto'
    
    def has_delete_permission(self, request, obj=None):
        """Evita deletar faturas pagas."""
        if obj and obj.is_paid():
            return False
        return super().has_delete_permission(request, obj)


@admin.register(SubscriptionWebhook)
class SubscriptionWebhookAdmin(admin.ModelAdmin):
    """Admin para SubscriptionWebhook."""
    
    list_display = [
        'id',
        'action_display',
        'resource_id',
        'subscription_link',
        'processed_badge',
        'retry_badge',
        'received_at',
    ]
    
    list_filter = [
        'action',
        'processed',
        'received_at',
    ]
    
    search_fields = [
        'resource_id',
        'subscription__user__email',
        'subscription__mercadopago_preapproval_id',
    ]
    
    readonly_fields = [
        'subscription',
        'action',
        'resource_id',
        'data',
        'processed',
        'processed_at',
        'error_message',
        'retry_count',
        'received_at',
    ]
    
    fieldsets = (
        ('Webhook', {
            'fields': (
                'action',
                'resource_id',
                'subscription',
            )
        }),
        ('Dados Recebidos', {
            'fields': (
                'data',
            ),
            'classes': ('collapse',),
        }),
        ('Processamento', {
            'fields': (
                'processed',
                'processed_at',
                'error_message',
                'retry_count',
            )
        }),
        ('Metadata', {
            'fields': (
                'received_at',
            )
        }),
    )
    
    date_hierarchy = 'received_at'
    
    ordering = ['-received_at']
    
    def has_add_permission(self, request):
        """Não permite criar webhooks manualmente."""
        return False
    
    def has_delete_permission(self, request, obj=None):
        """Não permite deletar webhooks (auditoria)."""
        return False
    
    def action_display(self, obj):
        """Exibe ação com badge colorido."""
        colors = {
            'subscription.created': '#28a745',
            'subscription.updated': '#17a2b8',
            'subscription.paused': '#ffc107',
            'subscription.cancelled': '#dc3545',
            'payment.created': '#6f42c1',
            'payment.updated': '#6c757d',
        }
        color = colors.get(obj.action, '#6c757d')
        return format_html(
            '<span style="background: {}; color: #fff; padding: 3px 8px; border-radius: 3px; font-size: 11px; font-weight: 500;">{}</span>',
            color,
            obj.get_action_display()
        )
    action_display.short_description = 'Ação'
    
    def subscription_link(self, obj):
        """Link para assinatura relacionada."""
        if obj.subscription:
            url = reverse('admin:subscriptions_subscription_change', args=[obj.subscription.id])
            return format_html('<a href="{}">{}</a>', url, obj.subscription.id)
        return '—'
    subscription_link.short_description = 'Assinatura'
    
    def processed_badge(self, obj):
        """Badge de status de processamento."""
        if obj.processed:
            return format_html(
                '<span style="background: #28a745; color: #fff; padding: 3px 8px; border-radius: 3px; font-size: 11px;">✓ Processado</span>'
            )
        return format_html(
            '<span style="background: #ffc107; color: #000; padding: 3px 8px; border-radius: 3px; font-size: 11px;">⏳ Pendente</span>'
        )
    processed_badge.short_description = 'Status'
    
    def retry_badge(self, obj):
        """Badge de tentativas de retry."""
        if obj.retry_count > 0:
            return format_html(
                '<span style="background: #dc3545; color: #fff; padding: 3px 8px; border-radius: 3px; font-size: 11px;">🔄 {}</span>',
                obj.retry_count
            )
        return '—'
    retry_badge.short_description = 'Tentativas'
