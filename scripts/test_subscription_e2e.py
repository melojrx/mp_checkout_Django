"""
Teste E2E para criação de assinatura usando Playwright.
Este teste simula o fluxo completo de criação de assinatura no navegador.
"""

import asyncio
import json
from playwright.async_api import async_playwright

# Dados de teste do MercadoPago
TEST_DATA = {
    "email": "test_user_123@testuser.com",
    "cpf": "12345678909",
    "card_number": "5031433215406351",  # Mastercard de teste
    "expiration": "1130",  # MM/YY
    "cvv": "123",
    "cardholder_name": "APRO",  # Nome especial para aprovação
}

async def run_test():
    async with async_playwright() as p:
        print("🚀 Iniciando navegador...")
        browser = await p.chromium.launch(headless=False, slow_mo=500)
        context = await browser.new_context()
        page = await context.new_page()
        
        try:
            # 0. Fazer login primeiro
            print("\n🔐 0. Fazendo login...")
            await page.goto("http://localhost:8000/login/")
            await page.wait_for_load_state("networkidle")
            
            # Verificar se há formulário de login
            login_form = await page.query_selector('form[method="post"]')
            if login_form:
                print("   Preenchendo credenciais Django (testuser/test123)...")
                await page.fill('input[name="username"]', 'testuser')
                await page.fill('input[name="password"]', 'test123')
                await page.click('button.btn-login')
                await page.wait_for_load_state("networkidle")
                print("✅ Login Django realizado com sucesso")
            else:
                print("⚠️ Usuário já está autenticado")
            
            # 1. Navegar para página de planos
            print("\n📄 1. Navegando para página de planos...")
            await page.goto("http://localhost:8000/subscriptions/")
            await page.wait_for_load_state("networkidle")
            print("✅ Página de planos carregada")
            
            # 2. Selecionar o Plano Básico (primeiro plano)
            print("\n🎯 2. Selecionando Plano Básico...")
            await page.click('button:has-text("Assinar Agora")') 
            await page.wait_for_load_state("networkidle")
            print(f"✅ Navegado para checkout. URL atual: {page.url}")
            
            # Aguardar o formulário estar visível
            await page.wait_for_selector('#subscription-form', state='visible', timeout=10000)
            print("✅ Formulário de checkout visível")
            
            # 3. Preencher email
            print("\n📧 3. Preenchendo email...")
            await page.wait_for_selector('#payer_email', state='visible', timeout=10000)
            await page.fill('#payer_email', TEST_DATA['email'])
            print(f"✅ Email preenchido: {TEST_DATA['email']}")
            
            # 4. Preencher CPF
            print("\n🆔 4. Preenchendo CPF...")
            await page.fill('#payer_identification', TEST_DATA['cpf'])
            print(f"✅ CPF preenchido: {TEST_DATA['cpf']}")
            
            # 5. Aguardar iframes do MercadoPago serem montados
            print("\n⏳ 5. Aguardando campos do MercadoPago...")
            await page.wait_for_selector('#cardNumber iframe', timeout=10000)
            await page.wait_for_selector('#cardExpirationDate iframe', timeout=10000)
            await page.wait_for_selector('#securityCode iframe', timeout=10000)
            print("✅ Iframes do MercadoPago carregados")
            
            # 6. Preencher número do cartão (dentro do iframe)
            print("\n💳 6. Preenchendo número do cartão...")
            card_frame = page.frame_locator('#cardNumber iframe')
            await card_frame.locator('input#cardNumber').fill(TEST_DATA['card_number'])
            print(f"✅ Número do cartão preenchido")
            
            # 7. Preencher validade (dentro do iframe)
            print("\n📅 7. Preenchendo validade...")
            exp_frame = page.frame_locator('#cardExpirationDate iframe')
            await exp_frame.locator('input#expirationDate').fill(TEST_DATA['expiration'])
            print(f"✅ Validade preenchida: {TEST_DATA['expiration']}")
            
            # 8. Preencher CVV (dentro do iframe)
            print("\n🔒 8. Preenchendo CVV...")
            cvv_frame = page.frame_locator('#securityCode iframe')
            await cvv_frame.locator('input#securityCode').fill(TEST_DATA['cvv'])
            print(f"✅ CVV preenchido")
            
            # 9. Preencher nome do titular
            print("\n👤 9. Preenchendo nome do titular...")
            await page.fill('#cardholderName', TEST_DATA['cardholder_name'])
            print(f"✅ Nome preenchido: {TEST_DATA['cardholder_name']}")
            
            # 10. Aceitar termos
            print("\n✓ 10. Aceitando termos...")
            # Usar click ao invés de check para garantir que funcione
            await page.click('#terms', force=True)
            # Aguardar um pouco para garantir que o estado foi alterado
            await page.wait_for_timeout(500)
            print("✅ Termos aceitos")
            
            # 11. Interceptar a resposta do backend
            print("\n🎬 11. Submetendo formulário...")
            
            # Criar promise para capturar a resposta
            async with page.expect_response(
                lambda response: '/subscriptions/subscribe/' in response.url
            ) as response_info:
                await page.click('#submit-btn')
            
            response = await response_info.value
            response_data = await response.json()
            
            print(f"\n📥 Resposta do servidor:")
            print(f"   Status: {response.status}")
            print(f"   Dados: {json.dumps(response_data, indent=2, ensure_ascii=False)}")
            
            if response.status == 200:
                print("\n✅ ✅ ✅ TESTE PASSOU! ✅ ✅ ✅")
                print(f"   Subscription ID: {response_data.get('subscription_id')}")
                print(f"   Status: {response_data.get('status')}")
                
                # Aguardar redirecionamento
                await page.wait_for_url("**/my-subscriptions-page/**", timeout=5000)
                print("✅ Redirecionado para página de assinaturas")
            else:
                print("\n❌ ❌ ❌ TESTE FALHOU! ❌ ❌ ❌")
                print(f"   Erro: {response_data.get('error')}")
                print(f"   Mensagem: {response_data.get('message')}")
                
        except Exception as e:
            print(f"\n❌ Erro durante o teste: {str(e)}")
            # Tirar screenshot do erro
            await page.screenshot(path='test_error.png')
            print("📸 Screenshot salvo em test_error.png")
            raise
        
        finally:
            print("\n🔚 Fechando navegador...")
            await browser.close()

if __name__ == "__main__":
    print("=" * 60)
    print("🧪 TESTE E2E - CRIAÇÃO DE ASSINATURA")
    print("=" * 60)
    print("\n⚙️  Configuração:")
    print(f"   URL: http://localhost:8000")
    print(f"   Email: {TEST_DATA['email']}")
    print(f"   CPF: {TEST_DATA['cpf']}")
    print(f"   Cartão: {TEST_DATA['card_number'][:4]}...{TEST_DATA['card_number'][-4:]}")
    print(f"   Titular: {TEST_DATA['cardholder_name']} (APROVAÇÃO)")
    print("\n" + "=" * 60)
    
    asyncio.run(run_test())
