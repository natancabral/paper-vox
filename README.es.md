<div align="center">

<p align="center"><img src="assets/logo.svg" alt="PaperVox" width="600"></p>

<h1 align="center">Estudia artículos científicos en tu idioma — y escúchalos</h1>

<p align="center"><b>Privado, sin conexión, sin nube.</b></p>

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.10%2B-4f46e5)
![Platforms](https://img.shields.io/badge/Linux%20%C2%B7%20Windows%20%C2%B7%20macOS-informational)
![Local](https://img.shields.io/badge/runs-100%25%20local-0d9488)

[Inicio rápido](#inicio-rápido) · [Modelos](#modelos-usados-de-un-vistazo) · [Cómo funciona](#cómo-funciona) · [Audio](#audio) · [Documentación](docs/technical.md)

[English](README.md) · [Português](README.pt-br.md) · **Español** · [Français](README.fr.md)

</div>

---

> [!IMPORTANT]
> **Solo para estudio, y únicamente para artículos científicos.** PaperVox es una herramienta personal de apoyo al estudio. Úsalo solo con
> documentos que tengas **permiso** para procesar: propios, de **dominio público** o con una **licencia que permita** traducción y adaptación.
> El autor **no se responsabiliza** de cómo se use la herramienta. Consulta [Uso previsto y derechos de autor](#uso-previsto-y-derechos-de-autor).

<p align="center"><img src="docs/demo.gif" alt="Original page vs. translated page, same layout" width="420"></p>

<table>
<tr><td align="center" width="50%"><img src="docs/screenshots/en.png" alt="Original (EN)"><br><sub>Original (EN)</sub></td><td align="center" width="50%"><img src="docs/screenshots/pt-br.png" alt="Traducido (pt-BR), mismo diseño"><br><sub>Traducido (pt-BR), mismo diseño</sub></td></tr>
<tr><td align="center" width="50%"><img src="docs/screenshots/study-pt-br.png" alt="Edición de estudio (pt-BR)"><br><sub>Edición de estudio (pt-BR)</sub></td><td align="center" width="50%"><img src="docs/screenshots/study-fr.png" alt="Edición de estudio (fr)"><br><sub>Edición de estudio (fr)</sub></td></tr>
</table>

<p align="center"><sub>Archivos de ejemplo: [docs/examples](docs/examples)</sub></p>

## Inicio rápido

**macOS / Linux** (Terminal)

```bash
./install.sh --download-model     # una vez: crea el .venv e instala todo
cp mi-articulo.pdf pdf/           # pon tus PDF en la carpeta "pdf"
./start.sh                        # te pregunta qué quieres y trabaja
```

**Windows** (Símbolo del sistema o PowerShell)

```bat
install.bat gpu                   REM una vez; GPU NVIDIA (sin GPU: install.bat)
copy mi-articulo.pdf pdf\
start.bat
```

> [!TIP]
> **GPU NVIDIA en Windows:** ejecuta `install.bat gpu`. PyPI distribuye un PyTorch solo para CPU en Windows, así que sin esto la traducción corre en la CPU (mucho más lenta). La línea de inicio muestra cuál se usa: `running on cuda` o `running on cpu`.
> En **PowerShell**, escribe `.\install.bat gpu` y `.\start.bat`.

Los resultados aparecen en `output/`, con el nombre `<archivo> - <idioma> - <fecha y hora>`.


## Qué es

**PaperVox** convierte un artículo científico o un libro en inglés en un documento que puedes **estudiar en tu idioma** — y **escuchar**. Traduce el PDF manteniendo el diseño (imágenes, columnas, tablas, enlaces y el tamaño de letra), crea ediciones de estudio con el original y la traducción juntos, escribe resúmenes por capítulo y lo lee todo en voz alta, capítulo a capítulo, con voces que se ejecutan en tu propio ordenador.

Úsalo para estudiar, preparar clases, leer un artículo en el autobús — siempre que quieras entender un texto en otro idioma **sin enviarlo a un servicio en línea**.

> **Sobre la traducción:** el modelo por defecto es un traductor neuronal local que trabaja frase por frase. Es muy bueno para estudiar, pero no es una traducción jurada: para textos con mucha jerga prueba `--backend ollama` o `--backend claude`, y revisa siempre el resultado.

## Características

- **PDF traducido, mismo diseño** — mismas imágenes, posiciones, colores y **el mismo tamaño de letra**; solo cambian las palabras. Enlaces, viñetas, tablas, marcadores y metadatos vienen incluidos.
- **Edición de estudio** — cada párrafo original seguido de su traducción (`[pt-br] …`, `#333333`); la portada queda intacta.
- **Markdown** — un `.md` limpio con títulos, listas, código, imágenes y enlaces.
- **E-book** — un **EPUB** (estándar abierto, leído por la mayoría de lectores de e-books y aplicaciones), con índice e imágenes.
- **Resúmenes por capítulo** — una visión general y un resumen de cada capítulo, con Ollama o Claude.
- **Audio** — un **MP3 por capítulo**, que lee la traducción, el original o ambos, con voces locales (Piper o Kokoro).
- **OCR para PDF escaneados** — las páginas que son solo imagen se leen con OCR; si las primeras páginas parecen un escaneo, te avisa (`--ocr` / `--no-ocr`).
- **Cuatro idiomas** — Português (pt-br), Português (pt-pt), Español (global), Français.
- **100 % local** — nada sale de tu ordenador (Claude es opcional).
- **Un menú que pregunta** — idioma, salida, audio y páginas; `-y` omite las preguntas.
- **Linux, macOS y Windows** — un script para cada uno, fuentes incluidas.
- **Continúa donde se quedó** — las traducciones se guardan en caché por archivo, idioma y modelo.

## Modelos usados, de un vistazo

Todos los modelos se ejecutan **en tu máquina**. Los tamaños son descargas que se hacen una sola vez.

| Tarea | Modelo | Cómo funciona, en palabras sencillas | Tamaño |
|---|---|---|---|
| **Traducción** | **OPUS-MT** (Marian), [`opus-mt-tc-big-en-pt` / `-es` / `-fr`](https://huggingface.co/Helsinki-NLP) | Una red neuronal entrenada con millones de frases traducidas por personas. Lee una frase en inglés y la escribe en tu idioma, probando 4 versiones candidatas y quedándose con la mejor. | ~465 MB por idioma |
| **Más contexto** (opcional) | Un modelo de chat: **Ollama** (por defecto `qwen2.5:7b`) o **Claude** | Un gran modelo de lenguaje que lee la página entera y el inicio del artículo, así los términos se mantienen coherentes. | ~4,7 GB / nube |
| **OCR** (escaneos) | **RapidOCR** con **PaddleOCR PP-OCRv6** (detector + lector + corrector de giro), ONNX | Dos redes pequeñas: la primera encuentra dónde está cada línea de texto en la imagen de la página; la segunda lee cada línea en letras. Las líneas dudosas se vuelven a leer, ampliadas. | ~32 MB, dentro del paquete pip |
| **Resúmenes** | El mismo modelo de chat (Ollama / Claude) | Lee cada capítulo y escribe sus puntos clave; luego escribe una visión general a partir de todos los resúmenes. | – |
| **Voz: Piper** | Voces VITS: `en_US-lessac`, `pt_BR-faber`, `pt_PT-tugão`, `es_ES-davefx`, `fr_FR-siwis` | Convierte el texto en sonidos (fonemas) y una pequeña voz neuronal los pronuncia. Rápido, funciona bien en la CPU. | ~63 MB por voz |
| **Voz: Kokoro** | **Kokoro-82M** (int8, ONNX) | La misma idea con una red más grande y expresiva (82 millones de parámetros): ritmo y entonación más naturales. | ~120 MB |
| **Diseño de página** | *ningún modelo de IA* | Reglas y mediciones con PyMuPDF: mide el texto con la fuente real, empuja el contenido hacia abajo y nunca escribe sobre una imagen. | – |

## Cómo funciona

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

El camino detallado, con las bibliotecas de cada paso, está en [Por dentro](#por-dentro--un-mini-artículo).

## El menú

`start` pregunta, antes de hacer nada: el/los **idioma(s)**, **qué generar** (traducción, traducción con letra más pequeña,
edición de estudio, resumen, audio), el **formato de salida** (**PDF, Markdown o EPUB**, para cualquiera salvo el audio), si debe leer páginas escaneadas con **OCR**
y las **páginas**. El audio es un paso aparte: elige **Audio** en el menú (reutiliza la traducción guardada). Lo que indiques en la línea de comandos no se vuelve a preguntar; `-y` omite todas las preguntas.

<p align="center"><img src="docs/screenshots/terminal.png" alt="La terminal pregunta qué quieres y luego trabaja" width="760"><br><sub>La terminal pregunta qué quieres y luego trabaja</sub></p>

```bash
./start.sh -y -t pt-br,fr --pages=1-5          # dos idiomas, páginas 1-5, sin preguntas
./start.sh --learn-language                     # edición de estudio: original + traducción
./start.sh --md                                 # Markdown en lugar de PDF
./start.sh --ebook                             # e-book EPUB
./start.sh --summary --backend ollama           # resúmenes por capítulo (necesita un modelo de chat)
./start.sh --audio kokoro --audio-source both   # MP3 por capítulo: original y luego la traducción
./start.sh --audio piper --audio-only -y -t es  # solo el audio
./start.sh --ocr                                # lee páginas que son solo imagen (escaneos)
./start.sh --no-ocr                             # ignora el aviso «esto parece un escaneo"
```

En Windows usa `start.bat` en lugar de `./start.sh`.

**PDF escaneados.** Si las tres primeras páginas son solo imagen (sin capa de texto), PaperVox te avisa antes de hacer nada y pregunta si debe ejecutar el **OCR**. En scripts (`-y`) se detiene con un mensaje claro hasta que indiques `--ocr` (leerlas) o `--no-ocr` (ignorar el aviso y continuar). En un libro normal, una portada suelta en imagen se deja como está.


## Audio

| Motor | Tamaño | Notas |
|---|---|---|
| **Piper** | ~63 MB por voz | Rápido, funciona bien en la CPU. Voces: en, pt-br, pt-pt, es, fr |
| **Kokoro** | ~120 MB | Más natural. Voces: en, pt-br, es, fr (pt-pt usa la voz brasileña) |

Las voces se descargan una vez en `~/.cache/pdf-translate/audio`. Los capítulos salen de los marcadores del PDF; la portada, los
créditos, el código, las fórmulas, las URL y las citas como `[12]` no se leen. No hace falta `ffmpeg`.


## Por dentro — un mini artículo

<p align="center"><img src="docs/pipeline.svg" width="900" alt="El camino de un documento en PaperVox"></p>

Un artículo científico es dos cosas a la vez: **palabras** y un **dibujo**. Traducir las palabras hoy es la parte fácil; lo difícil es
devolver las palabras nuevas sin estropear el dibujo: figuras, columnas, tablas, enlaces. Por eso PaperVox trata el PDF como un diseño
que hay que conservar y un texto que hay que entender, y trabaja en cinco pasos.

**1 · Leer y entender.** *PyMuPDF* devuelve cada bloque de texto con su posición, fuente, tamaño y color. Muchos PDF (libros convertidos,
por ejemplo) guardan cada línea como un bloque propio, así que las líneas consecutivas se reúnen en párrafos; las filas de las tablas se
separan en un bloque por celda; las viñetas de las listas (puntos dibujados, no texto) se detectan y se asocian a su elemento; los
enlaces y sus subrayados quedan registrados. Las páginas que son solo una imagen (escaneos) se leen antes con OCR: un modelo de detección encuentra cada línea de texto, un modelo de reconocimiento la lee, y las líneas pasan a ser los mismos bloques de una capa de texto real.

**2 · Traducir.** Cada párrafo se divide en frases y lo traduce el modelo local **OPUS-MT** del idioma elegido (un Transformer Marian
ejecutado con PyTorch en CUDA, Apple MPS o CPU). El idioma decide el modelo (en→pt, en→es, en→fr) y, en portugués, un token de destino
que distingue Brasil (`>>pob<<`) de Portugal (`>>por<<`). Las URL, los correos y el código nunca llegan al traductor. Opcionalmente, un
modelo de chat (Ollama o Claude) traduce la página entera usando el inicio del artículo como contexto. Los resultados se guardan en caché
por archivo, idioma y modelo, así que una ejecución interrumpida continúa donde se quedó.

**3 · Devolverlo al PDF.** El texto antiguo se borra con una *redaction* configurada para no tocar imágenes ni gráficos vectoriales. Un
pequeño motor de diseño mide cuántas líneas necesita cada traducción con las métricas reales de la fuente (las fuentes Liberation
incluidas) y la escribe con el tamaño original; si el texto crece, los bloques de abajo se empujan hacia abajo, nunca sobre una imagen o
una línea. Las viñetas se redibujan junto a su elemento, los enlaces se recrean sobre las palabras traducidas, y el título, los marcadores
del PDF y los metadatos también se traducen.

**4 · Edición de estudio y Markdown.** Los mismos elementos se convierten en un documento Markdown: títulos detectados por el tamaño de
la fuente, listas, código, imágenes exportadas como PNG y enlaces como `[texto](url)`. En la edición de estudio, cada párrafo original va
seguido de su traducción (`[pt-br] …`, `#333333`) y el resultado se convierte en un PDF continuo con *Story* de PyMuPDF (HTML a PDF). La
portada se copia intacta del original, con una franja negra arriba.

**5 · Resúmenes y audio.** Los resúmenes leen el texto **original** con un modelo de chat: los capítulos salen de los marcadores del PDF,
cada capítulo se resume (los largos por partes, luego unidas, un map-reduce) y se escribe una visión general a partir de los resúmenes de
los capítulos. El audio divide cada capítulo en frases cortas, las lee con **Piper** o **Kokoro** (una voz por idioma; en el modo «ambos»
la voz en inglés lee el original y la voz del idioma de destino la traducción), iguala el volumen y codifica un MP3 de 64 kbps por
capítulo, con etiquetas.

### El camino, función por función

| Función | Camino | Modelos | Bibliotecas principales | Salida |
|---|---|---|---|---|
| PDF escaneado | OCR (detectar líneas → leer → releer las dudosas) → bloques → el mismo camino; los píxeles antiguos se pintan con el color del papel | PaddleOCR PP-OCRv6 | rapidocr, onnxruntime, opencv | igual que la función elegida |
| PDF traducido | leer → unir líneas → traducir → borrar texto antiguo → diseño → rehacer enlaces | OPUS-MT | PyMuPDF, transformers, PyTorch | PDF |
| Elección de idioma | el menú o `-t` elige el modelo, el token de la variante del portugués y la voz | OPUS-MT en→pt / es / fr | transformers | – |
| Edición de estudio | leer → traducir → original + traducción → HTML → *Story* → PDF (portada copiada) | OPUS-MT | PyMuPDF, transformers | PDF o `.md` |
| Markdown | leer → traducir → títulos, listas, imágenes → `.md` | OPUS-MT | PyMuPDF | `.md` |
| Resumen | leer (original) → capítulos → modelo de chat por capítulo → visión general | modelo de chat de Ollama o Claude | `urllib` (Ollama), `anthropic` | PDF o `.md` |
| Audio | leer → (traducir) → capítulos → frases → voz → volumen → MP3 | Piper o Kokoro (+ OPUS-MT) | piper-tts, kokoro-onnx, onnxruntime, numpy, lameenc, mutagen | un MP3 por capítulo |


### Bibliotecas de Python

| Biblioteca | Qué hace aquí |
|---|---|
| `pymupdf` | lee y reescribe PDF: bloques de texto, fuentes, enlaces, dibujos, redaction, escritura de texto, *Story* (HTML → PDF), copia de páginas |
| `torch`, `transformers` | ejecutan los modelos de traducción Marian |
| `sentencepiece`, `sacremoses` | tokenización de los modelos Marian |
| `anthropic` | backend de Claude (opcional) |
| `piper-tts`, `onnxruntime` | voces Piper |
| `kokoro-onnx` (+ `espeakng-loader`, `phonemizer-fork`) | voces Kokoro |
| `rapidocr`, `opencv-python-headless` | OCR de páginas escaneadas (modelos PaddleOCR mediante ONNX) |
| `numpy` | vectores de audio: remuestreo y volumen |
| `lameenc`, `mutagen` | codificación MP3 y etiquetas ID3 |
| `tqdm` | barras de progreso |
| biblioteca estándar | `urllib` (Ollama y descargas), `difflib` (asociar enlaces a palabras), `json`/`hashlib` (caché), `re` |

Nada pesado queda en la carpeta del proyecto: los modelos y las voces se descargan una vez, solo los que uses.


## Compatibilidad por plataforma

| | Linux | macOS | Windows 10/11 |
|---|---|---|---|
| Estado | desarrollado y probado (Ubuntu) | debería funcionar, **aún sin probar** | debería funcionar, **aún sin probar** |
| Scripts | `install.sh`, `start.sh` | los mismos | `install.bat`, `start.bat` |
| Aceleración | GPU NVIDIA (CUDA) o CPU | GPU Apple Silicon (MPS) o CPU | GPU NVIDIA (`install.bat gpu`) o CPU |
| Fuentes | incluidas (Liberation) | incluidas | incluidas |

- Requiere **Python 3.10 – 3.13** (3.12 es la opción más segura para PyTorch).
- Las fuentes, el manejo de UTF-8 y los motores de voz son multiplataforma por diseño (sin `ffmpeg`, sin paquetes del sistema).
- En Windows, el paquete de PyTorch por defecto en PyPI es solo para CPU: usa `install.bat gpu` para una tarjeta NVIDIA (solo `install.bat` también la detecta con `nvidia-smi`). Con un driver NVIDIA antiguo, ejecuta antes `set PAPERVOX_TORCH_INDEX=https://download.pytorch.org/whl/cu126`. Para comprobarlo: `.venv\Scripts\python.exe -c "import torch; print(torch.cuda.is_available())"` debe mostrar `True`.
- Si algo falla en macOS o Windows, abre un issue con el texto del error.


## Conviene saber

- Los PDF escaneados (solo imágenes) se leen con `--ocr`. El OCR es muy bueno con texto impreso limpio; las fotos de páginas, la letra manuscrita y el mucho ruido son más difíciles, así que revisa esas páginas.
- El portugués es ~15 % más largo que el inglés: por defecto el tamaño de letra nunca cambia y el texto siguiente se empuja hacia
  abajo; `--page-adapt` reduce la letra en su lugar.
- El traductor local trabaja frase por frase y puede elegir mal el sentido de una palabra. Para textos con mucha jerga, prueba
  `--backend ollama` o `--backend claude`. Revisa siempre: es una ayuda de estudio, no una traducción jurada.


## IA en este proyecto

- **IA dentro de PaperVox:** redes neuronales hacen el trabajo pesado, todas en tu propio equipo: OPUS-MT (traducción), Piper y Kokoro (voces), RapidOCR (escaneados) y, opcionalmente, un modelo de chat de Ollama o Claude para traducir con contexto y resumir. Detalles en [Modelos usados](#modelos-usados-de-un-vistazo).
- **Desarrollo asistido por IA:** este proyecto se escribió con ayuda de asistentes de código con IA (Claude, de Anthropic), con el código revisado y probado por el autor.
- **Límites:** las traducciones y resúmenes hechos por IA pueden tener errores. Usa el resultado como apoyo al estudio y comprueba los pasajes importantes con el original.

## Uso previsto y derechos de autor

PaperVox está destinado **solo al estudio personal de artículos científicos**: leer, entender y escuchar textos.

- **Permitido** únicamente con **autorización** de quien posee los derechos, para obras de **dominio público** o con una **licencia que
  permita** traducción y adaptación (por ejemplo Creative Commons BY o BY-NC, respetando sus condiciones; BY-ND no permite compartir
  adaptaciones). El acceso gratuito en internet no significa que la obra se pueda traducir o compartir libremente.
- No publiques, compartas, distribuyas ni vendas los PDF, archivos Markdown, e-books (EPUB), resúmenes o audios generados de obras que no tienes derecho a usar.
- No está pensado para libros ni para otros tipos de obras.
- **El autor no se responsabiliza de cómo se use la herramienta.** El autor no aloja, no suministra ni fomenta el uso de contenido protegido.
  Cada usuario responde por su uso y por las leyes de su país.
- Estos son los términos de uso de la herramienta definidos por el autor, además de la licencia MIT del código. El software se ofrece
  «tal cual», sin garantía de ningún tipo.

## Privacidad

La traducción, los resúmenes y el audio se ejecutan **localmente**, salvo que elijas Claude. El `.gitignore` excluye todo `*.pdf` y
`*.mp3`, así que tus documentos nunca se suben al repositorio.

## Licencia

The MIT License. Consulta [LICENSE](LICENSE).

El software y los modelos de terceros conservan sus propias licencias (por ejemplo, PyMuPDF es AGPL-3.0, Piper es GPL-3.0, Kokoro es
Apache-2.0, los modelos OPUS-MT son CC-BY-4.0 y las fuentes Liberation incluidas son SIL OFL). Revísalas antes de redistribuir este
proyecto junto con sus dependencias.

Lista completa con versiones y enlaces: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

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

> **Aviso:** este es un proyecto independiente, **sin vínculo con** los autores de los modelos y bibliotecas que usa (Helsinki-NLP, Piper, Kokoro, PyMuPDF, Ollama, Anthropic). Cada uno tiene su propia licencia.
