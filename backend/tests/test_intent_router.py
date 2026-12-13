"""意图路由：三类意图与知识问题边界。"""

from app.agent.intent_router import Intent, route


def test_media_always_wins() -> None:
    decision = route(text="这是什么", has_media=True, case_exists=True)

    assert decision.intent is Intent.NEW_DETECTION
    assert decision.reason.startswith("R0")


def test_case_reference_is_followup() -> None:
    decision = route(
        text="为什么这段被判为高风险？",
        has_media=False,
        case_exists=True,
    )

    assert decision.intent is Intent.FOLLOWUP_DETECTION
    assert decision.focus_window is None


def test_range_window_is_extracted() -> None:
    decision = route(
        text="为什么第 15-20 秒被判为高危？",
        has_media=False,
        case_exists=True,
    )

    assert decision.intent is Intent.FOLLOWUP_DETECTION
    assert decision.focus_window == (15.0, 20.0)


def test_point_window_expands_to_five_seconds() -> None:
    decision = route(text="第21秒呢？", has_media=False, case_exists=True)

    assert decision.intent is Intent.FOLLOWUP_DETECTION
    assert decision.focus_window == (21.0, 26.0)


def test_minute_window_is_extracted() -> None:
    decision = route(text="1分20秒那一段呢", has_media=False, case_exists=True)

    assert decision.focus_window == (80.0, 85.0)


def test_clock_window_is_extracted() -> None:
    decision = route(text="00:15 这里怎么解释", has_media=False, case_exists=True)

    assert decision.focus_window == (15.0, 20.0)


def test_detection_request_with_case_is_followup() -> None:
    decision = route(text="再检测一次", has_media=False, case_exists=True)

    assert decision.intent is Intent.FOLLOWUP_DETECTION


def test_knowledge_question_with_case_stays_daily() -> None:
    decision = route(text="什么是换脸？", has_media=False, case_exists=True)

    assert decision.intent is Intent.DAILY_CHAT


def test_detection_request_without_case_is_new_detection() -> None:
    decision = route(text="帮我检测这张图", has_media=False, case_exists=False)

    assert decision.intent is Intent.NEW_DETECTION


def test_media_reference_detection_request_is_new_detection() -> None:
    decision = route(text="帮我看看这个视频", has_media=False, case_exists=False)

    assert decision.intent is Intent.NEW_DETECTION


def test_detection_example_question_stays_daily() -> None:
    decision = route(
        text="视频深度伪造通常有哪些破绽？",
        has_media=False,
        case_exists=False,
    )

    assert decision.intent is Intent.DAILY_CHAT


def test_threshold_question_stays_daily() -> None:
    decision = route(
        text="内容审核场景下，检测阈值设置多少比较合适？",
        has_media=False,
        case_exists=False,
    )

    assert decision.intent is Intent.DAILY_CHAT


def test_generic_look_request_without_media_stays_daily() -> None:
    decision = route(text="帮我看看这段代码", has_media=False, case_exists=False)

    assert decision.intent is Intent.DAILY_CHAT


def test_detection_example_question_with_case_stays_daily() -> None:
    decision = route(
        text="视频深度伪造通常有哪些破绽？",
        has_media=False,
        case_exists=True,
    )

    assert decision.intent is Intent.DAILY_CHAT


def test_knowledge_question_without_case_stays_daily() -> None:
    decision = route(
        text="怎么判断一张照片是否被换脸？",
        has_media=False,
        case_exists=False,
    )

    assert decision.intent is Intent.DAILY_CHAT


def test_plain_chat_is_daily() -> None:
    decision = route(text="今天天气怎么样？", has_media=False, case_exists=False)

    assert decision.intent is Intent.DAILY_CHAT
    assert decision.reason.startswith("R4")
