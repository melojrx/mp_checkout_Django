Assinaturas com plano associado
Assinaturas com plano associado são utilizadas quando é necessário utilizar a mesma assinatura em ocasiões diferentes e organizá-las em grupos identificáveis. Por exemplo, para uma assinatura mensal e anual de uma academia.

A integração de assinaturas com plano associado é feita em duas etapas. Na primeira, é preciso criar um plano que será associado à assinatura e na segunda, a criação da assinatura.

Criar plano
O plano de assinatura permite definir, entre outros atributos, o título, valor e frequência das assinaturas criadas pelo vendedor. Para criar um plano e associá-lo à uma assinatura, veja o endpoint /preapproval_plan, preencha os atributos necessários e execute a requisição ou, se preferir, utilize o curl abaixo.

Importante
Ao executar a API, o plano estará criado e você terá acesso ao preapproval_plan_id, que na resposta à API, será exibido apenas como id. Este atributo é mandatório para a criação da assinatura.
curl -X POST \

      'https://api.mercadopago.com/preapproval_plan' \
      -H 'Authorization: Bearer YOUR_ACCESS_TOKEN' \
      -H 'Content-Type: application/json' \ 
      -d '{
  "reason": "Yoga classes",
  "auto_recurring": {
    "frequency": 1,
    "frequency_type": "months",
    "repetitions": 12,
    "billing_day": 10,
    "billing_day_proportional": true,
    "free_trial": {
      "frequency": 1,
      "frequency_type": "months"
    },
    "transaction_amount": 10,
    "currency_id": "ARS"
  },
  "payment_methods_allowed": {
    "payment_types": [
      {}
    ],
    "payment_methods": [
      {}
    ]
  },
  "back_url": "https://www.yoursite.com"
}'
Importante
Uma assinatura com plano associado sempre deverá ser criada com seu card_token_id e com status Authorized.
Pronto! Você já criou o plano de assinatura com plano associado. Para finalizar a integração, você precisará criar assinatura agora.

Criar assinatura
Assinatura é uma autorização do pagador para cobranças recorrentes com um meio de pagamento definido (cartão de crédito, por exemplo). Ao realizar a assinatura de um produto/serviço, o cliente concorda com a cobrança periódica de determinado valor pelo período de tempo definido.

Para criar uma assinatura, primeiro você precisará ter o valor preapproval_plan_id.

Em seguida, você pode prosseguir com a integração de duas maneiras: você pode acessar o endpoint /preapproval e preencher os atributos conforme indicado na tabela de parâmetros, ou você também pode usar o curl que fornecemos abaixo.

curl -X POST \
      'https://api.mercadopago.com/preapproval' \
      -H 'Authorization: Bearer YOUR_ACCESS_TOKEN' \
      -H 'Content-Type: application/json' \ 
      -d '{
  "preapproval_plan_id": "2c938084726fca480172750000000000",
  "reason": "Yoga classes",
  "external_reference": "YG-1234",
  "payer_email": "test_user@testuser.com",
  "card_token_id": "e3ed6f098462036dd2cbabe314b9de2a",
  "auto_recurring": {
    "frequency": 1,
    "frequency_type": "months",
    "start_date": "2020-06-02T13:07:14.260Z",
    "end_date": "2022-07-20T15:59:52.581Z",
    "transaction_amount": 10,
    "currency_id": "ARS"
  },
  "back_url": "https://www.mercadopago.com.ar",
  "status": "authorized"
}'
Ao finalizar o preenchimento dos atributos, execute a requisição e pronto! A assinatura com plano associado terá sido criada.

Contas de teste
Utilize contas de teste para garantir que sua integração dê suporte a todos os fluxos e cenários possíveis. Elas têm os mesmos recursos de uma conta real do Mercado Pago, o que permite testar o funcionamento das integrações que você está desenvolvendo.

Importante
Integrações com Checkout Bricks não suportam usuários de teste para testes de integração. Por esse motivo, você não poderá acessar esta seção a partir de uma aplicação criada para este produto. Para mais informações, acesse a documentação Realizar compra teste com Checkout Bricks.
Para realizar um teste é preciso ter pelo menos duas contas:

Vendedor: conta necessária para configurar a aplicação e as credenciais para a cobrança. Esta é a sua conta de usuário.
Comprador: conta necessária para testar o processo de compra.
Integrador: conta utilizada em integrações no modelo marketplace.
Além dessas contas, é importante também utilizar os cartões de teste para testar a integração de pagamento e simular o processo de compra, assim como o saldo na conta do Mercado Pago do usuário de teste. Veja mais detalhes abaixo.

formulário de criação do usuário teste

Para criar contas e testar o funcionamento das integrações, siga os passos abaixo.

No Devsite, navegue até Suas integrações e clique no card correspondente à sua aplicação.
Na página da aplicação, vá até a seção Contas de teste e clique no botão + Criar conta de teste.
Na tela "Criar nova conta", selecione o país de operação da conta. Essa informação não poderá ser editada posteriormente e, além disso, os usuários Comprador e Vendedor precisam ser do mesmo país.
Em seguida, insira uma descrição para identificar a conta. Por exemplo: "Vendedor - loja 1".
A seguir, selecione o tipo de conta que deseja criar, podendo ser: Vendedor, Comprador ou Integrador.
Caso a conta de teste solicite, preencha com um valor fictício em dinheiro que servirá como referência para você testar suas aplicações. Esse valor aparecerá como saldo na conta do Mercado Pago do usuário de teste e poderá ser utilizado para simulação de pagamentos, assim como com os cartões de teste.
Autorize o uso dos seus dados pessoais conforme aDeclaração de Privacidade e certifique que sua conta usa as ferramentas do Mercado Pago de acordo com os Termos e condições marcando a caixa de seleção.
Clique em Criar conta de teste.
Pronto! A conta de teste foi criada e será exibida na tabela com as informações abaixo.

lista de usuários de teste

Identificação da conta: Descrição para identificação da conta de teste.
Tipo de conta: Classificador do tipo de conta. Pode ser: Vendedor, Comprador ou Integrador.
País: Local de origem da conta selecionado em seu cadastro.
User ID: Número de identificação do usuário (criado automaticamente).
Usuário: Username da conta de teste gerado automaticamente. Esse é o username utilizado para fazer login com o test user.
Senha: Senha de acesso à conta do usuário de teste gerada automaticamente. Para gerar uma nova senha, clique nos 3 pontos verticais ao final da linha da tabela e selecione a opção Gerar nova senha.
Nota
Para editar a identificação da conta ou adicionar mais dinheiro fictício para testar suas aplicações, clique nos 3 pontos verticais ao final da linha da tabela e selecione a opção Editar dados. É possível criar até 15 contas de usuários de teste simultaneamente, no entanto, ainda não é possível deletá-las.
Validar login com usuários teste
Ao realizar o login com usuários de teste e acessar algumas seções do Painel do Desenvolvedor, a autenticação da conta mediante um código enviado por e-mail pode ser solicitada.

Como se tratam de usuários fictícios, você não terá acesso ao e-mail que receberá o código. Em vez disso, você deve realizar essa autenticação inserindo os últimos 6 dígitos que compõem o User ID da conta de teste ou os últimos 6 dígitos que compõem o Access Token produtivo.

Importante
Para acessar o User ID ou o Access Token de uma conta de teste, é necessário criar previamente uma aplicação. Para isso, consulte a documentação Painel do Desenvolvedor. Caso tenha dúvidas sobre como obter o User ID ou o Access Token, consulte Detalhes da aplicação ou Credenciais.
Tenha em mente que ao fazer login com uma conta de teste, você não terá acesso a determinadas seções do Painel do desenvolvedor, como "Credenciais de teste" ou "Qualidade de integração". São seções que não são necessárias para este tipo de conta e também podem interferir na sua utilização adequada.

Vendedor1

Vendedor

País

BrasilBrasil
User ID

2902298258
Usuário

TESTUSER2367...
Senha

DnA4EWyFbf
Comprador1

Comprador

País

BrasilBrasil
User ID

2902306280
Usuário

TESTUSER2500...
Senha

PaFeYrosyX
integrador1

Integrador

País

BrasilBrasil
User ID

2902298260
Usuário

TESTUSER4985...
Senha

4XZO1O3mSH

cartões de teste
De acordo com seu país, use cartões de teste para meios de pagamento locais e simule diferentes transações.

Só use os cartões de teste disponibilizados aqui. Evite usar cartões reais ou inventados, porque eles causam erros.
Selecione um país

BrasilBrasil
Cartão	Número	Código de segurança	Data de vencimento
Mastercard
5031 4332 1540 6351
123
11/30
Visa
4235 6477 2802 5682
123
11/30
American Express
3753 651535 56885
1234
11/30
Elo Debito
5067 7667 8388 8311
123
11/30

Para testar diferentes resultados de pagamento, insira o status desejado no nome do titular do cartão:

Status de pagamento	Descrição	Documento de identidade
APRO
Pagamento aprovado
(CPF) 12345678909
OTHE
Recusado por erro geral
(CPF) 12345678909
CONT
Pagamento pendente
-
CALL
Recusado com validação para autorizar
-
FUND
Recusado por quantia insuficiente
-
SECU
Recusado por código de segurança inválido
-
EXPI
Recusado por problema com a data de vencimento
-
FORM
Recusado por erro no formulário
-






