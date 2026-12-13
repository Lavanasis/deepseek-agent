"""图片流水线：读取已登记媒体，交给算法适配器做单次推理。"""

from app.algo.base import AlgoAdapter, AlgoOutput
from app.algo.errors import AlgoFaceNotFound
from app.core.errors import AppError, ErrorCode
from app.core.storage import LocalStorage
from app.repositories.media import MediaAsset


class ImagePipeline:
    kind = "image"

    def infer(
        self, media: MediaAsset, storage: LocalStorage, adapter: AlgoAdapter
    ) -> list[AlgoOutput]:
        path = storage.media_path(media.storage_uri)
        if not path.is_file():
            raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "媒体文件不存在")
        raw = path.read_bytes()
        output = adapter.infer(
            raw,
            sha256=media.sha256,
            image_size=(
                (media.width, media.height)
                if media.width and media.height
                else None
            ),
            params={"return_heatmap": True},
        )
        if not output.face_crop:
            raise AlgoFaceNotFound()
        return [output]
