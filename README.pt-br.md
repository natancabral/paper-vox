<div align="center">

<p align="center"><img src="assets/logo.svg" alt="PaperVox" width="600"></p>

<h1 align="center">Estude artigos científicos no seu idioma — e ouça-os</h1>

<p align="center"><b>Privado, offline, sem nuvem.</b></p>

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.10%2B-4f46e5)
![Platforms](https://img.shields.io/badge/Linux%20%C2%B7%20Windows%20%C2%B7%20macOS-informational)
![Local](https://img.shields.io/badge/runs-100%25%20local-0d9488)

[Começo rápido](#começo-rápido) · [Modelos](#modelos-usados-em-resumo) · [Como funciona](#como-funciona) · [Áudio](#áudio) · [Documentação](docs/technical.md)

[English](README.md) · **Português** · [Español](README.es.md) · [Français](README.fr.md)

</div>

---

> [!IMPORTANT]
> **Somente para estudo, e apenas para artigos científicos.** O PaperVox é uma ferramenta pessoal de apoio ao estudo. Use-o só em documentos
> que você tem **autorização** para processar: seus, de **domínio público** ou com **licença que permita** tradução e adaptação.
> O autor **não se responsabiliza** pela forma como a ferramenta é usada. Veja [Uso previsto e direitos autorais](#uso-previsto-e-direitos-autorais).

<p align="center"><img src="docs/demo.gif" alt="Original page vs. translated page, same layout" width="420"></p>

<table>
<tr><td align="center" width="50%"><img src="docs/screenshots/en.png" alt="Original (EN)"><br><sub>Original (EN)</sub></td><td align="center" width="50%"><img src="docs/screenshots/pt-br.png" alt="Traduzido (pt-BR), mesmo layout"><br><sub>Traduzido (pt-BR), mesmo layout</sub></td></tr>
<tr><td align="center" width="50%"><img src="docs/screenshots/study-pt-br.png" alt="Edição de estudo (pt-BR)"><br><sub>Edição de estudo (pt-BR)</sub></td><td align="center" width="50%"><img src="docs/screenshots/study-fr.png" alt="Edição de estudo (fr)"><br><sub>Edição de estudo (fr)</sub></td></tr>
</table>

<p align="center"><sub>Arquivos de exemplo: [docs/examples](docs/examples)</sub></p>

## Começo rápido

**macOS / Linux** (Terminal)

```bash
./install.sh --download-model     # uma vez: cria o .venv e instala tudo
cp meu-artigo.pdf pdf/            # coloque seus PDFs na pasta "pdf"
./start.sh                        # ele pergunta o que você quer e trabalha
```

**Windows** (Prompt de Comando ou PowerShell)

```bat
install.bat gpu                   REM uma vez; GPU NVIDIA (sem GPU: install.bat)
copy meu-artigo.pdf pdf\
start.bat
```

> [!TIP]
> **GPU NVIDIA no Windows:** rode `install.bat gpu`. O PyPI distribui um PyTorch só para CPU no Windows, então sem isso a tradução roda na CPU (bem mais lenta). A linha de início mostra qual está em uso: `running on cuda` ou `running on cpu`.
> No **PowerShell**, digite `.\install.bat gpu` e `.\start.bat`.

Os resultados aparecem em `output/`, com o nome `<arquivo> - <idioma> - <data e hora>`.


## O que é

O **PaperVox** transforma um artigo científico ou livro em inglês em um documento que você pode **estudar no seu idioma** — e **ouvir**. Ele traduz o PDF mantendo o layout (imagens, colunas, tabelas, links e o tamanho da fonte), cria edições de estudo com o original e a tradução lado a lado, escreve resumos por capítulo e lê tudo em voz alta, capítulo por capítulo, com vozes que rodam no seu próprio computador.

Use para estudar, preparar aulas, ler um artigo no ônibus — sempre que quiser entender um texto em outro idioma **sem enviá-lo a um serviço online**.

> **Sobre a tradução:** o modelo padrão é um tradutor neural local que trabalha frase a frase. É muito bom para estudo, mas não é uma tradução juramentada: para textos com muito jargão, tente `--backend ollama` ou `--backend claude`, e sempre revise o resultado.

## Recursos

- **PDF traduzido, mesmo layout** — mesmas imagens, posições, cores e **o mesmo tamanho de fonte**; só as palavras mudam. Links, marcadores, tabelas, índice e metadados acompanham.
- **Edição de estudo** — cada parágrafo original seguido da sua tradução (`[pt-br] …`, `#333333`); a capa fica intacta.
- **Markdown** — um `.md` limpo com títulos, listas, código, imagens e links.
- **E-book** — um **EPUB** (padrão aberto, lido pela maioria dos leitores de e-book e aplicativos), com índice e imagens.
- **Resumos por capítulo** — uma visão geral e um resumo de cada capítulo, com Ollama ou Claude.
- **Áudio** — um **MP3 por capítulo**, lendo a tradução, o original ou os dois, com vozes locais (Piper ou Kokoro).
- **OCR para PDFs escaneados** — páginas que são só imagem são lidas com OCR; se as primeiras páginas parecerem um escaneamento, ele avisa (`--ocr` / `--no-ocr`).
- **Quatro idiomas** — Português (pt-br), Português (pt-pt), Español (global), Français.
- **100% local** — nada sai do seu computador (o Claude é opcional).
- **Um menu que pergunta** — idioma, saída, áudio e páginas; `-y` pula as perguntas.
- **Linux, macOS e Windows** — um script para cada, fontes incluídas.
- **Continua de onde parou** — as traduções ficam em cache por arquivo, idioma e modelo.

## Modelos usados, em resumo

Todos os modelos rodam **na sua máquina**. Os tamanhos são downloads feitos uma única vez.

| Tarefa | Modelo | Como funciona, em palavras simples | Tamanho |
|---|---|---|---|
| **Tradução** | **OPUS-MT** (Marian), [`opus-mt-tc-big-en-pt` / `-es` / `-fr`](https://huggingface.co/Helsinki-NLP) | Uma rede neural treinada com milhões de frases traduzidas por humanos. Lê uma frase em inglês e a escreve no seu idioma, testando 4 versões candidatas e ficando com a melhor. | ~465 MB por idioma |
| **Mais contexto** (opcional) | Um modelo de chat: **Ollama** (padrão `qwen2.5:7b`) ou **Claude** | Um grande modelo de linguagem que lê a página inteira e o início do artigo, então os termos ficam consistentes. | ~4,7 GB / nuvem |
| **OCR** (escaneados) | **RapidOCR** com **PaddleOCR PP-OCRv6** (detector + leitor + corretor de rotação), ONNX | Duas redes pequenas: a primeira encontra onde está cada linha de texto na imagem da página; a segunda lê cada linha em letras. Linhas duvidosas são lidas de novo, ampliadas. | ~32 MB, dentro do pacote pip |
| **Resumos** | O mesmo modelo de chat (Ollama / Claude) | Lê cada capítulo e escreve os pontos principais; depois escreve uma visão geral a partir de todos os resumos. | – |
| **Voz: Piper** | Vozes VITS: `en_US-lessac`, `pt_BR-faber`, `pt_PT-tugão`, `es_ES-davefx`, `fr_FR-siwis` | Transforma o texto em sons (fonemas) e uma pequena voz neural os fala. Rápido, roda bem na CPU. | ~63 MB por voz |
| **Voz: Kokoro** | **Kokoro-82M** (int8, ONNX) | A mesma ideia com uma rede maior e mais expressiva (82 milhões de parâmetros): ritmo e entonação mais naturais. | ~120 MB |
| **Layout da página** | *nenhum modelo de IA* | Regras e medições com o PyMuPDF: mede o texto com a fonte real, empurra o conteúdo para baixo e nunca escreve sobre uma imagem. | – |

## Como funciona

```mermaid
flowchart LR
  A[Your PDF] --> B{Text layer?}
  B -- yes --> C[Read blocks<br/>PyMuPDF]
  B -- no, a scan --> O[OCR<br/>PaddleOCR models]
  O --> C
  C --> D[Translate<br/>OPUS-MT, local]
  D --> E[PDF, same layout]
  D --> F[Study edition<br/>Markdown]
  D --> G[Audio, MP3 per chapter<br/>Piper / Kokoro]
  C --> H[Chapter summaries<br/>chat model]
```

O caminho detalhado, com as bibliotecas de cada etapa, está em [Por dentro](#por-dentro--um-mini-artigo).

## O menu

O `start` pergunta, antes de fazer qualquer coisa: o(s) **idioma(s)**, **o que gerar** (tradução, tradução com fonte menor,
edição de estudo, resumo, áudio), o **formato de saída** (**PDF, Markdown ou EPUB**, para qualquer um deles, exceto o áudio), se deve ler páginas escaneadas com **OCR**
e as **páginas**. O áudio é uma etapa separada: escolha **Áudio** no menu (ele reaproveita a tradução salva). O que você passar na linha de comando não é perguntado de novo; `-y` pula todas as perguntas.

<p align="center"><img src="docs/screenshots/terminal.png" alt="O terminal pergunta o que você quer e depois trabalha" width="760"><br><sub>O terminal pergunta o que você quer e depois trabalha</sub></p>

```bash
./start.sh -y -t pt-br,fr --pages=1-5          # dois idiomas, páginas 1-5, sem perguntas
./start.sh --learn-language                     # edição de estudo: original + tradução
./start.sh --md                                 # Markdown em vez de PDF
./start.sh --ebook                             # e-book EPUB
./start.sh --summary --backend ollama           # resumos por capítulo (precisa de um modelo de chat)
./start.sh --audio kokoro --audio-source both   # MP3 por capítulo: original e depois a tradução
./start.sh --audio piper --audio-only -y -t es  # só o áudio
./start.sh --ocr                                # lê páginas que são só imagem (escaneadas)
./start.sh --no-ocr                             # ignora o aviso "isto parece um escaneamento"
```

No Windows use `start.bat` no lugar de `./start.sh`.

**PDFs escaneados.** Se as três primeiras páginas forem só imagem (sem camada de texto), o PaperVox avisa antes de fazer qualquer coisa e pergunta se deve rodar o **OCR**. Em scripts (`-y`) ele para com uma mensagem clara até você passar `--ocr` (ler) ou `--no-ocr` (ignorar o aviso e continuar). Num livro normal, uma capa solta em imagem é deixada como está.


## Áudio

| Motor | Tamanho | Observações |
|---|---|---|
| **Piper** | ~63 MB por voz | Rápido, roda bem na CPU. Vozes: en, pt-br, pt-pt, es, fr |
| **Kokoro** | ~120 MB | Mais natural. Vozes: en, pt-br, es, fr (pt-pt usa a voz brasileira) |

As vozes são baixadas uma vez para `~/.cache/pdf-translate/audio`. Os capítulos vêm dos marcadores do PDF; capa, créditos, código,
fórmulas, URLs e citações como `[12]` não são lidos. Não precisa de `ffmpeg`.


## Por dentro — um mini artigo

<p align="center"><img src="docs/pipeline.svg" width="900" alt="O caminho de um documento no PaperVox"></p>

Um artigo científico é duas coisas ao mesmo tempo: **palavras** e um **desenho**. Traduzir as palavras hoje é a parte fácil; o difícil é
devolver as palavras novas sem estragar o desenho: figuras, colunas, tabelas, links. Por isso o PaperVox trata o PDF como um layout a
preservar e um texto a entender, e trabalha em cinco etapas.

**1 · Ler e entender.** O *PyMuPDF* devolve cada bloco de texto com posição, fonte, tamanho e cor. Muitos PDFs (livros convertidos, por
exemplo) guardam cada linha como um bloco próprio, então linhas consecutivas são reunidas em parágrafos; linhas de tabela são separadas
em um bloco por célula; marcadores de lista (bolinhas desenhadas, não texto) são detectados e ligados ao seu item; links e sublinhados
são registrados. Páginas que são só uma imagem (escaneadas) são lidas antes com OCR: um modelo de detecção encontra cada linha de texto, um modelo de reconhecimento a lê, e as linhas viram os mesmos blocos de uma camada de texto real.

**2 · Traduzir.** Cada parágrafo é dividido em frases e traduzido pelo modelo local **OPUS-MT** do idioma escolhido (um Transformer
Marian rodando com PyTorch em CUDA, Apple MPS ou CPU). O idioma decide o modelo (en→pt, en→es, en→fr) e, no português, um token de
destino que separa Brasil (`>>pob<<`) de Portugal (`>>por<<`). URLs, e-mails e código nunca chegam ao tradutor. Opcionalmente, um modelo
de chat (Ollama ou Claude) traduz a página inteira usando o início do artigo como contexto. Os resultados ficam em cache por arquivo,
idioma e modelo, então uma execução interrompida continua de onde parou.

**3 · Devolver ao PDF.** O texto antigo é apagado com *redaction* configurada para não tocar em imagens nem em gráficos vetoriais. Um
pequeno motor de layout mede quantas linhas cada tradução precisa, com as métricas reais da fonte (as fontes Liberation incluídas), e a
escreve no tamanho original; se o texto cresce, os blocos de baixo são empurrados, nunca por cima de uma imagem ou de uma linha. Os
marcadores são redesenhados ao lado do item, os links são recriados sobre as palavras traduzidas, e o título, os marcadores do PDF e os
metadados também são traduzidos.

**4 · Edição de estudo e Markdown.** Os mesmos elementos viram um documento Markdown: títulos detectados pelo tamanho da fonte, listas,
código, imagens exportadas em PNG e links como `[texto](url)`. Na edição de estudo, cada parágrafo original é seguido da sua tradução
(`[pt-br] …`, `#333333`) e o resultado vira um PDF corrido com o *Story* do PyMuPDF (HTML para PDF). A capa é copiada intacta do
original, com uma faixa preta no topo.

**5 · Resumos e áudio.** Os resumos leem o texto **original** com um modelo de chat: os capítulos vêm dos marcadores do PDF, cada
capítulo é resumido (os longos em blocos, depois reunidos, um map-reduce) e uma visão geral é escrita a partir dos resumos dos capítulos.
O áudio divide cada capítulo em frases curtas, fala com **Piper** ou **Kokoro** (uma voz por idioma; no modo "ambos" a voz em inglês lê
o original e a voz do idioma de destino lê a tradução), nivela o volume e codifica um MP3 de 64 kbps por capítulo, com tags.

### O caminho, função por função

| Função | Caminho | Modelos | Principais bibliotecas | Saída |
|---|---|---|---|---|
| PDF escaneado | OCR (detectar linhas → ler → reler as duvidosas) → blocos → o mesmo caminho; os pixels antigos são pintados com a cor do papel | PaddleOCR PP-OCRv6 | rapidocr, onnxruntime, opencv | igual à função escolhida |
| PDF traduzido | ler → juntar linhas → traduzir → apagar texto antigo → layout → refazer links | OPUS-MT | PyMuPDF, transformers, PyTorch | PDF |
| Escolha do idioma | o menu ou `-t` escolhe o modelo, o token da variante do português e a voz | OPUS-MT en→pt / es / fr | transformers | – |
| Edição de estudo | ler → traduzir → original + tradução → HTML → *Story* → PDF (capa copiada) | OPUS-MT | PyMuPDF, transformers | PDF ou `.md` |
| Markdown | ler → traduzir → títulos, listas, imagens → `.md` | OPUS-MT | PyMuPDF | `.md` |
| Resumo | ler (original) → capítulos → modelo de chat por capítulo → visão geral | modelo de chat do Ollama ou Claude | `urllib` (Ollama), `anthropic` | PDF ou `.md` |
| Áudio | ler → (traduzir) → capítulos → frases → voz → volume → MP3 | Piper ou Kokoro (+ OPUS-MT) | piper-tts, kokoro-onnx, onnxruntime, numpy, lameenc, mutagen | um MP3 por capítulo |


### Bibliotecas Python

| Biblioteca | O que faz aqui |
|---|---|
| `pymupdf` | lê e reescreve PDFs: blocos de texto, fontes, links, desenhos, redaction, escrita de texto, *Story* (HTML → PDF), cópia de páginas |
| `torch`, `transformers` | executam os modelos de tradução Marian |
| `sentencepiece`, `sacremoses` | tokenização dos modelos Marian |
| `anthropic` | backend do Claude (opcional) |
| `piper-tts`, `onnxruntime` | vozes Piper |
| `kokoro-onnx` (+ `espeakng-loader`, `phonemizer-fork`) | vozes Kokoro |
| `rapidocr`, `opencv-python-headless` | OCR de páginas escaneadas (modelos PaddleOCR via ONNX) |
| `numpy` | vetores de áudio: reamostragem e volume |
| `lameenc`, `mutagen` | codificação MP3 e tags ID3 |
| `tqdm` | barras de progresso |
| biblioteca padrão | `urllib` (Ollama e downloads), `difflib` (ligar links às palavras), `json`/`hashlib` (cache), `re` |

Nada pesado fica na pasta do projeto: modelos e vozes são baixados uma vez, só para o que você usar.


## Suporte por plataforma

| | Linux | macOS | Windows 10/11 |
|---|---|---|---|
| Situação | desenvolvido e testado (Ubuntu) | deve funcionar, **ainda não testado** | deve funcionar, **ainda não testado** |
| Scripts | `install.sh`, `start.sh` | os mesmos | `install.bat`, `start.bat` |
| Aceleração | GPU NVIDIA (CUDA) ou CPU | GPU Apple Silicon (MPS) ou CPU | GPU NVIDIA (`install.bat gpu`) ou CPU |
| Fontes | incluídas (Liberation) | incluídas | incluídas |

- Precisa de **Python 3.10 – 3.13** (3.12 é a escolha mais segura para o PyTorch).
- As fontes, o tratamento de UTF-8 e os motores de voz são multiplataforma por projeto (sem `ffmpeg`, sem pacotes do sistema).
- No Windows, o pacote padrão do PyTorch no PyPI é só para CPU: use `install.bat gpu` para uma placa NVIDIA (só `install.bat` também detecta a placa pelo `nvidia-smi`). Com um driver NVIDIA antigo, rode antes `set PAPERVOX_TORCH_INDEX=https://download.pytorch.org/whl/cu126`. Para conferir: `.venv\Scripts\python.exe -c "import torch; print(torch.cuda.is_available())"` deve mostrar `True`.
- Se algo falhar no macOS ou no Windows, abra uma issue com o texto do erro.


## Bom saber

- PDFs escaneados (só imagens) são lidos com `--ocr`. O OCR é muito bom em texto impresso limpo; fotos de páginas, manuscritos e muito ruído são mais difíceis, então confira essas páginas.
- O português é ~15% mais longo que o inglês: por padrão o tamanho da fonte nunca muda e o texto seguinte é empurrado para baixo;
  `--page-adapt` diminui a fonte em vez disso.
- O tradutor local trabalha frase a frase e pode escolher o sentido errado de uma palavra. Para textos com muito jargão, tente
  `--backend ollama` ou `--backend claude`. Sempre revise: é uma ajuda de estudo, não uma tradução juramentada.


## IA neste projeto

- **IA dentro do PaperVox:** redes neurais fazem o trabalho pesado, todas rodando no seu computador: OPUS-MT (tradução), Piper e Kokoro (vozes), RapidOCR (escaneados) e, opcionalmente, um modelo de chat do Ollama ou o Claude para tradução com contexto e resumos. Detalhes em [Modelos usados](#modelos-usados-em-resumo).
- **Desenvolvimento assistido por IA:** este projeto foi escrito com a ajuda de assistentes de código com IA (Claude, da Anthropic), com o código revisado e testado pelo autor.
- **Limites:** traduções e resumos feitos por IA podem conter erros. Use o resultado como apoio ao estudo e confira os trechos importantes no original.

## Uso previsto e direitos autorais

O PaperVox é destinado **apenas ao estudo pessoal de artigos científicos**: ler, entender e ouvir textos.

- **Permitido** somente com **autorização** de quem detém os direitos, para obras em **domínio público** ou com **licença que permita**
  tradução e adaptação (por exemplo Creative Commons BY ou BY-NC, respeitando as condições; a BY-ND não permite compartilhar adaptações).
  Acesso gratuito na internet não significa que a obra possa ser traduzida ou compartilhada livremente.
- Não publique, compartilhe, distribua nem venda os PDFs, arquivos Markdown, e-books (EPUB), resumos ou áudios gerados de obras que você não tem direito de usar.
- Não é destinado a livros nem a outros tipos de obras.
- **O autor não se responsabiliza pela forma como a ferramenta é usada.** O autor não hospeda, não fornece e não incentiva o uso de conteúdo
  protegido. Cada usuário responde pelo seu uso e pelas leis do seu país.
- Estes são os termos de uso da ferramenta definidos pelo autor, além da licença MIT do código. O software é fornecido "como está", sem
  garantia de qualquer tipo.

## Privacidade

Tradução, resumos e áudio rodam **localmente**, a menos que você escolha o Claude. O `.gitignore` exclui todo `*.pdf` e `*.mp3`, então
seus documentos nunca são versionados.

## Licença

The MIT License. Veja [LICENSE](LICENSE).

Programas e modelos de terceiros mantêm suas próprias licenças (por exemplo, o PyMuPDF é AGPL-3.0, o Piper é GPL-3.0, o Kokoro é
Apache-2.0, os modelos OPUS-MT são CC-BY-4.0 e as fontes Liberation incluídas são SIL OFL). Confira-as antes de redistribuir este projeto
junto com as dependências.

Lista completa com versões e links: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Autor

<table>
  <tr>
    <td>
      <img src="https://github.com/natancabral.png?s=100" width="100"/>
    </td>
    <td>
      Natan Cabral<br />
      <a href="mailto:natancabral@hotmail.com">natancabral@hotmail.com</a><br />
      <a href="https://github.com/natancabral/">https://github.com/natancabral/</a>
    </td>
  </tr>
</table>

> **Aviso:** este é um projeto independente, **sem vínculo com** os autores dos modelos e bibliotecas que usa (Helsinki-NLP, Piper, Kokoro, PyMuPDF, Ollama, Anthropic). Cada um tem a sua própria licença.
