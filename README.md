# Générer les documents des Assises

`assises_doc_maker.py` récupère un document racine et ses sous-documents depuis `docs.numerique.gouv.fr`, les convertit en Markdown, puis les assemble pour produire un PDF ou un fichier LaTeX. Chaque étape peut être relancée à partir des fichiers enregistrés dans `data/<ID_RACINE>/`.

## Prérequis

Depuis la racine du dépôt, préparez un environnement Python 3.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install requests browser-cookie3
```

Connectez-vous à `docs.numerique.gouv.fr` dans Firefox avec un compte qui a accès aux documents. Les étapes de récupération réutilisent les cookies de cette session Firefox.

Installez Pandoc pour produire les fichiers PDF et LaTeX. Pour le PDF, il faut aussi LuaLaTeX et les paquets et polices utilisés par le style choisi, dont TeX Gyre Adventor pour les configurations fournies.

## Générer un PDF

Remplacez `ID_DU_DOCUMENT` par l’identifiant du document racine. Laissez cet identifiant en premier, avant les options.

```bash
RACINE=ID_DU_DOCUMENT
python assises_doc_maker.py "$RACINE" \
  --retrieve-tree --retrieve-docs --retrieve-images \
  --md --concat-md 0 --pdf assises-actes.yaml
```

Le PDF est créé dans `data/$RACINE/document.pdf`. Le Markdown assemblé reste disponible dans `data/$RACINE/document.md`.

## Relancer une étape

Le script exécute les étapes demandées dans l’ordre du tableau. Pour lancer une étape seule, les fichiers produits par les étapes dont elle dépend doivent déjà exister.

| Option | Effet | Résultat dans `data/<ID_RACINE>/` |
| --- | --- | --- |
| `--retrieve-tree` | Récupère l’arborescence et les titres à partir du document racine. | `tree.json` |
| `--retrieve-docs [all\|resume] [ID ...]` | Télécharge le contenu des documents de l’arbre. Le mode `all` est implicite. Le mode `resume` saute les documents dont le JSON existe déjà. Une liste d’identifiants limite le téléchargement à ces documents. | `docs/<ID>.json` |
| `--retrieve-images` | Récupère les images des documents téléchargés et réutilise celles déjà présentes. | `img/<ID>.png` |
| `--md` | Convertit chaque document JSON en Markdown en utilisant les images locales. | `md/<ID>.md` |
| `--concat-md 0` | Assemble les fichiers Markdown dans l’ordre de l’arbre et ajuste les niveaux de titre. | `document.md` |
| `--pdf FICHIER.yaml` | Convertit le Markdown assemblé en PDF avec Pandoc et LuaLaTeX. | `document.pdf` |
| `--tex FICHIER.yaml` | Convertit le Markdown assemblé en source LaTeX avec Pandoc. | `document.tex` |

```bash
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

- Indiquez explicitement la profondeur avec `--concat-md 0`. Dans le script actuel, l’option sans valeur laisse l’assemblage désactivé.
- Ajoutez `--strip-heading-numbers` à `--concat-md 0` pour supprimer la numérotation existante avant celle de Pandoc. Dans les titres `#` à `######`, tout premier mot qui commence par un chiffre est retiré avec l’espace qui le suit. Ainsi, `## 1.3.bis. Titre` devient `## Titre` et une année en début de titre est également retirée. L’option s’applique au Markdown assemblé, en dehors des blocs de code.
- Ajoutez `--no-root` pour appliquer au premier document le même traitement qu’aux sous-documents. Il reste inclus dans le résultat. Dans ce mode, `--concat-md 1 --no-root` décale ses titres d’un niveau et augmente le décalage à chaque niveau de l’arbre.
- Pour chaque document traité comme un sous-document, l’assemblage lit le titre dans la première ligne non vide si elle commence par `# `, puis l’auteur dans la ligne non vide suivante si elle commence par `Par `. À défaut, il utilise le titre enregistré dans l’arbre, qui peut suivre la forme `Auteur - Titre`.
- Les fichiers [assises-actes.yaml](assises-actes.yaml) et [gtplf.yaml](gtplf.yaml) configurent Pandoc pour les actes et le rapport GTPLF. Passez leur nom à `--pdf` ou `--tex`. Le script cherche ce fichier à côté de lui et choisit par défaut `assises.yaml`, qui est absent du dépôt.

```bash
python assises_doc_maker.py --help
```

## Encarts dans le Markdown

Un bloc `.encart` devient un environnement LaTeX `tcolorbox` dans les exports `--tex` et `--pdf`. Le titre est facultatif. Le contenu accepte la mise en forme Markdown, et l’encart peut s’étendre sur plusieurs pages. Le PDF requiert le paquet LaTeX `tcolorbox`.

```markdown
::: {.encart title="Risque de perte de données"}
Texte de l'encart
:::
```

Lors de `--concat-md`, un titre comme `### Encart — Risque de perte de données` ou `### Encart - Risque de perte de données` ouvre aussi un encart. Le marqueur fonctionne avec les titres `#` à `######`. L’encart se ferme au titre suivant, quel que soit son niveau, ou à la fin du fichier Markdown source. Les exemples dans les blocs de code sont préservés.
