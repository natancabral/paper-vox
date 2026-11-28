<div align="center">

<p align="center"><img src="assets/logo.svg" alt="PaperVox" width="600"></p>

<h1 align="center">Étudiez des articles scientifiques dans votre langue — et écoutez-les</h1>

<p align="center"><b>Privé, hors ligne, sans cloud.</b></p>

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.10%2B-4f46e5)
![Platforms](https://img.shields.io/badge/Linux%20%C2%B7%20Windows%20%C2%B7%20macOS-informational)
![Local](https://img.shields.io/badge/runs-100%25%20local-0d9488)

[Démarrage rapide](#démarrage-rapide) · [Modèles](#les-modèles-utilisés-en-un-coup-dœil) · [Comment ça marche](#comment-ça-marche) · [Audio](#audio) · [Documentation](docs/technical.md)

[English](README.md) · [Português](README.pt-br.md) · [Español](README.es.md) · **Français**

</div>

---

> [!IMPORTANT]
> **Pour l'étude uniquement, et seulement pour des articles scientifiques.** PaperVox est un outil personnel d'aide à l'étude. Ne l'utilisez
> que sur des documents que vous avez l'**autorisation** de traiter : les vôtres, du **domaine public** ou sous une **licence qui autorise**
> la traduction et l'adaptation. L'auteur **n'est pas responsable** de l'usage de l'outil. Voir [Usage prévu et droit d'auteur](#usage-prévu-et-droit-dauteur).

<p align="center"><img src="docs/demo.gif" alt="Original page vs. translated page, same layout" width="420"></p>

<table>
<tr><td align="center" width="50%"><img src="docs/screenshots/en.png" alt="Original (EN)"><br><sub>Original (EN)</sub></td><td align="center" width="50%"><img src="docs/screenshots/pt-br.png" alt="Traduit (pt-BR), même mise en page"><br><sub>Traduit (pt-BR), même mise en page</sub></td></tr>
<tr><td align="center" width="50%"><img src="docs/screenshots/study-pt-br.png" alt="Édition d'étude (pt-BR)"><br><sub>Édition d'étude (pt-BR)</sub></td><td align="center" width="50%"><img src="docs/screenshots/study-fr.png" alt="Édition d'étude (fr)"><br><sub>Édition d'étude (fr)</sub></td></tr>
</table>

<p align="center"><sub>Fichiers d'exemple : [docs/examples](docs/examples)</sub></p>

## Démarrage rapide

**macOS / Linux** (Terminal)

```bash
./install.sh --download-model     # une fois : crée le .venv et installe tout
cp mon-article.pdf pdf/           # placez vos PDF dans le dossier « pdf »
./start.sh                        # il demande ce que vous voulez, puis travaille
```

**Windows** (Invite de commandes ou PowerShell)

```bat
install.bat gpu                   REM une fois ; GPU NVIDIA (sans GPU : install.bat)
copy mon-article.pdf pdf\
start.bat
```

> [!TIP]
> **GPU NVIDIA sous Windows :** lancez `install.bat gpu`. PyPI distribue un PyTorch réservé au CPU sous Windows : sans cela, la traduction tourne sur le CPU (bien plus lent). La ligne de démarrage indique lequel est utilisé : `running on cuda` ou `running on cpu`.
> Dans **PowerShell**, tapez `.\install.bat gpu` et `.\start.bat`.

Les résultats apparaissent dans `output/`, nommés `<fichier> - <langue> - <date et heure>`.


## Qu'est-ce que c'est

**PaperVox** transforme un article scientifique ou un livre en anglais en un document que vous pouvez **étudier dans votre langue** — et **écouter**. Il traduit le PDF en conservant la mise en page (images, colonnes, tableaux, liens et taille de la police), crée des éditions d'étude avec l'original et la traduction côte à côte, rédige des résumés par chapitre et lit tout à voix haute, chapitre par chapitre, avec des voix qui tournent sur votre propre ordinateur.

Utilisez-le pour étudier, préparer des cours, lire un article dans le bus — chaque fois que vous voulez comprendre un texte dans une autre langue **sans l'envoyer à un service en ligne**.

> **À propos de la traduction :** le modèle par défaut est un traducteur neuronal local qui travaille phrase par phrase. Il est très bon pour étudier, mais ce n'est pas une traduction assermentée : pour les textes très techniques, essayez `--backend ollama` ou `--backend claude`, et relisez toujours le résultat.

## Fonctionnalités

- **PDF traduit, même mise en page** — mêmes images, positions, couleurs et **même taille de police** ; seuls les mots changent. Liens, puces, tableaux, signets et métadonnées suivent.
- **Édition d'étude** — chaque paragraphe d'origine suivi de sa traduction (`[pt-br] …`, `#333333`) ; la couverture reste intacte.
- **Markdown** — un `.md` propre avec titres, listes, code, images et liens.
- **E-book** — un **EPUB** (standard ouvert, lu par la plupart des liseuses et applications), avec table des matières et images.
- **Résumés par chapitre** — une vue d'ensemble et un résumé de chaque chapitre, avec Ollama ou Claude.
- **Audio** — un **MP3 par chapitre**, qui lit la traduction, l'original ou les deux, avec des voix locales (Piper ou Kokoro).
- **OCR pour les PDF numérisés** — les pages qui ne sont que des images sont lues par OCR ; si les premières pages ressemblent à un scan, il vous prévient (`--ocr` / `--no-ocr`).
- **Quatre langues** — Português (pt-br), Português (pt-pt), Español (global), Français.
- **100 % local** — rien ne quitte votre ordinateur (Claude est facultatif).
- **Un menu qui pose les questions** — langue, sortie, audio et pages ; `-y` saute les questions.
- **Linux, macOS et Windows** — un script pour chacun, polices incluses.
- **Reprend là où il s'est arrêté** — les traductions sont mises en cache par fichier, langue et modèle.

## Les modèles utilisés, en un coup d'œil

Tous les modèles s'exécutent **sur votre machine**. Les tailles sont des téléchargements faits une seule fois.

| Tâche | Modèle | Comment ça marche, en termes simples | Taille |
|---|---|---|---|
| **Traduction** | **OPUS-MT** (Marian), [`opus-mt-tc-big-en-pt` / `-es` / `-fr`](https://huggingface.co/Helsinki-NLP) | Un réseau de neurones entraîné sur des millions de phrases traduites par des humains. Il lit une phrase anglaise et l'écrit dans votre langue, en essayant 4 versions candidates et en gardant la meilleure. | ~465 Mo par langue |
| **Plus de contexte** (facultatif) | Un modèle de chat : **Ollama** (par défaut `qwen2.5:7b`) ou **Claude** | Un grand modèle de langage qui lit la page entière et le début de l'article, pour que les termes restent cohérents. | ~4,7 Go / cloud |
| **OCR** (scans) | **RapidOCR** avec **PaddleOCR PP-OCRv6** (détecteur + lecteur + correcteur d'orientation), ONNX | Deux petits réseaux : le premier trouve où se trouve chaque ligne de texte sur l'image de la page ; le second lit chaque ligne en lettres. Les lignes douteuses sont relues, agrandies. | ~32 Mo, dans le paquet pip |
| **Résumés** | Le même modèle de chat (Ollama / Claude) | Lit chaque chapitre et en écrit les points clés, puis rédige une vue d'ensemble à partir de tous les résumés. | – |
| **Voix : Piper** | Voix VITS : `en_US-lessac`, `pt_BR-faber`, `pt_PT-tugão`, `es_ES-davefx`, `fr_FR-siwis` | Transforme le texte en sons (phonèmes) et une petite voix neuronale les prononce. Rapide, tourne bien sur le CPU. | ~63 Mo par voix |
| **Voix : Kokoro** | **Kokoro-82M** (int8, ONNX) | La même idée avec un réseau plus grand et plus expressif (82 millions de paramètres) : rythme et intonation plus naturels. | ~120 Mo |
| **Mise en page** | *aucun modèle d'IA* | Des règles et des mesures avec PyMuPDF : il mesure le texte avec la vraie police, repousse le contenu vers le bas et n'écrit jamais sur une image. | – |

## Comment ça marche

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

Le parcours détaillé, avec les bibliothèques de chaque étape, se trouve dans [Sous le capot](#sous-le-capot--un-mini-article).

## Le menu

`start` demande, avant toute chose : la ou les **langues**, **ce qu'il faut générer** (traduction, traduction à police
réduite, édition d'étude, résumé, audio), le **format de sortie** (**PDF, Markdown ou EPUB**, pour chacun sauf l'audio), s'il faut lire les pages scannées avec l'**OCR**
et les **pages**. L'audio est une étape à part : choisissez **Audio** dans le menu (il réutilise la traduction enregistrée). Ce que vous indiquez en ligne de commande n'est pas redemandé ; `-y` saute toutes les questions.

<p align="center"><img src="docs/screenshots/terminal.png" alt="Le terminal demande ce que vous voulez, puis travaille" width="760"><br><sub>Le terminal demande ce que vous voulez, puis travaille</sub></p>

```bash
./start.sh -y -t pt-br,fr --pages=1-5          # deux langues, pages 1-5, sans questions
./start.sh --learn-language                     # édition d'étude : original + traduction
./start.sh --md                                 # Markdown au lieu du PDF
./start.sh --ebook                             # e-book EPUB
./start.sh --summary --backend ollama           # résumés par chapitre (modèle de chat requis)
./start.sh --audio kokoro --audio-source both   # MP3 par chapitre : original, puis traduction
./start.sh --audio piper --audio-only -y -t es  # uniquement l'audio
./start.sh --ocr                                # lit les pages qui ne sont que des images (scans)
./start.sh --no-ocr                             # ignore l'avertissement « ceci ressemble à un scan »
```

Sous Windows, utilisez `start.bat` à la place de `./start.sh`.

**PDF numérisés.** Si les trois premières pages ne sont que des images (sans couche de texte), PaperVox vous prévient avant de faire quoi que ce soit et demande s'il faut lancer l'**OCR**. Dans les scripts (`-y`) il s'arrête avec un message clair tant que vous n'indiquez pas `--ocr` (les lire) ou `--no-ocr` (ignorer l'avertissement et continuer). Dans un livre normal, une couverture isolée en image est laissée telle quelle.


## Audio

| Moteur | Taille | Remarques |
|---|---|---|
| **Piper** | ~63 Mo par voix | Rapide, fonctionne bien sur le CPU. Voix : en, pt-br, pt-pt, es, fr |
| **Kokoro** | ~120 Mo | Plus naturel. Voix : en, pt-br, es, fr (pt-pt utilise la voix brésilienne) |

Les voix sont téléchargées une fois dans `~/.cache/pdf-translate/audio`. Les chapitres viennent des signets du PDF ; la couverture,
les crédits, le code, les formules, les URL et les citations comme `[12]` ne sont pas lus. `ffmpeg` n'est pas nécessaire.


## Sous le capot — un mini-article

<p align="center"><img src="docs/pipeline.svg" width="900" alt="Le parcours d'un document dans PaperVox"></p>

Un article scientifique est deux choses à la fois : des **mots** et un **dessin**. Traduire les mots est aujourd'hui la partie facile ;
le difficile est de remettre les nouveaux mots sans abîmer le dessin : figures, colonnes, tableaux, liens. PaperVox traite donc le PDF
comme une mise en page à préserver et un texte à comprendre, et travaille en cinq étapes.

**1 · Lire et comprendre.** *PyMuPDF* renvoie chaque bloc de texte avec sa position, sa police, sa taille et sa couleur. Beaucoup de PDF
(des livres convertis, par exemple) stockent chaque ligne comme un bloc distinct : les lignes consécutives sont donc regroupées en
paragraphes ; les lignes de tableau sont séparées en un bloc par cellule ; les puces des listes (des points dessinés, pas du texte) sont
détectées et rattachées à leur élément ; les liens et leurs soulignements sont enregistrés. Les pages qui ne sont qu'une image (scans) sont d'abord lues par OCR : un modèle de détection trouve chaque ligne de texte, un modèle de reconnaissance la lit, et les lignes deviennent les mêmes blocs qu'une vraie couche de texte.

**2 · Traduire.** Chaque paragraphe est découpé en phrases et traduit par le modèle local **OPUS-MT** de la langue choisie (un Transformer
Marian exécuté avec PyTorch sur CUDA, Apple MPS ou CPU). La langue détermine le modèle (en→pt, en→es, en→fr) et, pour le portugais, un
jeton cible qui distingue le Brésil (`>>pob<<`) du Portugal (`>>por<<`). Les URL, les e-mails et le code n'atteignent jamais le
traducteur. En option, un modèle de chat (Ollama ou Claude) traduit toute une page en utilisant le début de l'article comme contexte. Les
résultats sont mis en cache par fichier, langue et modèle : une exécution interrompue reprend là où elle s'est arrêtée.

**3 · Remettre dans le PDF.** L'ancien texte est effacé par une *redaction* réglée pour ne pas toucher aux images ni aux graphiques
vectoriels. Un petit moteur de mise en page mesure combien de lignes chaque traduction demande avec les vraies métriques de la police (les
polices Liberation incluses) et l'écrit à la taille d'origine ; si le texte s'allonge, les blocs du dessous sont repoussés vers le bas,
jamais sur une image ou un filet. Les puces sont redessinées à côté de leur élément, les liens sont recréés sur les mots traduits, et le
titre, les signets et les métadonnées sont eux aussi traduits.

**4 · Édition d'étude et Markdown.** Les mêmes éléments deviennent un document Markdown : titres détectés par la taille de la police,
listes, code, images exportées en PNG et liens sous la forme `[texte](url)`. Dans l'édition d'étude, chaque paragraphe d'origine est suivi
de sa traduction (`[pt-br] …`, `#333333`) et le résultat est rendu en PDF continu avec *Story* de PyMuPDF (HTML vers PDF). La couverture est
copiée telle quelle depuis l'original, avec un bandeau noir en haut.

**5 · Résumés et audio.** Les résumés lisent le texte **original** avec un modèle de chat : les chapitres viennent des signets du PDF,
chaque chapitre est résumé (les longs par morceaux, puis fusionnés, un map-reduce) et une vue d'ensemble est rédigée à partir des
résumés des chapitres. L'audio découpe chaque chapitre en phrases courtes, les prononce avec **Piper** ou **Kokoro** (une voix par langue ;
en mode « les deux », la voix anglaise lit l'original et la voix de la langue cible la traduction), égalise le volume et encode un MP3 de
64 kbit/s par chapitre, avec des étiquettes.

### Le parcours, fonction par fonction

| Fonction | Parcours | Modèles | Bibliothèques principales | Sortie |
|---|---|---|---|---|
| PDF numérisé | OCR (détecter les lignes → lire → relire les douteuses) → blocs → le même parcours ; les anciens pixels sont peints à la couleur du papier | PaddleOCR PP-OCRv6 | rapidocr, onnxruntime, opencv | comme la fonction choisie |
| PDF traduit | lire → fusionner les lignes → traduire → effacer l'ancien texte → mise en page → refaire les liens | OPUS-MT | PyMuPDF, transformers, PyTorch | PDF |
| Choix de la langue | le menu ou `-t` choisit le modèle, le jeton de variante du portugais et la voix | OPUS-MT en→pt / es / fr | transformers | – |
| Édition d'étude | lire → traduire → original + traduction → HTML → *Story* → PDF (couverture copiée) | OPUS-MT | PyMuPDF, transformers | PDF ou `.md` |
| Markdown | lire → traduire → titres, listes, images → `.md` | OPUS-MT | PyMuPDF | `.md` |
| Résumé | lire (original) → chapitres → modèle de chat par chapitre → vue d'ensemble | modèle de chat Ollama ou Claude | `urllib` (Ollama), `anthropic` | PDF ou `.md` |
| Audio | lire → (traduire) → chapitres → phrases → voix → volume → MP3 | Piper ou Kokoro (+ OPUS-MT) | piper-tts, kokoro-onnx, onnxruntime, numpy, lameenc, mutagen | un MP3 par chapitre |


### Bibliothèques Python

| Bibliothèque | Rôle ici |
|---|---|
| `pymupdf` | lit et réécrit les PDF : blocs de texte, polices, liens, dessins, redaction, écriture de texte, *Story* (HTML → PDF), copie de pages |
| `torch`, `transformers` | exécutent les modèles de traduction Marian |
| `sentencepiece`, `sacremoses` | tokenisation des modèles Marian |
| `anthropic` | backend Claude (facultatif) |
| `piper-tts`, `onnxruntime` | voix Piper |
| `kokoro-onnx` (+ `espeakng-loader`, `phonemizer-fork`) | voix Kokoro |
| `rapidocr`, `opencv-python-headless` | OCR des pages numérisées (modèles PaddleOCR via ONNX) |
| `numpy` | tableaux audio : rééchantillonnage et volume |
| `lameenc`, `mutagen` | encodage MP3 et étiquettes ID3 |
| `tqdm` | barres de progression |
| bibliothèque standard | `urllib` (Ollama et téléchargements), `difflib` (associer les liens aux mots), `json`/`hashlib` (cache), `re` |

Rien de lourd ne reste dans le dossier du projet : modèles et voix sont téléchargés une fois, uniquement pour ce que vous utilisez.


## Compatibilité par plateforme

| | Linux | macOS | Windows 10/11 |
|---|---|---|---|
| État | développé et testé (Ubuntu) | devrait fonctionner, **pas encore testé** | devrait fonctionner, **pas encore testé** |
| Scripts | `install.sh`, `start.sh` | les mêmes | `install.bat`, `start.bat` |
| Accélération | GPU NVIDIA (CUDA) ou CPU | GPU Apple Silicon (MPS) ou CPU | GPU NVIDIA (`install.bat gpu`) ou CPU |
| Polices | incluses (Liberation) | incluses | incluses |

- Nécessite **Python 3.10 – 3.13** (3.12 est le choix le plus sûr pour PyTorch).
- Les polices, la gestion de l'UTF-8 et les moteurs de voix sont multiplateformes par conception (sans `ffmpeg`, sans paquets système).
- Sous Windows, le paquet PyTorch par défaut sur PyPI est réservé au CPU : utilisez `install.bat gpu` pour une carte NVIDIA (`install.bat` seul la détecte aussi via `nvidia-smi`). Avec un ancien pilote NVIDIA, lancez d'abord `set PAPERVOX_TORCH_INDEX=https://download.pytorch.org/whl/cu126`. Pour vérifier : `.venv\Scripts\python.exe -c "import torch; print(torch.cuda.is_available())"` doit afficher `True`.
- Si quelque chose échoue sous macOS ou Windows, ouvrez une issue avec le texte de l'erreur.


## À savoir

- Les PDF numérisés (images seules) sont lus avec `--ocr`. L'OCR est très bon sur du texte imprimé propre ; les photos de pages, l'écriture manuscrite et le bruit important sont plus difficiles : vérifiez ces pages.
- Le portugais est ~15 % plus long que l'anglais : par défaut la taille de la police ne change jamais et le texte suivant est poussé
  vers le bas ; `--page-adapt` réduit plutôt la police.
- Le traducteur local travaille phrase par phrase et peut choisir le mauvais sens d'un mot. Pour les textes très techniques, essayez
  `--backend ollama` ou `--backend claude`. Relisez toujours : c'est une aide à l'étude, pas une traduction assermentée.


## L'IA dans ce projet

- **L'IA dans PaperVox :** des réseaux de neurones font le gros du travail, tous sur votre machine : OPUS-MT (traduction), Piper et Kokoro (voix), RapidOCR (scans) et, en option, un modèle de chat Ollama ou Claude pour traduire avec le contexte et résumer. Détails dans [Les modèles utilisés](#les-modèles-utilisés-en-un-coup-dœil).
- **Développement assisté par IA :** ce projet a été écrit avec l'aide d'assistants de code IA (Claude, d'Anthropic), le code étant relu et testé par l'auteur.
- **Limites :** les traductions et résumés produits par l'IA peuvent contenir des erreurs. Utilisez le résultat comme aide à l'étude et vérifiez les passages importants dans l'original.

## Usage prévu et droit d'auteur

PaperVox est destiné **uniquement à l'étude personnelle d'articles scientifiques** : lire, comprendre et écouter des textes.

- **Autorisé** uniquement avec l'**autorisation** du titulaire des droits, pour des œuvres du **domaine public** ou sous une **licence qui
  autorise** la traduction et l'adaptation (par exemple Creative Commons BY ou BY-NC, en respectant leurs conditions ; BY-ND n'autorise pas
  le partage d'adaptations). L'accès gratuit sur internet ne signifie pas que l'œuvre peut être traduite ou partagée librement.
- Ne publiez ni ne partagez, distribuez ou vendez les PDF, fichiers Markdown, e-books (EPUB), résumés ou audios générés d'œuvres que vous n'avez pas le droit d'utiliser.
- Il n'est pas destiné aux livres ni à d'autres types d'œuvres.
- **L'auteur n'est pas responsable de l'usage de l'outil.** L'auteur n'héberge, ne fournit ni n'encourage l'utilisation de contenus protégés.
  Chaque utilisateur répond de son usage et des lois de son pays.
- Ce sont les conditions d'utilisation de l'outil fixées par l'auteur, en plus de la licence MIT du code. Le logiciel est fourni « tel quel »,
  sans garantie d'aucune sorte.

## Confidentialité

La traduction, les résumés et l'audio s'exécutent **en local**, sauf si vous choisissez Claude. Le `.gitignore` exclut tous les `*.pdf` et
`*.mp3` : vos documents ne sont jamais versionnés.

## Licence

The MIT License. Voir [LICENSE](LICENSE).

Les logiciels et modèles tiers conservent leurs propres licences (par exemple PyMuPDF est sous AGPL-3.0, Piper sous GPL-3.0, Kokoro sous
Apache-2.0, les modèles OPUS-MT sous CC-BY-4.0 et les polices Liberation incluses sous SIL OFL). Vérifiez-les avant de redistribuer ce
projet avec ses dépendances.

Liste complète avec versions et liens : [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Auteur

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

> **Avis :** ceci est un projet indépendant, **sans lien avec** les auteurs des modèles et bibliothèques qu'il utilise (Helsinki-NLP, Piper, Kokoro, PyMuPDF, Ollama, Anthropic). Chacun a sa propre licence.
