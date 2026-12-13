"""算法层的可读异常，由任务 worker 转成用户可见错误码。"""


class AlgoError(Exception):
    """算法调用失败基类。"""

    code = "ALGORITHM_UNAVAILABLE"
    http_status = 503
    message = "算法服务暂不可用，请稍后重试"

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or self.message)
        self.message = message or self.message


class AlgoUnavailable(AlgoError):
    code = "ALGORITHM_UNAVAILABLE"
    http_status = 503
    message = "算法服务暂不可用，请稍后重试"


class AlgoTimeout(AlgoError):
    code = "ALGORITHM_TIMEOUT"
    http_status = 504
    message = "算法推理超时，请稍后重试"


class AlgoFaceNotFound(AlgoError):
    code = "FACE_NOT_FOUND"
    http_status = 422
    message = "未检测到清晰人脸"
