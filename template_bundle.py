"""Save and load standalone Pager template bundles."""
import os
import re

from app_adapters import FileIOAdapter
from legacy_backends import StandardFileIOBackend

TEMPLATE_SUFFIX = "_commentspager_template"
INVALID_NAME_CHARS = re.compile(r'[<>:"/\\\\|?*]')
RESERVED_WINDOWS_NAMES = {"CON", "PRN", "AUX", "NUL"} | {
    "{}{}".format(prefix, number)
    for prefix in ("COM", "LPT") for number in range(1, 10)
}
FILE_ATTRIBUTE_REPARSE_POINT = 0x400


def _is_link_or_reparse_point(path, file_io=None):
    """Detect symbolic links, junctions, and other reparse points."""
    if file_io is not None:
        return file_io.is_link_or_reparse_point(path)
    if os.path.islink(path):
        return True
    try:
        attributes = getattr(os.lstat(path), "st_file_attributes", 0)
    except OSError:
        return True
    return bool(attributes & FILE_ATTRIBUTE_REPARSE_POINT)


def build_bundle_name(base_name):
    if not isinstance(base_name, str):
        raise ValueError("テンプレート名は文字列で指定してください。")
    name = base_name.strip()
    while name.endswith(TEMPLATE_SUFFIX):
        name = name[:-len(TEMPLATE_SUFFIX)].rstrip()
    if not name or name in (".", ".."):
        raise ValueError("テンプレート名を入力してください。")
    if INVALID_NAME_CHARS.search(name) or any(ord(char) < 32 for char in name):
        raise ValueError("テンプレート名に使用できない文字が含まれています。")
    if name.endswith((".", " ")):
        raise ValueError("テンプレート名の末尾にピリオドや空白は使用できません。")
    if name.split(".", 1)[0].upper() in RESERVED_WINDOWS_NAMES:
        raise ValueError("Windowsの予約デバイス名は使用できません。")
    if len(name) > 100:
        raise ValueError("テンプレート名は100文字以内にしてください。")
    return name + TEMPLATE_SUFFIX


def _copy_static_tree(source_static, destination_static, file_io):
    if not source_static or not file_io.is_dir(source_static):
        return
    if _is_link_or_reparse_point(source_static, file_io):
        raise ValueError("staticフォルダにリンクや再解析ポイントは使用できません。")
    file_io.ensure_directory(destination_static)
    for current, directories, filenames in file_io.walk_directory(
        source_static, topdown=True, followlinks=False
    ):
        relative = os.path.relpath(current, source_static)
        target_dir = (
            destination_static if relative == "."
            else os.path.join(destination_static, relative)
        )
        for directory in directories:
            source_path = os.path.join(current, directory)
            if _is_link_or_reparse_point(source_path, file_io):
                raise ValueError(
                    "static内にリンクや再解析ポイントがあります: {}".format(source_path)
                )
        file_io.ensure_directory(target_dir)
        for filename in filenames:
            source_path = os.path.join(current, filename)
            if _is_link_or_reparse_point(source_path, file_io):
                raise ValueError(
                    "static内にリンクや再解析ポイントがあります: {}".format(source_path)
                )
            file_io.copy_file(
                source_path, os.path.join(target_dir, filename)
            )


def save_template_bundle(output_root, base_name, html_content, css_content,
                         static_source=None, overwrite=False, file_io=None):
    """Persist a complete bundle through the injected transactional file API."""
    io = file_io or FileIOAdapter(StandardFileIOBackend())
    bundle_name = build_bundle_name(base_name)
    if not isinstance(html_content, str) or not html_content.strip():
        raise ValueError("HTMLテンプレートが空です。")
    if not isinstance(css_content, str):
        raise ValueError("CSS内容が文字列ではありません。")

    # Do not let an existing link/junction redirect writes outside the
    # intended Maker output directory.
    if io.lexists(output_root):
        if _is_link_or_reparse_point(output_root, io) or not io.is_dir(output_root):
            raise ValueError("出力先ルートにリンク・再解析ポイント、またはフォルダ以外は指定できません。")
    else:
        io.ensure_directory(output_root)
    if _is_link_or_reparse_point(output_root, io) or not io.is_dir(output_root):
        raise ValueError("出力先ルートが安全なフォルダではありません。")

    target = os.path.join(output_root, bundle_name)
    if io.lexists(target) and (
        _is_link_or_reparse_point(target, io) or not io.is_dir(target)
    ):
        raise ValueError("保存先にテンプレートセット以外のファイルがあります: {}".format(target))
    if io.exists(target) and not overwrite:
        raise FileExistsError(target)

    stage = io.make_temp_directory(".template-bundle-", output_root)
    backup = None
    try:
        io.write_text(os.path.join(stage, "template.html"), html_content)
        static_target = os.path.join(stage, "static")
        _copy_static_tree(static_source, static_target, io)
        css_path = os.path.join(static_target, "css", "style.css")
        io.ensure_directory(os.path.dirname(css_path))
        io.write_text(css_path, css_content)

        if io.exists(target):
            if not overwrite:
                raise FileExistsError(target)
            backup = io.make_temp_directory(".template-backup-", output_root)
            io.remove_directory(backup)
            io.rename(target, backup)
        try:
            io.rename(stage, target)
            stage = None
        except Exception:
            if backup and io.lexists(backup) and not io.lexists(target):
                io.rename(backup, target)
                backup = None
            raise
        if backup and io.lexists(backup):
            io.remove_tree(backup)
            backup = None
        return target
    finally:
        if stage and io.lexists(stage):
            io.remove_tree(stage)
        if backup and io.lexists(backup) and io.lexists(target):
            io.remove_tree(backup)


def load_template_bundle(bundle_path, file_io=None):
    """Load a bundle, using the injected generic reader when supplied."""
    is_dir = file_io.is_dir if file_io is not None else os.path.isdir
    is_file = file_io.is_file if file_io is not None else os.path.isfile
    read_text = file_io.read_text if file_io is not None else _read_utf8_text

    if not is_dir(bundle_path):
        raise ValueError("テンプレートセットのフォルダではありません。")
    html_path = os.path.join(bundle_path, "template.html")
    if not is_file(html_path):
        raise ValueError("template.html が見つかりません。")
    css_path = os.path.join(bundle_path, "static", "css", "style.css")
    html_content = read_text(html_path)
    if is_file(css_path):
        css_content = read_text(css_path)
    else:
        css_content = ""
    static_path = os.path.join(bundle_path, "static")
    return html_content, css_content, static_path if is_dir(static_path) else None


def _read_utf8_text(path):
    """Preserve the legacy standalone API when no adapter is injected."""
    with open(path, "r", encoding="utf-8") as stream:
        return stream.read()
