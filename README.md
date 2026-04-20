# Transcrição Automática de Áudio a partir de `.mp4`

Projeto em Python para monitorar uma pasta com vídeos `.mp4`, extrair ou reaproveitar o áudio, transcrever com a API de transcrição da OpenAI e gerar saídas organizadas em `.txt`, `.json` e `.docx`.

O projeto foi estruturado para uso prático em automações leves, com foco em:

- baixo custo
- prevenção de retrabalho
- organização das transcrições
- logs claros
- operação contínua em pasta monitorada
- execução manual de arquivos individuais

## Visão geral do projeto

O sistema monitora `input_audio/`, identifica novos arquivos `.mp4`, espera o arquivo estabilizar para evitar processamento durante cópia incompleta, calcula o hash SHA-256, consulta `logs/state.json` para evitar reprocessamentos, tenta enviar o `.mp4` diretamente para a API quando possível e, se necessário, extrai áudio com `ffmpeg`.

Ao final do fluxo, o sistema:

- grava a transcrição em `.txt`
- grava um payload estruturado em `.json`
- gera um documento `.docx`
- move o vídeo para `processed/`
- remove arquivos temporários criados em `temp_audio/`

## Objetivo

Fornecer uma base confiável para transcrição automática de vídeos com áudio, preparada para automação local e preparada para uma primeira release estável de produção leve.

## Arquitetura dos arquivos

```text
project/
├── app.py
├── transcriber.py
├── audio_extractor.py
├── docx_writer.py
├── file_watcher.py
├── storage.py
├── utils.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── input_audio/
├── processed/
├── transcripts/
├── temp_audio/
└── logs/
```

### Responsabilidade de cada módulo

- `app.py`: fluxo principal, CLI, varredura inicial, watcher e escrita das saídas
- `transcriber.py`: integração com a OpenAI
- `audio_extractor.py`: decisão entre envio direto e extração com `ffmpeg`
- `docx_writer.py`: geração do `.docx`
- `file_watcher.py`: observação da pasta com `watchdog`
- `storage.py`: controle de estado em `logs/state.json`
- `utils.py`: configuração, hashing, custo estimado, logs, JSON e estabilidade de arquivo

## Requisitos

- Python 3.10+
- `ffmpeg` e `ffprobe` no PATH para extração e leitura de duração
- chave válida da OpenAI em `OPENAI_API_KEY`

## Criação do ambiente virtual

### 1. Criar o ambiente

```bash
python -m venv venv
```

### 2. Ativar o ambiente

Linux / macOS:

```bash
source venv/bin/activate
```

Windows:

```bat
venv\Scripts\activate
```

## Instalação das dependências

```bash
pip install -r requirements.txt
```

## Configuração do `.env`

Copie `.env.example` para `.env` e ajuste os valores conforme seu ambiente:

```env
OPENAI_API_KEY=your_api_key_here
INPUT_DIR=input_audio
PROCESSED_DIR=processed
TRANSCRIPTS_DIR=transcripts
TEMP_DIR=temp_audio
TRANSCRIPTION_MODEL=whisper-1
MIN_FILE_SIZE_BYTES=10240
DRY_RUN=false
SCAN_ON_START=true
FORCE_AUDIO_EXTRACTION=false
AUDIO_FORMAT=mp3
AUDIO_BITRATE=64k
STABILITY_CHECK_ATTEMPTS=3
STABILITY_CHECK_INTERVAL_SECONDS=1.5
```

### Variáveis principais

- `OPENAI_API_KEY`: chave da API da OpenAI
- `INPUT_DIR`: pasta de entrada monitorada
- `PROCESSED_DIR`: destino dos vídeos concluídos
- `TRANSCRIPTS_DIR`: destino dos arquivos de saída
- `TEMP_DIR`: pasta de temporários
- `TRANSCRIPTION_MODEL`: modelo de transcrição. Ex.: `whisper-1`
- `MIN_FILE_SIZE_BYTES`: ignora arquivos muito pequenos
- `DRY_RUN`: executa o pipeline sem chamar a API
- `SCAN_ON_START`: faz varredura inicial antes de iniciar monitoramento
- `FORCE_AUDIO_EXTRACTION`: força extração com `ffmpeg`, mesmo quando o `.mp4` pode ser enviado diretamente
- `AUDIO_FORMAT`: formato temporário de áudio
- `AUDIO_BITRATE`: bitrate do áudio extraído
- `STABILITY_CHECK_ATTEMPTS`: número de leituras de estabilidade do arquivo
- `STABILITY_CHECK_INTERVAL_SECONDS`: intervalo entre leituras de estabilidade

## Instalação e configuração do `ffmpeg`

O projeto prefere `ffmpeg` via `subprocess` para extração de áudio.

### Ubuntu / Debian

```bash
sudo apt update
sudo apt install ffmpeg
```

### macOS com Homebrew

```bash
brew install ffmpeg
```

### Windows com winget

```powershell
winget install Gyan.FFmpeg
```

Depois confirme:

```bash
ffmpeg -version
ffprobe -version
```

## Como executar em modo monitoramento

Monitora continuamente `input_audio/` e também faz varredura inicial se `SCAN_ON_START=true`.

```bash
python app.py
```

## Como executar em modo manual

### Processar um único arquivo

```bash
python app.py --file "/caminho/para/video.mp4"
```

### Processar a fila atual uma única vez e sair

```bash
python app.py --once
```

### Simular sem custo

```bash
python app.py --dry-run --once
```

## Estrutura de pastas

- `input_audio/`: vídeos aguardando processamento
- `processed/`: vídeos concluídos
- `transcripts/`: saídas `.txt`, `.json` e `.docx`
- `temp_audio/`: arquivos temporários para extração
- `logs/`: logs de execução e `state.json`

## Formato dos arquivos gerados

### `.txt`

Contém apenas a transcrição em texto puro.

### `.json`

Contém um payload estruturado com:

- `status`
- `metadata`
- `source`
- `media`
- `transcription`
- `cost`

Exemplo de estrutura:

```json
{
  "status": "success",
  "metadata": {
    "created_at": "2026-04-20T16:00:00+00:00",
    "dry_run": false
  },
  "source": {
    "file_name": "video.mp4",
    "original_path": "/abs/path/input_audio/video.mp4",
    "sha256": "..."
  },
  "media": {
    "duration_seconds": 123.4,
    "source_file_size_bytes": 1048576,
    "submitted_file_size_bytes": 256000,
    "can_upload_directly": true,
    "used_audio_extraction": false
  },
  "transcription": {
    "model": "whisper-1",
    "language": "pt",
    "text": "..."
  },
  "cost": {
    "estimated_usd": 0.0123,
    "rate_usd_per_minute": 0.006
  }
}
```

### `.docx`

Inclui:

- título com nome do arquivo
- data/hora
- nome do arquivo original
- modelo usado
- duração
- idioma
- status
- custo estimado
- transcrição completa

## `state.json`

O arquivo `logs/state.json` funciona como controle de processamento.

Ele registra, por hash SHA-256:

- nome do arquivo
- caminho
- status atual
- data da última atualização
- modelo usado
- custo estimado
- duração
- caminhos dos artefatos gerados
- mensagem de erro em caso de falha

### Status possíveis

- `in_progress`
- `processed`
- `failed`

Arquivos com o mesmo conteúdo não são retranscritos quando já estão marcados como `processed`.

## Estratégia de economia de custo

- uso de hash SHA-256 para evitar retranscrição do mesmo conteúdo
- opção `DRY_RUN` para validar o pipeline sem chamar a API
- ignora arquivos abaixo de `MIN_FILE_SIZE_BYTES`
- envio direto do `.mp4` quando a API aceita o formato e o tamanho
- extração mono 16 kHz com bitrate reduzido em cenários que exigem conversão
- custo estimado salvo por arquivo com base na duração

### Tabela usada para custo estimado

- `whisper-1`: US$ 0.006/min
- `gpt-4o-mini-transcribe`: US$ 0.003/min
- `gpt-4o-transcribe`: US$ 0.006/min
- `gpt-4o-transcribe-diarize`: US$ 0.006/min

## Logs

O arquivo principal é `logs/app.log`.

Os logs registram:

- início da varredura
- detecção de novos arquivos
- skips por arquivo não suportado, muito pequeno ou já processado
- tentativa de extração de áudio
- fallback para envio direto
- geração dos artefatos
- movimentação para `processed/`
- erros de API, rede e extração

## Tratamento de erros

O projeto inclui tratamento para:

- arquivo inexistente
- extensão não suportada
- arquivo ainda sendo copiado para a pasta
- arquivo pequeno demais
- falha na extração de áudio
- ausência de `ffmpeg`
- falta de `OPENAI_API_KEY`
- falhas de rede e de API

Em caso de erro, o status é salvo em `state.json` como `failed` e o processo segue para o próximo arquivo.

## Melhorias implementadas nesta evolução

- validação de estabilidade do arquivo antes do processamento
- watcher com deduplicação de eventos e reação a `created`, `moved` e `modified`
- `state.json` mais rico para auditoria e reprocessamento controlado
- payload `.json` reorganizado em blocos semânticos
- custo estimado salvo junto com os metadados
- nomes temporários únicos em `temp_audio/`
- limpeza garantida de temporários em bloco `finally`
- logs mais claros para sucesso, erro e skip
- suporte mantido para CLI manual e varredura inicial

## Evoluções da versão 1.0

Nesta entrega, a versão 1.0 foi consolidada com:

- estrutura modular do projeto
- watcher de pasta para `.mp4`
- CLI para modo manual e execução única
- prevenção de retranscrição por hash
- verificação de arquivo estável antes da transcrição
- integração com OpenAI para transcrição
- suporte a envio direto de `.mp4`
- fallback com `ffmpeg` para extração de áudio
- geração de `.txt`, `.json` e `.docx`
- controle de estado persistente em `logs/state.json`
- limpeza automática de temporários
- documentação completa de setup e uso
- `.gitignore` preparado para evitar commit de segredos, mídias e artefatos

## Limitações atuais

- não faz chunking automático de arquivos grandes acima do limite de upload da API
- a estimativa de custo depende da duração estar disponível
- a duração depende de `ffprobe` quando não fornecida pela resposta de transcrição
- não há fila distribuída, banco de dados ou painel web
- o watcher local é adequado para produção leve, não para processamento massivo concorrente

## Próximos passos sugeridos

- implementar chunking automático para arquivos acima de 25 MB
- adicionar testes automatizados
- registrar métricas agregadas por lote
- suportar retries com backoff para falhas de rede
- gerar relatórios resumidos por pasta ou período
- incluir opção de compressão adicional antes do envio
- adicionar empacotamento com Docker

## Preparação para release

O projeto está preparado para release inicial com:

- `.env` ignorado no Git
- `venv/` ignorado
- áudios, transcrições, logs e temporários fora do versionamento
- diretórios-base mantidos com `.gitkeep`

## Exemplo de execução

```bash
source venv/bin/activate
python app.py --once
```

Exemplo manual:

```bash
source venv/bin/activate
python app.py --file "/caminho/para/video.mp4"
```
