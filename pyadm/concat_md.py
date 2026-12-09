from pathlib import Path
import re

from assises_doc_maker import data_paths, require_file, read_json
from .assises_log import get_logger


logger = get_logger(__name__)

def concat_md(root_id, init_depth=0, init_root=True, strip_heading_numbers=False):
    paths = data_paths(root_id)
    require_file(paths["tree"])

    tree = read_json(paths["tree"])
    chunks = []

    box_classes = {
        "Encart": "encart",
        "Recommandation": "recommandation",
        "Proposition": "proposition",
    }
    box_labels = "|".join(box_classes)
    box_separator = r"[ \t]+[—-]"
    heading_pattern = re.compile(
        rf"^( {{0,3}})(#{{1,6}})([ \t]+|(?=(?:{box_labels}){box_separator}(?:[ \t]|$)))(.*)$"
    )
    box_pattern = re.compile(rf"^({box_labels}){box_separator}(?:[ \t]+(.*?))?\s*$")
    heading_number_pattern = re.compile(r"^\d\S*[ \t]+")
    fence_pattern = re.compile(r"^[ \t]*(`{3,}|~{3,})(.*)$")
    title_line_pattern = re.compile(r"^#\s+(.+?)\s*$")
    author_line_pattern = re.compile(
        r"^(?:\*\*|\*|__|_)?\s*[Pp]ar\s+(.+?)\s*(?:\*\*|\*|__|_)?\s*$"
    )

    def split_doc_title(raw_title):
        title = (raw_title or "").strip()
        if not title:
            return "", ""

        parts = re.split(r"\s+-\s+", title, maxsplit=1)
        if len(parts) == 2:
            author, main_title = parts[0].strip(), parts[1].strip()
            return author, main_title

        return "", title

    def normalize_first_lines(markdown, doc_id, doc_title):
        lines = markdown.splitlines()
        fallback_author, fallback_title = split_doc_title(doc_title)

        extracted_title = ""
        extracted_author = ""

        consume_heading = False
        consume_author = False
        title_idx = None
        author_idx = None

        def next_non_empty_index(start):
            for idx in range(start, len(lines)):
                if lines[idx].strip():
                    return idx
            return None

        title_idx = next_non_empty_index(0)
        if title_idx is not None:
            first_match = title_line_pattern.match(lines[title_idx])
            if first_match and not box_pattern.match(first_match.group(1)):
                extracted_title = first_match.group(1).strip()
                consume_heading = True
            else:
                logger.warning(
                    "Document %s: premiere ligne invalide; fallback titre depuis le titre du document",
                    doc_id,
                )

        author_search_start = (title_idx + 1) if (consume_heading and title_idx is not None) else 0
        author_idx = next_non_empty_index(author_search_start)
        if author_idx is not None:
            author_match = author_line_pattern.match(lines[author_idx])
            if author_match:
                extracted_author = author_match.group(1).strip()
                consume_author = True
            else:
                logger.warning(
                    "Document %s: seconde ligne invalide; fallback auteur depuis le titre du document",
                    doc_id,
                )

        if not extracted_title:
            extracted_title = fallback_title or (doc_title or "").strip() or "Sans titre"
        if not extracted_author:
            extracted_author = fallback_author or None

        body_start = 0
        if consume_heading and title_idx is not None:
            body_start = title_idx + 1
        if consume_author and author_idx is not None:
            body_start = author_idx + 1

        body = "\n".join(lines[body_start:]).lstrip("\n")
        body = body.replace("# Références","# Références {.unnumbered}",)        
        
        return f"""
# {extracted_title}{f' {{author="{extracted_author}"}}' if extracted_author else ""}

{body}
"""

    def transform_headings(markdown, depth):
        lines = []
        open_fence = ""
        in_box = False

        for line in markdown.splitlines():
            fence_match = fence_pattern.match(line)
            if fence_match:
                marker, suffix = fence_match.groups()
                if not open_fence:
                    open_fence = marker
                elif marker.startswith(open_fence) and not suffix.strip():
                    open_fence = ""
                lines.append(line)
                continue

            if not open_fence:
                match = heading_pattern.match(line)
                if match:
                    indent, hashes, spacing, title = match.groups()
                    if not title.strip():
                        if depth == 0:
                            lines.append(line)
                        continue

                    if in_box:
                        lines.extend(["", ":::", ""])
                        in_box = False

                    level = min(6, len(hashes) + depth)
                    if strip_heading_numbers:
                        title = heading_number_pattern.sub("", title, count=1)
                    box_match = box_pattern.match(title)
                    if box_match:
                        label, box_title = box_match.groups()
                        box_title = re.sub(r"(?:^|[ \t]+)#+$", "", box_title or "")
                        box_title = box_title.replace("\\", "\\\\").replace('"', r'\"')
                        attributes = f' title="{box_title}"' if box_title else ""
                        lines.extend(["", f"::: {{.{box_classes[label]}{attributes}}}", ""])
                        in_box = True
                    elif level > 0 and title.strip():
                        lines.append(indent + "#" * level + spacing + title)
                    continue

            lines.append(line)

        if in_box:
            lines.extend(["", ":::"])

        return "\n".join(lines)

    def walk(node, depth=0, is_root=False):
        print(f"walk: node={node.get('id')}, depth={depth}, is_root={is_root}")
        doc_id = node["id"]
        md_path = paths["md"] / f"{doc_id}.md"
        require_file(md_path)

        content = md_path.read_text().strip()
        content = content.replace("](../img/", "](img/")
        if not is_root:
            content = normalize_first_lines(content, doc_id, node.get("title", ""))
        chunks.append(transform_headings(content, 0 if is_root else depth))

        for child in node["children"]:
            walk(child, 0 if is_root else depth + 1, is_root=False)

    walk(tree, depth=init_depth, is_root=init_root)

    paths["document_md"].write_text("\n\n".join(chunks) + "\n")
