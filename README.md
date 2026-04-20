# Transcrição Automática de `.mp4` com OpenAI

Projeto em Python para monitorar uma pasta, detectar novos vídeos `.mp4`, transcrever com a API de transcrição de áudio da OpenAI, gerar saídas em `.txt`, `.json` e `.docx`, e organizar os arquivos já processados.

O fluxo prioriza baixo custo e automação:

- evita retranscrição com `logs/state.json`
- suporta `dry-run`
- ignora arquivos muito pequenos
- envia `.mp4` diretamente quando possível
- usa `ffmpeg` como fallback para extrair áudio quando necessário

Segundo a documentação oficial atual da OpenAI, o endpoint `/v1/audio/transcriptions` aceita arquivos `mp4` diretamente e possui limite de upload de 25 MB. Fontes:

- https://platform.openai.com/docs/guides/speech-to-text
- https://platform.openai.com/docs/api-reference/audio/createTranscription
- https://platform.openai.com/docs/pricing/

## Estrutura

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
├── README.md
├── input_audio/
├── processed/
├── transcripts/
├── temp_audio/
└── logs/
```

## Setup inicial

### 1. Criar ambiente virtual

```bash
python -m venv venv
```

### 2. Ativar o ambiente

Windows:

```bat
venv\Scripts\activate
```

Linux/Mac:

```bash
source venv/bin/activate
```

### 3. Instalar dependências

```bash
pip install -r requirements.txt
```

### 4. Configurar variáveis de ambiente

Copie `.env.example` para `.env` e ajuste:

```env
OPENAI_API_KEY=your_api_key_here
INPUT_DIR=input_audio
PROCESSED_DIR=processed
TRANSCRIPTS_DIR=transcripts
TEMP_DIR=temp_audio
TRANSCRIPTION_MODEL=whisper-1
```

### 5. Rodar

```bash
python app.py
```

## Instalação do `ffmpeg`

O projeto usa `ffmpeg` via `subprocess` para extração de áudio quando o envio direto do `.mp4` não for ideal ou quando `FORCE_AUDIO_EXTRACTION=true`.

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

## Como funciona

1. O app monitora `input_audio/`
2. Detecta novos `.mp4`
3. Calcula hash SHA-256 do arquivo
4. Consulta `logs/state.json` para evitar retrabalho
5. Tenta enviar o `.mp4` diretamente se estiver em formato suportado e com até 25 MB
6. Se preciso, extrai áudio com `ffmpeg` para `temp_audio/`
7. Transcreve com a OpenAI
8. Gera:
   - `transcripts/<nome>.txt`
   - `transcripts/<nome>.json`
   - `transcripts/<nome>.docx`
9. Move o vídeo para `processed/`
10. Remove temporários

## Saídas geradas

### `.txt`

Texto puro da transcrição.

### `.json`

Inclui:

- transcrição completa
- idioma detectado
- segmentos quando disponíveis
- duração
- status
- custo estimado
- caminho original

### `.docx`

Inclui:

- título
- data/hora
- nome do arquivo original
- transcrição completa
- metadados de duração, idioma, status e custo estimado

## Modos de uso

### Monitoramento contínuo

```bash
python app.py
```

### Varredura única e sair

```bash
python app.py --once
```

### Processar um único arquivo manualmente

```bash
python app.py --file "/caminho/para/video.mp4"
```

### Simulação sem custo

```bash
python app.py --dry-run --once
```

## Estratégias de economia de custo

- `state.json` evita processar o mesmo conteúdo duas vezes
- `dry-run` permite validar o fluxo sem chamar a API
- o app ignora arquivos menores que `MIN_FILE_SIZE_BYTES`
- `TRANSCRIPTION_MODEL` é configurável
- o custo estimado é calculado por minuto quando a duração está disponível
- a extração para áudio mono 16 kHz com bitrate reduzido ajuda em casos futuros de compressão

## Modelos e custo estimado

Mapeamento implementado atualmente:

- `whisper-1`: US$ 0.006/min
- `gpt-4o-mini-transcribe`: US$ 0.003/min
- `gpt-4o-transcribe`: US$ 0.006/min
- `gpt-4o-transcribe-diarize`: US$ 0.006/min

Se você quiser manter foco estrito em Whisper, deixe `TRANSCRIPTION_MODEL=whisper-1`. Se quiser reduzir custo, pode trocar para `gpt-4o-mini-transcribe`, mas isso deixa de ser Whisper puro.

## Exemplo de execução

1. Coloque `video.mp4` em `input_audio/`
2. Rode:

```bash
python app.py --once
```

3. Resultado esperado:

```text
input_audio/video.mp4
processed/video.mp4
transcripts/video.txt
transcripts/video.json
transcripts/video.docx
logs/app.log
logs/state.json
```

## Observações

- Se `ffmpeg` não estiver instalado, o envio direto do `.mp4` ainda pode funcionar para arquivos suportados pela API.
- Se o arquivo ultrapassar o limite aceito pela API e `ffmpeg` não estiver disponível, a extração falhará com mensagem clara no log.
- O projeto foi mantido modular para facilitar futuras melhorias, como chunking de arquivos grandes, compressão adicional ou execução em lote.
