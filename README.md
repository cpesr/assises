# Générer les documents des Assises

`assises_doc_maker.py` récupère un document racine et ses sous-documents depuis `docs.numerique.gouv.fr`, les convertit en Markdown, puis les assemble pour produire un PDF ou un fichier LaTeX. Chaque étape peut être relancée à partir des fichiers enregistrés dans `data/<ID_RACINE>/`.

## Organisation du dépôt

- [pyadm/](pyadm/) contient les modules Python de la commande.
- [documents/](documents/) contient un fichier YAML par document avec les étapes `docs` et les réglages `pandoc`.
- [rendu/](rendu/) rassemble les styles et fragments LaTeX, les filtres Lua et les ressources visuelles.
- [exemples/](exemples/) contient les exemples Markdown et JSON.
- [pdf/](pdf/) reçoit les PDF générés et contient les PDF de référence versionnés.
- `data/` contient les fichiers de travail par identifiant de document. `tmp/` sert aux compilations intermédiaires.

## Prérequis

Depuis la racine du dépôt, préparez un environnement Python 3.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install requests browser-cookie3 PyYAML
```

Connectez-vous à `docs.numerique.gouv.fr` dans Firefox avec un compte qui a accès aux documents. Les étapes de récupération réutilisent les cookies de cette session Firefox.

Installez Pandoc pour produire les fichiers PDF et LaTeX. Pour le PDF, il faut aussi LuaLaTeX et les paquets et polices utilisés par le style choisi, dont TeX Gyre Adventor pour les configurations fournies.

## Générer un PDF

Pour exécuter les étapes définies dans la section `docs` du YAML, lancez la commande suivante.

```bash
python3 assises_doc_maker.py --config gtplf.yaml
```

La section `docs` contient l’identifiant `root-id` et les étapes à exécuter. Les étapes booléennes utilisent `true` ou `false`. Pour `retrieve-docs`, indiquez `all`, `resume` ou une liste d’identifiants, éventuellement précédée du mode. Pour `concat-md`, indiquez la profondeur initiale, y compris `0`.

La section `pandoc` contient les réglages de rendu. Son champ `output-file` donne le nom du PDF dans `pdf/` à la racine du dépôt. Une génération réussie remplace le PDF du même nom. Si le champ est absent, la commande écrit `pdf/document.pdf`. Le Markdown assemblé reste disponible dans `data/<ID_RACINE>/document.md`.

## Relancer une étape

Avec `--config`, les étapes demandées explicitement sur la ligne de commande remplacent la sélection d’étapes du YAML. Dans cet exemple, seul le LaTeX est produit à partir du Markdown assemblé. Un identifiant passé en argument remplace `docs.root-id`.

```bash
python3 assises_doc_maker.py --config gtplf.yaml --tex
```

Le script exécute les étapes demandées dans l’ordre du tableau. Pour lancer une étape seule, les fichiers produits par les étapes dont elle dépend doivent déjà exister.

| Option | Effet | Résultat (dans `data/<ID_RACINE>/` par défaut) |
| --- | --- | --- |
| `--retrieve-tree` | Récupère l’arborescence et les titres à partir du document racine. | `tree.json` |
| `--retrieve-docs [all\|resume] [ID ...]` | Télécharge le contenu des documents de l’arbre. Le mode `all` est implicite. Le mode `resume` saute les documents dont le JSON existe déjà. Une liste d’identifiants limite le téléchargement à ces documents. | `docs/<ID>.json` |
| `--retrieve-images` | Récupère les images des documents téléchargés et réutilise celles déjà présentes. | `img/<ID>.png` |
| `--md` | Convertit chaque document JSON en Markdown en utilisant les images locales. | `md/<ID>.md` |
| `--concat-md 0` | Assemble les fichiers Markdown dans l’ordre de l’arbre et ajuste les niveaux de titre. | `document.md` |
| `--pdf FICHIER.yaml` | Convertit le Markdown assemblé en PDF avec Pandoc et LuaLaTeX. | `pdf/<output-file>` à la racine du dépôt |
| `--tex FICHIER.yaml` | Convertit le Markdown assemblé en source LaTeX avec Pandoc. | `document.tex` |

Les commandes avec un identifiant explicite restent disponibles. Remplacez `ID_DU_DOCUMENT` par l’identifiant du document racine.

```bash
RACINE=ID_DU_DOCUMENT

# Reprendre le téléchargement des documents manquants
python assises_doc_maker.py "$RACINE" --retrieve-docs resume

# Actualiser un seul document de l’arbre
python assises_doc_maker.py "$RACINE" --retrieve-docs all ID_DU_SOUS_DOCUMENT

# Refaire le Markdown et produire le PDF du rapport GTPLF
python assises_doc_maker.py "$RACINE" --md --concat-md 0 --pdf gtplf.yaml

# Générer le LaTeX à partir du Markdown assemblé
python assises_doc_maker.py "$RACINE" --tex assises-actes.yaml
```

## Assemblage et mise en page

- `--concat-md` assemble le Markdown avec une profondeur initiale de `0` par défaut.
- Ajoutez `--strip-heading-numbers` à `--concat-md 0` pour supprimer la numérotation existante avant celle de Pandoc. Dans les titres `#` à `######`, tout premier mot qui commence par un chiffre est retiré avec l’espace qui le suit. Ainsi, `## 1.3.bis. Titre` devient `## Titre` et une année en début de titre est également retirée. L’option s’applique au Markdown assemblé, en dehors des blocs de code.
- Utilisez `--root-mode` avec `--concat-md`, ou `root-mode` sous `docs` dans le YAML. La ligne de commande est prioritaire.
  - `preserve` conserve les niveaux de titre du document racine et applique la numérotation Pandoc habituelle. C’est le mode par défaut.
  - `unnumbered` conserve les niveaux de titre du document racine et marque ses titres avec `{.unnumbered}`.
  - `document` applique à la racine le même traitement qu’aux sous-documents. Par exemple, `--concat-md 1 --root-mode document` décale ses titres d’un niveau et augmente le décalage à chaque niveau de l’arbre.
- `extract-document-authors: true` sous `docs` (ou `--extract-document-authors`) active le formalisme des actes. Pour chaque document traité comme un sous-document, l’assemblage lit le titre dans la première ligne non vide si elle commence par `# `, puis l’auteur dans la ligne non vide suivante si elle commence par `Par `. À défaut, il utilise le titre enregistré dans l’arbre, qui peut suivre la forme `Auteur - Titre`. L’extraction est désactivée par défaut.
- Les fichiers [assises-actes.yaml](documents/assises-actes.yaml) et [gtplf.yaml](documents/gtplf.yaml) définissent les étapes et le rendu des actes et du rapport GTPLF. Le script cherche les fichiers nommés sur la ligne de commande dans `documents/`. Les options `--pdf` et `--tex` prennent le fichier de `--config` par défaut. Sans `--config`, indiquez le fichier de rendu explicitement ou fournissez un fichier `documents/assises.yaml`.

```bash
python assises_doc_maker.py --help
```

Pour les rapports GTPLF et GTPS, la couverture utilise directement les champs `title`, `subtitle`, `author` et `date` de `pandoc.metadata`. Le sous-titre est facultatif. En pied de page, les auteurs et le contact précèdent la mention des Assises. Renseignez une entrée par auteur ou ligne de contact.

## Encadrés dans le Markdown

Les blocs `.encart`, `.recommandation`, `.recommandation-subsidiaire`, `.proposition`, `.proposition-subsidiaire`, `.amendement` et `.chantier-prospectif` deviennent des encadrés LaTeX `tcolorbox` dans les exports `--tex` et `--pdf`. Ils apparaissent respectivement en bleu, en vert, en vert clair, en violet, en violet clair, en orange clair et en bleu pétrole. La barre de titre affiche le type et son numéro, suivis du titre si celui-ci est renseigné, comme dans « Recommandation 1 : Pérenniser les archives ». Chaque type a son propre compteur par chapitre. Le numéro affiché combine le numéro du chapitre et le rang de l’encadré, comme « Recommandation 2.3 ». Avec `top-level-division: part`, les titres `##` ouvrent les chapitres. Dans un document qui commence par des chapitres ou des sections, ce sont les titres `#`. Les encadrés avant le premier chapitre ou sous un chapitre sans numéro affichent leur rang seul. Le contenu accepte la mise en forme Markdown et peut s’étendre sur plusieurs pages. Le PDF requiert le paquet LaTeX `tcolorbox`.

```markdown
::: {.encart title="Risque de perte de données"}
Texte de l'encart
:::
```

Lors de `--concat-md`, les titres `### Encart — Risque de perte de données`, `# Recommandation — Pérenniser les archives`, `# Proposition — Créer un comité`, `# Proposition subsidiaire — Prévoir une transition` et `# Chantier prospectif — Explorer de nouvelles pistes` ouvrent les mêmes blocs. Le séparateur peut être un tiret cadratin (`—`), un tiret simple (`-`) ou trois tirets (`---`). Le marqueur fonctionne avec un à six `#`, avec ou sans espace après les `#`. L’encadré se ferme au titre suivant, quel que soit son niveau, ou à la fin du fichier Markdown source. Les exemples dans les blocs de code sont préservés.

Le titre `# Recommandation subsidiaire — Titre` ouvre un bloc `.recommandation-subsidiaire`. La graphie `Recommandation subsidaire` est également reconnue.

Les titres déjà numérotés comme `### 1.3.3. Proposition 3 — Créer un comité` ou `#### 2.1.1.1. Amendement - Amendement de suppressions coordonnées` sont également reconnus. Les numéros du titre source sont remplacés par celui du compteur de l’encadré.

### Récapituler les encadrés

Placez un bloc vide `.recap` à l’endroit où vous souhaitez afficher le récapitulatif.

```markdown
::: {.recap types="proposition, proposition-subsidiaire"}
:::
```

Sans attribut `types`, le récapitulatif inclut tous les types d’encadrés. Il reprend, dans l’ordre du document, la couleur, le titre et le numéro de chaque encadré sélectionné. Chaque barre de titre mène à l’encadré d’origine dans le PDF.

Ajoutez `contenu="oui"` pour inclure aussi le corps des encadrés.

```markdown
::: {.recap types="proposition, proposition-subsidiaire" contenu="oui"}
:::
```
