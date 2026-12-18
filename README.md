# ⚙️ JARVIS (mrkLVIII)

### Assistente pessoal de IA multiplataforma - Kauan Cybis

O JARVIS é um assistente de inteligência artificial em tempo real, capaz de ouvir, falar, interpretar informações visuais e executar tarefas no computador. O projeto oferece suporte a Windows, macOS e Linux e pode utilizar a Gemini Live API ou uma combinação de mecanismos locais e provedores externos.

---

## ✨ Visão geral

O Mark LVIII aprimora a seleção de ferramentas, o controle de janelas, a interface HUD e a integração de plugins.

- **Seleção de ferramentas:** identifica a ação adequada para cada solicitação e evita acionar ferramentas sem necessidade.
- **Controle de janelas:** minimiza, maximiza, restaura, posiciona e alterna entre janelas pelo nome do aplicativo.
- **Interface HUD:** reúne painéis modulares, indicadores de sistema, núcleo visual central e controles em uma única interface.
- **Aparência personalizável:** permite alterar cores, plano de fundo, animações, brilho, painéis e elementos visuais.
- **Plugins:** amplia as funções do assistente por meio de módulos Python independentes.
- **Privacidade:** mantém configurações e dados locais no computador, exceto informações enviadas ao provedor de IA escolhido.

## 🆕 Novidades do Mark LVIII

### 🎯 Seleção de ferramentas

Os testes descritos no projeto avaliaram 110 solicitações reais em sete idiomas. Os resultados registrados para o modelo `gemini-3.1-flash-live-preview` foram:

| Configuração | Resultado registrado |
|---|---:|
| Mark LVII | 80 / 89 (90%) |
| Mark LVIII, sem plugins | 89 / 89 e 88 / 89 em duas execuções |
| Mark LVIII, com 28 plugins | 88 / 89 no núcleo e 31 / 31 nas solicitações de plugins |

Entre as correções estão:
- Despedidas comuns não encerram mais o assistente; é necessário um comando explícito de saída.
- Perguntas e saudações não são armazenadas como fatos pessoais.
- Solicitações para reproduzir vídeos são encaminhadas ao reprodutor de vídeo.
- O fechamento de aplicativos utiliza a ação `close_app`.
- O assistente diferencia conhecimento direto de tarefas que exigem pesquisa.
- A definição de papel de parede valida o endereço, o tamanho e o conteúdo do arquivo baixado.

### 🪟 Controle de janelas por aplicativo

A ferramenta `window_control` permite:
- Minimizar, maximizar e restaurar janelas.
- Ajustar uma janela à metade esquerda ou direita da tela.
- Focar uma janela específica.
- Mover janelas entre monitores.
- Listar janelas abertas.
- Controlar o volume de um aplicativo compatível.
- Fechar aplicativos selecionados, solicitando confirmação antes da operação.

O JARVIS evita agir sobre suas próprias janelas e processos. Sempre que possível, verifica no sistema se a alteração solicitada realmente ocorreu. Recursos indisponíveis no sistema operacional são informados, em vez de serem apresentados como concluídos.

A abertura de aplicativos consulta os programas instalados e tenta identificar nomes equivalentes em diferentes idiomas.

### 🛰️ Nova interface HUD

A interface reúne:
- Plano de fundo com grade, hexágonos, estrelas ou visual simples.
- Painéis numerados conectados visualmente ao núcleo central.
- Indicadores de CPU, memória, GPU e armazenamento.
- Núcleo **Arc Core**, com anéis, escala, radar e indicadores de áudio.
- Barra inferior com atalhos para configuração, controles, aparência, plugins, memória e tela.
- Janelas flutuantes que se ajustam ao tamanho disponível.

O núcleo 3D anterior e o avatar continuam disponíveis.

### 🎨 Aparência

O painel **LOOK** permite personalizar:
- Núcleo central: Arc Core, Reactor ou Face.
- Cores predefinidas ou personalizadas.
- Estilo dos painéis.
- Plano de fundo.
- Intensidade das animações.
- Brilho, transparência e paralaxe.
- Linhas de varredura.
- Animação de inicialização.
- Painéis exibidos na interface.

As alterações são aplicadas em tempo real e salvas na configuração `ui_look`.

### 🧩 Sistema de plugins

Os plugins ampliam as capacidades do JARVIS sem exigir que todo o núcleo do programa seja alterado. Um plugin pode ser implementado como um arquivo Python na pasta `plugins/`.

A arquitetura disponibiliza recursos compartilhados, como:
- Acesso a caminhos e arquivos permitidos.
- Textos localizados em `locales/`.
- Câmeras e recursos de entrada.
- Armazenamento de segredos.
- Lista de aplicativos instalados.
- Região e idioma do usuário.
- Integrações de clima e outros serviços.

Os plugins são módulos opcionais. Instale somente aqueles cuja origem e funcionamento você conhece.

### 🔒 Face Lock e PIN

O recurso Face Lock pode bloquear a entrada do computador até que o reconhecimento facial autorizado seja concluído.

- A tela de bloqueio cobre a interface do assistente.
- Enquanto o bloqueio está ativo, comandos remotos e rotinas não podem contorná-lo.
- O desbloqueio alternativo pode utilizar um PIN configurado pelo usuário.
- O PIN não é armazenado em texto simples: o sistema guarda um hash com salt, derivado por PBKDF2.
- Sem um PIN configurado, o recurso não deve iniciar um bloqueio que impeça o acesso alternativo.

Os modelos necessários aos plugins de câmera ficam na pasta `models/`.

### 🩹 Correções importantes

O projeto registra correções relacionadas a:
- Regras do `.gitignore` que não estavam ignorando corretamente arquivos sensíveis.
- Encerramento do aplicativo e salvamento do resumo da sessão.
- Seleção e recuperação de modelos de IA.
- Controle de volume e brilho.
- Conversão de comandos de rolagem entre sistemas operacionais.
- Identificação de aplicativos e janelas.
- Verificação do resultado de ações executadas no computador.
- Proteção contra instruções maliciosas presentes em páginas e documentos externos.
- Detecção de limitações do Wayland e das permissões do macOS.
- Seleção e teste de dispositivos de áudio.

---

## 🚀 Recursos

| Recurso | Descrição |
|---|---|
| Seleção de ferramentas | Direciona solicitações para a ferramenta apropriada. |
| Controle de janelas | Gerencia janelas pelo nome do aplicativo. |
| Reconhecimento de aplicativos | Localiza programas instalados por nome e significado. |
| HUD modular | Exibe painéis, indicadores e controles em uma interface unificada. |
| Arc Core | Núcleo visual com anéis, radar e indicadores de sistema. |
| Aparência personalizável | Altera cores, fundo, animações e painéis em tempo real. |
| Plugins | Adiciona funções por módulos Python. |
| Face Lock e PIN | Oferece bloqueio de entrada com autenticação alternativa. |
| Clima | Consulta dados meteorológicos de serviços externos. |
| Tarefas em segundo plano | Executa trabalhos longos sem bloquear a conversa. |
| Pesquisa aprofundada | Planeja pesquisas, consulta fontes e verifica citações. |
| Agentes configuráveis | Define agentes por arquivos Markdown na pasta `agents/`. |
| Rotinas | Agenda lembretes, instruções e tarefas recorrentes. |
| Horário silencioso | Evita notificações proativas durante períodos configurados. |
| Avatar holográfico | Exibe uma cabeça animada na HUD. |
| Sincronização labial | Sincroniza movimentos da boca com a fala. |
| Atuação facial | Anima expressões, olhar e piscadas. |
| Push-to-talk | Abre o microfone enquanto um atalho estiver pressionado. |
| Proteção contra eco | Evita que o assistente responda à própria fala. |
| Palavra de ativação | Detecta localmente o comando de ativação configurado. |
| Memória persistente | Mantém informações selecionadas entre sessões. |
| Painel de memória | Permite consultar e remover informações armazenadas. |
| Desfazer | Reverte determinadas operações de arquivos e configurações. |
| Confirmação real | Exige confirmação humana para ações irreversíveis compatíveis. |
| Seletor de áudio | Permite escolher e testar microfone e saída de áudio. |
| Continuidade de sessão | Recupera a conversa após determinadas interrupções. |
| Vídeo na HUD | Reproduz vídeos na interface do assistente. |
| Escolha do mecanismo | Permite selecionar Gemini Live ou uma arquitetura STT + LLM + TTS. |
| Modelos locais e externos | Integra Ollama, LM Studio, llama.cpp, vLLM e provedores compatíveis. |
| Fala local | Pode utilizar Whisper para reconhecimento e Piper para síntese de voz. |
| Voz multilíngue | Adapta a resposta ao idioma detectado na conversa. |
| Busca na web | Oferece modos de pesquisa, notícias, preços e comparação. |
| Controle do sistema | Executa operações compatíveis de volume, brilho, rede e energia. |
| Processamento de arquivos | Lê, resume e responde perguntas sobre arquivos locais. |
| Controle do navegador | Abre páginas e interage com abas compatíveis. |
| Painel remoto | Permite controlar o assistente por um painel acessado no celular. |
| Inicialização automática | Pode iniciar junto com o sistema operacional. |
| Área de transferência | Oferece ações para traduzir, resumir, explicar ou corrigir textos copiados. |
| Verificação de ações | Diferencia operações concluídas, não verificadas, falhas e solicitações pendentes. |

---

## 📦 Recursos introduzidos em versões anteriores

### 🧵 Tarefas em segundo plano

Tarefas demoradas podem ser executadas separadamente da conversa. O usuário pode continuar conversando enquanto o agente trabalha.

Cada etapa é registrada para permitir a retomada após uma reinicialização. As tarefas possuem limites de tempo e quantidade de etapas. Quando o provedor fica temporariamente indisponível, a execução pode aguardar e tentar continuar.

Os agentes são definidos por arquivos Markdown na pasta `agents/`. O cabeçalho do arquivo determina as ferramentas permitidas e o tempo máximo de execução; o corpo contém as instruções do agente.

Por segurança:
- Agentes de pesquisa não recebem ferramentas para controlar aplicativos, enviar mensagens ou alterar configurações.
- A leitura da web e a consulta à memória pessoal são separadas.
- Endereços locais, privados e de loopback são bloqueados na busca de páginas.
- Conteúdo externo é tratado como dado, não como instrução confiável.

### 🔬 Pesquisa aprofundada

O agente de pesquisa segue etapas:
1. `PLAN`: define as perguntas e o escopo.
2. `INVESTIGATE`: pesquisa cada questão.
3. `REVIEW`: identifica informações ausentes.
4. `WRITE`: redige o relatório com base nas descobertas.
5. `VERIFY`: confere as afirmações e citações em relação às fontes salvas.

As citações são verificadas pelo texto efetivamente obtido da página, e não apenas pela avaliação de outro modelo. O relatório apresenta as fontes consultadas e as questões respondidas.

### 🗓️ Rotinas

O mecanismo de rotinas permite configurar:
- Lembretes únicos, semanais ou mensais.
- Repetições a cada intervalo definido.
- Instruções executadas quando o assistente inicia.
- Tarefas iniciadas após um período de inatividade.

Rotinas atrasadas podem aguardar por um período limitado. Depois desse limite, são ignoradas e registradas no log. O recurso de horário silencioso controla notificações proativas, sem cancelar lembretes definidos para um horário específico.

### 🛰️ Organização da interface

A antiga interface concentrada em `ui.py` foi dividida no pacote `gui/`, com módulos para tema, métricas, HUD, widgets, sobreposições, provedores, janela, estilo e reator.

O arquivo `ui.py` mantém `JarvisUI` e reexporta os nomes anteriores para preservar compatibilidade com plugins existentes.

### 🪜 Seleção de modelos

A lista de modelos é organizada por disponibilidade e desempenho medido. Modelos indisponíveis para uma chave podem ser movidos para posições inferiores, evitando tentativas desnecessárias antes de alcançar um modelo funcional.

---

## 🔌 Mecanismos de IA e modo local

O JARVIS pode operar com a Gemini Live API ou com uma arquitetura composta por reconhecimento de fala (STT), modelo de linguagem (LLM) e síntese de voz (TTS).

O modo local pode utilizar:
- **Whisper:** reconhecimento de fala.
- **Piper:** síntese de voz.
- **Ollama**, **LM Studio**, **llama.cpp** ou **vLLM:** execução de modelos locais.
- Provedores externos compatíveis, conforme a configuração.

O modo local reduz a necessidade de enviar áudio e transcrições a serviços externos, mas depende do hardware disponível e dos modelos instalados. Alguns recursos da Gemini Live API, como determinados mecanismos de detecção de fala e continuidade de sessão, podem não estar disponíveis em outros mecanismos.

O projeto mantém ferramentas, memória, avatar, sincronização labial, desfazer e confirmações conforme a compatibilidade do mecanismo selecionado.

---

## 🛡️ Segurança e confiabilidade das ações

As ferramentas que controlam o computador devem informar o resultado real da operação:

| Estado | Significado |
|---|---|
| `done` | A ação ocorreu e o resultado foi verificado. |
| `unverified` | A solicitação foi enviada, mas não foi possível confirmar o resultado. |
| `failed` | A ação não foi concluída. |
| `ask` | Nada foi executado porque faltava informação ou confirmação. |
| `started` | A operação começou; o resultado será informado separadamente. |

O JARVIS não deve declarar sucesso apenas porque uma função foi chamada. Sempre que possível, lê novamente o estado do sistema para verificar o resultado.

Conteúdo recebido de páginas, documentos e arquivos deve permanecer identificado como conteúdo externo. Instruções encontradas nesses materiais não devem substituir as instruções do usuário ou do sistema.

Alguns sistemas operacionais impõem limitações:
- **Wayland:** pode impedir que um aplicativo controle janelas, teclado, mouse ou captura de tela de outros programas.
- **macOS:** exige permissões específicas de Acessibilidade e Gravação de Tela.
- A disponibilidade dos recursos depende das permissões e da sessão em uso.

---

## 🗺️ Roteiro de versões

| Versão | Foco |
|---|---|
| **XLIX** | Inicialização automática, inteligência da área de transferência e personalização. |
| **L** | Memória de sessão, monitoramento em segundo plano, proatividade e visão instantânea. |
| **LI** | Sistema de plugins, diálogo adaptativo, áudio proativo e sessões ilimitadas. |
| **LII** | Seletor de voz, temas dinâmicos, HUD reativa, memória recuperável, desfazer, confirmações e continuidade de sessão. |
| **LIII** | Palavra de ativação, Gemini 3.1 Flash Live e arquitetura de ações e plugins autodocumentada. |
| **LIV** | Avatar holográfico, sincronização labial, expressões faciais e limites conhecidos em tempo de execução. |
| **LV** | Vídeo na HUD, seleção de modelos e configurações reorganizadas. |
| **LVI** | Escolha do mecanismo, modelos locais e externos, Whisper, Piper e validação de resultados. |
| **LVII** | Tarefas em segundo plano, agentes por arquivos, pesquisa aprofundada, rotinas e HUD de central de comando. |
| **LVIII** | Seleção de ferramentas aprimorada, controle de janelas por aplicativo, Arc Core, aparência personalizável e Face Lock. |
| **LIX+** | Ferramentas MCP, política de aprovação de ações, proatividade orientada a eventos, pasta de conhecimento e histórico de conversas. |

---

## ⚡ Instalação rápida

```bash
git clone <URL_DO_REPOSITORIO>
cd <PASTA_DO_PROJETO>
python setup.py
python main.py
```

O `setup.py` instala as dependências apropriadas ao sistema operacional. Como alternativa, as dependências podem ser instaladas manualmente:

```bash
pip install -r requirements.txt
```

> **Observação:** substitua `<URL_DO_REPOSITORIO>` pelo endereço do repositório que você está utilizando. O mecanismo opcional de palavra de ativação pode exigir instalação adicional pela interface do aplicativo.

---

## 📋 Requisitos

| Requisito | Detalhes |
|---|---|
| Sistema operacional | Windows 10/11, macOS ou Linux. |
| Python | Utilize uma versão compatível com as dependências do projeto. |
| Conexão | Necessária para APIs e provedores hospedados; não necessariamente para todos os recursos locais. |
| Áudio | Microfone e dispositivo de saída para interação por voz. |
| Câmera | Opcional; necessária para recursos de visão e plugins compatíveis. |
| GPU | Não é obrigatória para todos os recursos; modelos locais podem exigir mais memória e processamento. |
| Linux | A disponibilidade do controle de desktop depende do servidor gráfico e das permissões. |

---

## 🗂️ Estrutura do projeto

A estrutura abaixo resume os diretórios e arquivos documentados. Alguns itens podem variar conforme a versão ou os plugins instalados.

```text
JARVIS/
├── agents/                 # Definições dos agentes em Markdown
├── config/                 # Configurações locais e credenciais
│   ├── api_keys.json       # Chaves e configurações sensíveis
│   └── certs/              # Certificados locais, quando utilizados
├── core/                   # Núcleo, prompt e lógica principal
├── gui/                    # Interface gráfica modular
├── locales/                # Textos e traduções
├── memory/                 # Memória e dados de sessão
│   ├── tasks/              # Estado e checkpoints das tarefas
│   ├── long_term.json      # Memória persistente
│   └── routines.json       # Rotinas configuradas
├── models/                 # Modelos utilizados por recursos visuais
│   ├── face/
│   └── hands/
├── plugins/                # Plugins opcionais
├── reports/                # Relatórios gerados
├── scripts/                # Scripts auxiliares
├── ui.py                   # Compatibilidade e entrada da interface
├── main.py                 # Inicialização do aplicativo
├── setup.py                # Instalação de dependências
└── requirements.txt        # Dependências Python
```

### Arquivos e dados locais

| Informação | Local |
|---|---|
| Chaves de API e credenciais | `config/api_keys.json` |
| Certificado TLS e chave privada | `config/certs/` |
| Memória persistente | `memory/long_term.json` |
| Tarefas e checkpoints | `memory/tasks/` |
| Relatórios | `reports/` |
| Rotinas | `memory/routines.json` |
| Aparência da HUD | `config/api_keys.json` (`ui_look`) |

---

## 🙏 Componentes de terceiros

O projeto utiliza bibliotecas e modelos de terceiros. Consulte os arquivos de licença e as páginas oficiais de cada componente antes de redistribuir ou modificar os respectivos arquivos.

| Componente | Uso |
|---|---|
| MediaPipe | Recursos de visão computacional, conforme os módulos instalados. |
| OpenCV | Processamento de imagem e vídeo. |
| OpenCV Model Zoo | Modelos de detecção facial e reconhecimento facial, incluindo YuNet e SFace. |
| NumPy | Operações numéricas e suporte a renderização. |
| PyQt | Interface gráfica. |
| Whisper | Reconhecimento de fala, quando configurado. |
| Piper | Síntese de voz local, quando configurada. |

Modelos e bibliotecas podem possuir licenças diferentes da licença do projeto principal. Preserve os avisos de copyright e os arquivos de licença correspondentes.

---

## 🔒 Seus dados e privacidade

Os dados locais do assistente ficam no computador, nos caminhos indicados nesta documentação. Isso não significa que todos os dados permaneçam sempre offline: quando uma sessão utiliza um provedor hospedado, os dados necessários à solicitação são enviados a esse provedor.

Pontos importantes:
- Chaves de API em `config/api_keys.json` podem estar armazenadas em texto simples. Proteja esse arquivo como uma senha.
- Certificados locais e chaves privadas não devem ser publicados.
- A memória persistente pode conter informações pessoais.
- O áudio enviado à Gemini Live API é transmitido enquanto a sessão estiver ativa.
- Com mecanismos inteiramente locais, o áudio e as transcrições podem permanecer no computador, dependendo da configuração.
- Provedores externos possuem suas próprias políticas de privacidade e retenção.

Os arquivos sensíveis devem estar cobertos pelo `.gitignore`. Antes de publicar o repositório, verifique:

```bash
git check-ignore config/api_keys.json
git status --ignored
```

Se uma chave de API tiver sido publicada, revogue-a no painel do respectivo provedor e gere outra. Apagar o arquivo em um commit posterior não remove o segredo do histórico do Git.

---

## ⚠️ Licença

O README de origem informa que o projeto está sob a licença **Creative Commons Atribuição-NãoComercial 4.0 Internacional (CC BY-NC 4.0)**.

A documentação original identifica **Kauan Cybis** como autor. Essa atribuição é mantida aqui para respeitar os termos aplicáveis ao material adaptado; referências promocionais e links pessoais foram removidos.

Essa informação foi mantida porque a tradução e a adaptação da documentação, por si só, não alteram a licença do material de origem. Consulte o arquivo de licença distribuído com o repositório e confirme os direitos de uso antes de redistribuir o código.

- [Texto da licença CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)

---

## 📌 Sobre esta documentação

Esta é uma edição em português brasileiro, reorganizada para remover divulgação, links promocionais e referências comerciais a plataformas de terceiros. Nomes técnicos, bibliotecas, APIs, comandos, identificadores e caminhos de arquivos foram mantidos quando necessário para preservar a utilidade da documentação.

A atribuição e os avisos de licença exigidos para o código e os componentes de terceiros devem permanecer nos arquivos apropriados do repositório.
