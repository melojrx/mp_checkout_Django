from django.apps import AppConfig


class PaymentsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'payments'
    verbose_name = 'Pagamentos MercadoPago'

    def ready(self):
        """
        Importar signals quando o app estiver pronto.
        """
        # import payments.signals  # Descomente se criar signals
        pass
