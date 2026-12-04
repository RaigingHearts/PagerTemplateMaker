"""Save and load standalone Pager template bundles."""
import os
import re
import shutil
import tempfile

TEMPLATE_SUFFIX = "_commentspager_template"
INVALID_NAME_CHARS = re.compile(r'[<>:"/\\|?*]')
RESERVED_WINDOWS_NAMES = {"CON", "PRN", "AUX", "NUL"} | {
    "{}{}".format(prefix, number)
    for prefix in ("COM", "LPT") for number in range(1, 10)
}
FILE_ATTRIBUTE_REPARSE_POINT = 0x400


def _is_link_or_reparse_point(path):
    """Detect symbolic links and Windows junctions/other reparse points."""
    if os.path.islink(path):
        return True
    try:
        attributes = getattr(os.lstat(path), "st_file_attributes", 0)
    except OSError:
        return False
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


def _copy_static_tree(source_static, destination_static):
    if not source_static or not os.path.isdir(source_static):
        return
    if _is_link_or_reparse_point(source_static):
        raise ValueError("staticフォルダにリンクや再解析ポイントは使用できません。")
    os.makedirs(destination_static)
    for current, directories, filenames in os.walk(source_static, topdown=True, followlinks=False):
        relative = os.path.relpath(current, source_static)
        target_dir = destination_static if relative == "." else os.path.join(destination_static, relative)
        for directory in directories:
            source_path = os.path.join(current, directory)
            if _is_link_or_reparse_point(source_path):
                raise ValueError("static内にリンクや再解析ポイントがあります: {}".format(source_path))
        for filename in filenames:
            source_path = os.path.join(current, filename)
            if _is_link_or_reparse_point(source_path):
                raise ValueError("static内にリンクや再解析ポイントがあります: {}".format(source_path))
        os.makedirs(target_dir, exist_ok=True)
        for filename in filenames:
            shutil.copy2(os.path.join(current, filename), os.path.join(target_dir, filename))


def save_template_bundle(output_root, base_name, html_content, css_content,
                         static_source=None, overwrite=False):
    bundle_name = build_bundle_name(base_name)
    if not isinstance(html_content, str) or not html_content.strip():
        raise ValueError("HTMLテンプレートが空です。")
    if not isinstance(css_content, str):
        raise ValueError("CSS内容が文字列ではありません。")
    # Do not let an existing link/junction redirect writes outside the
    # intended Maker output directory.
    if os.path.lexists(output_root):
        if _is_link_or_reparse_point(output_root) or not os.path.isdir(output_root):
            raise ValueError("出力先ルートにリンク・再解析ポイント、またはフォルダ以外は指定できません。")
    else:
        os.makedirs(output_root)
    if _is_link_or_reparse_point(output_root) or not os.path.isdir(output_root):
        raise ValueError("出力先ルートが安全なフォルダではありません。")

    target = os.path.join(output_root, bundle_name)
    if os.path.lexists(target) and (
        _is_link_or_reparse_point(target) or not os.path.isdir(target)
    ):
        raise ValueError("保存先にテンプレートセット以外のファイルがあります: {}".format(target))
    if os.path.exists(target) and not overwrite:
        raise FileExistsError(target)

    stage = tempfile.mkdtemp(prefix=".template-bundle-", dir=output_root)
    backup = None
    try:
        with open(os.path.join(stage, "template.html"), "w", encoding="utf-8", newline="") as stream:
            stream.write(html_content)
        static_target = os.path.join(stage, "static")
        _copy_static_tree(static_source, static_target)
        css_path = os.path.join(static_target, "css", "style.css")
        os.makedirs(os.path.dirname(css_path), exist_ok=True)
        with open(css_path, "w", encoding="utf-8", newline="") as stream:
            stream.write(css_content)

        if os.path.exists(target):
            if not overwrite:
                raise FileExistsError(target)
            backup = tempfile.mkdtemp(prefix=".template-backup-", dir=output_root)
            os.rmdir(backup)
            os.rename(target, backup)
        try:
            os.rename(stage, target)
            stage = None
        except Exception:
            if backup and os.path.exists(backup) and not os.path.exists(target):
                os.rename(backup, target)
                backup = None
            raise
        if backup and os.path.exists(backup):
            shutil.rmtree(backup)
            backup = None
        return target
    finally:
        if stage and os.path.exists(stage):
            shutil.rmtree(stage)
        if backup and os.path.exists(backup) and os.path.exists(target):
            shutil.rmtree(backup)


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
