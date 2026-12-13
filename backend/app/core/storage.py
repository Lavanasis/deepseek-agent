"""本地磁盘存储抽象：数据库只保存相对内部 URI，不保存二进制。"""

import os
from pathlib import Path


class LocalStorage:
    """把媒体与产物写入本地磁盘，返回相对 media_root 的内部 URI。"""

    def __init__(self, media_dir: str, artifact_dir: str) -> None:
        self._media_root = Path(media_dir).resolve()
        self._artifact_root = Path(artifact_dir).resolve()

    @property
    def media_root(self) -> Path:
        return self._media_root

    @property
    def artifact_root(self) -> Path:
        return self._artifact_root

    def save_media(self, sha256: str, ext: str, data: bytes) -> str:
        relative = f"{sha256[:2]}/{sha256}.{ext}"
        target = self._media_path(relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(f"{target.suffix}.tmp")
        tmp.write_bytes(data)
        os.replace(tmp, target)
        return relative

    def media_path(self, storage_uri: str) -> Path:
        return self._media_path(storage_uri)

    def artifact_path(self, artifact_uri: str) -> Path:
        target = (self._artifact_root / artifact_uri).resolve()
        if not target.is_relative_to(self._artifact_root):
            raise ValueError("非法的产物路径")
        return target

    def save_artifact(self, relative: str, data: bytes) -> str:
        target = self.artifact_path(relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return relative

    def _media_path(self, storage_uri: str) -> Path:
        if not storage_uri or storage_uri.startswith(("/", "\\")):
            raise ValueError("非法的媒体路径")
        target = (self._media_root / storage_uri).resolve()
        if not target.is_relative_to(self._media_root):
            raise ValueError("非法的媒体路径")
        return target
