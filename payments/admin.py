"""
Admin interface para gerenciamento de pagamentos.

Este módulo configura a interface administrativa do Django
para visualizar e gerenciar pagamentos e webhooks.
"""

from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils.safestring import mark_safe
import json

from .models import Payment, PaymentWebhook


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    """
    Interface administrativa para Payment.

    Recursos:
    - Listagem com filtros
    - Busca por múltiplos campos
    - Exibição de status colorido
    - Readonly fields para proteção de dados
    - Formatação JSON do raw_response
    """

    list_display = [
        'id',
        'mercadopago_id_short',
        'payment_method_badge',
        'amount',
        'installments',
        'status_badge',
        'payer_email',
        'created_at',
        'action_buttons'
    ]

    list_filter = [
        'payment_method',
        'status',
        'created_at',
        'approved_at',
    ]

    search_fields = [
        'id',
        'mercadopago_id',
        'external_reference',
        'payer_email',
        'payer_identification',
        'description',
    ]

    readonly_fields = [
        'id',
        'mercadopago_id',
        'external_reference',
        'status',
        'status_detail',
        'raw_response_formatted',
        'created_at',
        'updated_at',
        'approved_at',
    ]

    fieldsets = (
        ('Identificação', {
            'fields': ('id', 'mercadopago_id', 'external_reference', 'user')
        }),
        ('Dados do Pagamento', {
            'fields': (
                'payment_method',
                'amount',
                'installments',
                'description',
            )
        }),
        ('Status', {
            'fields': ('status', 'status_detail')
        }),
        ('Pagador', {
            'fields': ('payer_email', 'payer_identification')
        }),
        ('Metadados', {
            'fields': ('raw_response_formatted',),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'approved_at')
        }),
    )

    date_hierarchy = 'created_at'
    ordering = ['-created_at']
    list_per_page = 50

    def mercadopago_id_short(self, obj):
        """Exibe ID do MP truncado."""
        if obj.mercadopago_id:
            return f"{obj.mercadopago_id[:15]}..." if len(obj.mercadopago_id) > 15 else obj.mercadopago_id
        return "-"
    mercadopago_id_short.short_description = "MP ID"

    def payment_method_badge(self, obj):
        """Exibe método de pagamento com badge colorido."""
        colors = {
            'card': 'primary',
            'pix': 'success',
            'boleto': 'warning',
        }
        color = colors.get(obj.payment_method, 'secondary')
        return format_html(
            '<span class="badge badge-{}">{}</span>',
            color,
            obj.get_payment_method_display()
        )
    payment_method_badge.short_description = "Método"

    def status_badge(self, obj):
        """Exibe status com badge colorido."""
        colors = {
            'pending': 'warning',
            'approved': 'success',
            'authorized': 'info',
            'in_process': 'info',
            'in_mediation': 'warning',
            'rejected': 'danger',
            'cancelled': 'secondary',
            'refunded': 'dark',
            'charged_back': 'danger',
        }
        color = colors.get(obj.status, 'secondary')
        return format_html(
            '<span class="badge badge-{}">{}</span>',
            color,
            obj.get_status_display()
        )
    status_badge.short_description = "Status"

    def action_buttons(self, obj):
        """Botões de ação para cada pagamento."""
        buttons = []

        # Botão ver detalhes
        detail_url = reverse('admin:payments_payment_change', args=[obj.pk])
        buttons.append(
            f'<a class="button" href="{detail_url}">Ver</a>'
        )

        # Botão PIX
        if obj.payment_method == 'pix' and obj.get_pix_url():
            buttons.append(
                f'<a class="button" href="{obj.get_pix_url()}" target="_blank">PIX</a>'
            )

        # Botão Boleto
        if obj.payment_method == 'boleto' and obj.get_boleto_url():
            buttons.append(
                f'<a class="button" href="{obj.get_boleto_url()}" target="_blank">Boleto</a>'
            )

        return format_html(' '.join(buttons))
    action_buttons.short_description = "Ações"

    def raw_response_formatted(self, obj):
        """Formata JSON do raw_response para exibição."""
        if obj.raw_response:
            try:
                formatted = json.dumps(obj.raw_response, indent=2, ensure_ascii=False)
                return format_html('<pre style="max-height: 400px; overflow: auto;">{}</pre>', formatted)
            except Exception:
                return str(obj.raw_response)
        return "-"
    raw_response_formatted.short_description = "Resposta do MercadoPago"

    def has_delete_permission(self, request, obj=None):
        """Desabilita deleção de pagamentos."""
        return False

    def has_add_permission(self, request):
        """Desabilita criação manual de pagamentos pelo admin."""
        return False


@admin.register(PaymentWebhook)
class PaymentWebhookAdmin(admin.ModelAdmin):
    """
    Interface administrativa para PaymentWebhook.

    Recursos:
    - Visualização de webhooks recebidos
    - Filtro por processado/não processado
    - Formatação JSON dos dados
    """

    list_display = [
        'id',
        'payment',
        'action',
        'processed_badge',
        'created_at',
    ]

    list_filter = [
        'action',
        'processed',
        'created_at',
    ]

    search_fields = [
        'payment__mercadopago_id',
        'payment__id',
        'action',
    ]

    readonly_fields = [
        'payment',
        'action',
        'data_formatted',
        'processed',
        'created_at',
    ]

    fieldsets = (
        ('Informações', {
            'fields': ('payment', 'action', 'processed')
        }),
        ('Dados do Webhook', {
            'fields': ('data_formatted',),
        }),
        ('Timestamp', {
            'fields': ('created_at',)
        }),
    )

    date_hierarchy = 'created_at'
    ordering = ['-created_at']
    list_per_page = 50

    def processed_badge(self, obj):
        """Exibe status de processado com badge."""
        if obj.processed:
            return format_html('<span class="badge badge-success">Processado</span>')
        return format_html('<span class="badge badge-warning">Pendente</span>')
    processed_badge.short_description = "Status"

    def data_formatted(self, obj):
        """Formata JSON dos dados do webhook."""
        if obj.data:
            try:
                formatted = json.dumps(obj.data, indent=2, ensure_ascii=False)
                return format_html('<pre style="max-height: 400px; overflow: auto;">{}</pre>', formatted)
            except Exception:
                return str(obj.data)
        return "-"
    data_formatted.short_description = "Dados do Webhook"

    def has_delete_permission(self, request, obj=None):
        """Permite deleção apenas de webhooks antigos."""
        # Pode adicionar lógica aqui se necessário
        return request.user.is_superuser

    def has_add_permission(self, request):
        """Desabilita criação manual de webhooks."""
        return False

    def has_change_permission(self, request, obj=None):
        """Apenas visualização, não edição."""
        return False


# Customização do Admin Site (opcional)
admin.site.site_header = "Admin - MercadoPago Payments"
admin.site.site_title = "MercadoPago Admin"
admin.site.index_title = "Gerenciamento de Pagamentos"
