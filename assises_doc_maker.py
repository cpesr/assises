import argparse
from contextlib import contextmanager
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import re

import requests

from pyadm.doc_md import document_to_markdown
from pyadm.md_pdf import PROJECT_DIR, markdown_to_pdf_direct
from pyadm.assises_log import configure_logging, get_logger

logger = get_logger(__name__)
DOCUMENTS_DIR = PROJECT_DIR / "documents"


def data_paths(root_id):
    base = Path("data") / root_id
    return {
        "base": base,
        "tree": base / "tree.json",
        "docs": base / "docs",
        "img": base / "img",
        "md": base / "md",
        "document_md": base / "document.md",
        "document_tex": base / "document.tex",
    }


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2))


def read_json(path):
    return json.loads(path.read_text())


def require_file(path):
    if not path.is_file():
        raise FileNotFoundError(path)


def normalize_tree_titles(tree):
    node_id = tree.get("id", "unknown")
    title = tree.get("title")

    if not isinstance(title, str) or not title.strip():
        logger.warning(
            "Document %s sans titre dans l'arbre; document ignore",
            node_id,
        )
        return False

    children = tree.get("children", [])
    if isinstance(children, list):
        filtered_children = []
        for child in children:
            if isinstance(child, dict) and normalize_tree_titles(child):
                filtered_children.append(child)
        tree["children"] = filtered_children

    return True


def retrieve_tree(root_id):
    from pyadm.doc_api import build_document_tree, docs_session

    paths = data_paths(root_id)
    session = docs_session()
    tree = build_document_tree(session, root_id)
    if not normalize_tree_titles(tree):
        raise ValueError(f"Document racine sans titre: {root_id}")
    write_json(paths["tree"], tree)


def retrieve_docs(root_id, mode="all", doc_ids=None):
    from pyadm.doc_api import docs_session, get_document, iter_tree_ids

    paths = data_paths(root_id)
    require_file(paths["tree"])

    tree = read_json(paths["tree"])
    session = docs_session()
    paths["docs"].mkdir(parents=True, exist_ok=True)

    tree_doc_ids = list(iter_tree_ids(tree))
    if doc_ids:
        requested_ids = set(doc_ids)
        missing_ids = sorted(requested_ids.difference(tree_doc_ids))
        for missing_id in missing_ids:
            logger.warning(
                "Document %s demande avec --retrieve-docs mais absent de l'arbre",
                missing_id,
            )

        target_doc_ids = [doc_id for doc_id in tree_doc_ids if doc_id in requested_ids]
    else:
        target_doc_ids = tree_doc_ids

    for index, doc_id in enumerate(target_doc_ids):
        if mode == "resume":
            existing = paths["docs"] / f"{doc_id}.json"
            if existing.exists():
                continue

        if index > 0:
            time.sleep(0.5)

        retry_delay = 0.5
        for attempt in range(1, 10):
            try:
                doc = get_document(session, doc_id)
                write_json(paths["docs"] / f"{doc_id}.json", doc)
                break
            except requests.exceptions.HTTPError as exc:
                response = getattr(exc, "response", None)
                if getattr(response, "status_code", None) != 429:
                    logger.error(
                        "Erreur lors de la récupération du document %s: %s",
                        doc_id,
                        str(exc),
                    )
                    break

                if attempt >= 5:
                    logger.error(
                        "Document %s abandonne après 429 sur 5 tentatives: %s",
                        doc_id,
                        str(exc),
                    )
                    break

                logger.warning(
                    "429 Too Many Requests pour %s (tentative %s/5), retry dans %.1fs",
                    doc_id,
                    attempt,
                    retry_delay,
                )
                time.sleep(retry_delay)
                retry_delay *= 2
            except Exception as exc:
                logger.error(
                    "Erreur lors de la récupération du document %s: %s",
                    doc_id,
                    str(exc),
                )
                break


def retrieve_images(root_id):
    from pyadm.doc_api import (
        docs_session,
        download_image,
        image_id_from_url,
        iter_image_urls,
        iter_tree_ids,
    )

    paths = data_paths(root_id)
    require_file(paths["tree"])

    tree = read_json(paths["tree"])
    paths["img"].mkdir(parents=True, exist_ok=True)
    session = docs_session()

    for doc_id in iter_tree_ids(tree):
        doc_path = paths["docs"] / f"{doc_id}.json"
        require_file(doc_path)

        document = read_json(doc_path)
        content = document.get("content")
        if not isinstance(content, list):
            logger.warning(
                "Document %s ignore pour les images: content invalide (%s)",
                doc_id,
                type(content).__name__,
            )
            continue

        for url in iter_image_urls(content):
            img_id = image_id_from_url(url)
            img_path = paths["img"] / f"{img_id}.png"
            if not img_path.exists():
                img_path.write_bytes(download_image(session, url))


def convert_docs_to_md(root_id):
    from pyadm.doc_api import image_id_from_url, iter_tree_ids

    paths = data_paths(root_id)
    require_file(paths["tree"])

    tree = read_json(paths["tree"])
    paths["md"].mkdir(parents=True, exist_ok=True)

    def map_image_url(url):
        img_id = image_id_from_url(url)
        img_path = paths["img"] / f"{img_id}.png"
        require_file(img_path)
        return f"../img/{img_id}.png"

    for doc_id in iter_tree_ids(tree):
        doc_path = paths["docs"] / f"{doc_id}.json"
        require_file(doc_path)

        document = read_json(doc_path)
        md = document_to_markdown(
            document,
            image_url_mapper=map_image_url,
            include_title=False,
        )
        (paths["md"] / f"{doc_id}.md").write_text(md)



def load_config(path):
    from yaml import safe_load

    require_file(path)
    config = safe_load(path.read_text(encoding="utf-8"))
    if config is None:
        config = {}
    if not isinstance(config, dict):
        raise ValueError(f"{path}: la configuration YAML doit être une table.")
    if "docs" not in config and "pandoc" not in config:
        return {}, config, False

    docs = config.get("docs", {})
    defaults = config.get("pandoc", {})
    if not isinstance(docs, dict) or not isinstance(defaults, dict):
        raise ValueError(f"{path}: docs et pandoc doivent être des tables YAML.")
    return docs, defaults, True


@contextmanager
def pandoc_defaults(path, defaults, nested):
    if not nested:
        yield path
        return

    from yaml import safe_dump

    with TemporaryDirectory() as temp_dir:
        defaults_path = Path(temp_dir) / "pandoc.yaml"
        # Pandoc interprète ${.} par rapport au fichier de configuration.
        source_dir = path.resolve().parent
        defaults_path.write_text(
            safe_dump(defaults, allow_unicode=True).replace("${.}", str(source_dir)),
            encoding="utf-8",
        )
        yield defaults_path


def convert_pdf(root_id, metadata_file="assises.yaml"):
    paths = data_paths(root_id)
    require_file(paths["document_md"])
    metadata_path = DOCUMENTS_DIR / metadata_file
    _, defaults, nested = load_config(metadata_path)

    name = defaults.get("output-file", "document.pdf")
    if (
        not isinstance(name, str)
        or Path(name).name != name
        or Path(name).suffix.lower() != ".pdf"
    ):
        raise ValueError(f"{metadata_path}: output-file doit être un nom de fichier PDF.")

    pdf_dir = PROJECT_DIR / "pdf"
    pdf_dir.mkdir(exist_ok=True)
    with (
        TemporaryDirectory(dir=pdf_dir) as temp_dir,
        pandoc_defaults(metadata_path, defaults, nested) as defaults_path,
    ):
        temporary_pdf = Path(temp_dir) / name
        markdown_to_pdf_direct(
            paths["document_md"],
            temporary_pdf,
            metadata_file=defaults_path,
        )
        temporary_pdf.replace(pdf_dir / name)


def parse_retrieve_docs_args(values):
    if values is None:
        return None, []

    mode = "all"
    doc_ids = list(values)
    if doc_ids and doc_ids[0] in {"all", "resume"}:
        mode = doc_ids.pop(0)

    return mode, doc_ids


ROOT_MODES = ("preserve", "unnumbered", "document")


def apply_docs_config(parser, args, docs):
    action_flags = ("retrieve_tree", "retrieve_images", "md", "pdf", "tex")
    modifiers = ("strip_heading_numbers", "extract_document_authors")
    known_keys = {
        key.replace("_", "-")
        for key in (*action_flags, *modifiers, "root_id", "retrieve_docs", "concat_md", "root_mode")
    }
    unknown_keys = docs.keys() - known_keys
    if unknown_keys:
        parser.error(f"options inconnues dans docs : {', '.join(sorted(map(str, unknown_keys)))}")

    root_mode = docs.get("root-mode", "preserve")
    if root_mode not in ROOT_MODES:
        parser.error(f"docs.root-mode doit être l'une de ces valeurs : {', '.join(ROOT_MODES)}.")
    if args.root_mode is None:
        args.root_mode = root_mode

    for key in (*action_flags, *modifiers):
        value = docs.get(key.replace("_", "-"), False)
        if not isinstance(value, bool):
            parser.error(f"docs.{key.replace('_', '-')} doit être un booléen.")

    root_id = docs.get("root-id")
    if root_id is not None and (not isinstance(root_id, str) or not root_id.strip()):
        parser.error("docs.root-id doit être un identifiant non vide.")
    if args.root_id is None:
        args.root_id = root_id

    depth = docs.get("concat-md")
    if depth is not None and type(depth) is not int:
        parser.error("docs.concat-md doit être une profondeur entière.")

    retrieve = docs.get("retrieve-docs", False)
    if retrieve is True:
        retrieve = []
    elif isinstance(retrieve, str) and retrieve in {"all", "resume"}:
        retrieve = [retrieve]
    elif retrieve is False:
        retrieve = None
    elif not isinstance(retrieve, list) or not all(isinstance(item, str) for item in retrieve):
        parser.error("docs.retrieve-docs attend all, resume, un booléen ou une liste de chaînes.")

    # Une étape explicite permet de relancer uniquement le traitement demandé.
    if not (
        any(getattr(args, key) for key in action_flags)
        or args.retrieve_docs is not None
        or args.concat_md is not None
    ):
        for key in action_flags:
            setattr(args, key, docs.get(key.replace("_", "-"), False))
        args.retrieve_docs = retrieve
        args.concat_md = depth

    for key in modifiers:
        setattr(args, key, getattr(args, key) or docs.get(key.replace("_", "-"), False))


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("root_id", nargs="?")
    parser.add_argument("--config", metavar="FICHIER.yaml", help="charge les étapes docs et les réglages Pandoc")
    parser.add_argument("--retrieve-tree", action="store_true")
    parser.add_argument(
        "--retrieve-docs",
        nargs="*",
        help="telecharge tous les documents, ou seulement les ids fournis; premier argument optionnel: all|resume",
    )
    parser.add_argument("--retrieve-images", action="store_true")
    parser.add_argument("--md", action="store_true")
    parser.add_argument("--concat-md", nargs="?", const=0, type=int,
                        metavar="initial_depth",
                        help="concatene les documents markdown en un seul fichier; initial_depth optionnel (par defaut: 0)")
    parser.add_argument(
        "--root-mode", choices=ROOT_MODES,
        help="traitement du document racine avec --concat-md (par défaut : preserve)",
    )
    parser.add_argument(
        "--strip-heading-numbers",
        action="store_true",
        help="supprime le premier mot des titres Markdown s'il commence par un chiffre (avec --concat-md)",
    )
    parser.add_argument(
        "--extract-document-authors",
        action="store_true",
        help="extrait les titres et auteurs selon le formalisme des actes (avec --concat-md)",
    )
    parser.add_argument("--pdf", nargs="?", const=True, metavar="FICHIER.yaml",
                        help="produit un PDF; utilise le YAML de --config si aucun fichier n'est indiqué")
    parser.add_argument("--tex", nargs="?", const=True, metavar="FICHIER.yaml",
                        help="produit le LaTeX; utilise le YAML de --config si aucun fichier n'est indiqué")
    args = parser.parse_args()
    if args.config:
        from yaml import YAMLError

        try:
            docs, _, _ = load_config(DOCUMENTS_DIR / args.config)
        except (OSError, ValueError, YAMLError) as exc:
            parser.error(str(exc))
        apply_docs_config(parser, args, docs)
    if args.root_id is None:
        parser.error("indiquez un identifiant racine ou définissez docs.root-id dans le YAML de --config.")
    if args.pdf is True:
        args.pdf = args.config or "assises.yaml"
    if args.tex is True:
        args.tex = args.config or "assises.yaml"
    return args


def main():
    configure_logging()
    args = parse_args()
    retrieve_docs_mode, retrieve_docs_ids = parse_retrieve_docs_args(
        args.retrieve_docs
    )

    if args.retrieve_tree:
        retrieve_tree(args.root_id)
    if retrieve_docs_mode:
        retrieve_docs(
            args.root_id,
            mode=retrieve_docs_mode,
            doc_ids=retrieve_docs_ids,
        )
    if args.retrieve_images:
        retrieve_images(args.root_id)
    if args.md:
        convert_docs_to_md(args.root_id)
    if args.concat_md is not None:
        from pyadm.concat_md import concat_md
        concat_md(
            args.root_id,
            init_depth=args.concat_md,
            strip_heading_numbers=args.strip_heading_numbers,
            root_mode=args.root_mode or "preserve",
            extract_document_authors=args.extract_document_authors,
        )
    if args.pdf:
        convert_pdf(args.root_id, args.pdf)
    if args.tex:
        metadata_path = DOCUMENTS_DIR / args.tex
        _, defaults, nested = load_config(metadata_path)
        with pandoc_defaults(metadata_path, defaults, nested) as defaults_path:
            paths = data_paths(args.root_id)
            markdown_to_pdf_direct(
                paths["document_md"],
                paths["document_tex"],
                metadata_file=defaults_path,
            )



if __name__ == "__main__":
    main()


