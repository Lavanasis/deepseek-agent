import type { Algorithm } from "@/types/algorithm";
import type { AnalyticsSummary } from "@/types/analytics";
import type { Article } from "@/types/article";
import type { DetectionRecord } from "@/types/detection";

/**
 * 前端演示数据（Mock fixtures）。
 * 后端未就绪期间，页面使用这里的数据渲染，后续替换为真实接口即可。
 */

const BASE_TIME = new Date("2026-12-09T09:30:00+08:00").getTime();
const MINUTE = 60 * 1000;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

function iso(offsetMs: number) {
  return new Date(BASE_TIME - offsetMs).toISOString();
}

function toDateKey(offsetDays: number) {
  const date = new Date(BASE_TIME - offsetDays * DAY);
  return `${date.getMonth() + 1}/${date.getDate()}`;
}

/** 生成一张同源 data URI 的示意图，避免依赖外部图片资源。 */
export function placeholderImage(
  label: string,
  from = "#6366f1",
  to = "#8b5cf6"
) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="640" height="400" viewBox="0 0 640 400"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${from}"/><stop offset="1" stop-color="${to}"/></linearGradient></defs><rect width="640" height="400" fill="url(#g)"/><g fill="rgba(255,255,255,0.16)"><circle cx="120" cy="90" r="60"/><circle cx="540" cy="320" r="90"/><rect x="260" y="120" width="120" height="160" rx="24"/></g><text x="50%" y="52%" text-anchor="middle" font-family="system-ui, sans-serif" font-size="26" fill="rgba(255,255,255,0.92)">${label}</text></svg>`;
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

export const mockAlgorithms: Algorithm[] = [
  {
    id: "alg-face-image",
    name: "人脸图像伪造检测",
    mediaType: "image",
    version: "v2.4.1",
    enabled: true,
    threshold: 0.62,
    description:
      "基于频域特征与深度卷积网络的人脸图像伪造检测模型，支持换脸、合成与重放攻击识别。",
    updatedAt: iso(2 * HOUR),
  },
  {
    id: "alg-video-deepfake",
    name: "视频深度伪造检测",
    mediaType: "video",
    version: "v1.8.3",
    enabled: true,
    threshold: 0.58,
    description:
      "融合时序一致性分析与帧间光流特征，用于检测视频中的深度伪造与唇形篡改。",
    updatedAt: iso(26 * HOUR),
  },
];

const recordSeed: Array<{
  fileName: string;
  mediaType: "image" | "video";
  result: "fake" | "real";
  confidence: number;
  costMs: number;
  algorithmId: string;
  offsetMs: number;
}> = [
  { fileName: "interview_portrait_01.jpg", mediaType: "image", result: "fake", confidence: 0.942, costMs: 1260, algorithmId: "alg-face-image", offsetMs: 35 * MINUTE },
  { fileName: "conference_demo.mp4", mediaType: "video", result: "fake", confidence: 0.887, costMs: 8420, algorithmId: "alg-video-deepfake", offsetMs: 2 * HOUR },
  { fileName: "avatar_sample_03.png", mediaType: "image", result: "real", confidence: 0.973, costMs: 980, algorithmId: "alg-face-image", offsetMs: 3 * HOUR },
  { fileName: "press_briefing.mp4", mediaType: "video", result: "real", confidence: 0.921, costMs: 9120, algorithmId: "alg-video-deepfake", offsetMs: 5 * HOUR },
  { fileName: "social_profile_9.jpg", mediaType: "image", result: "fake", confidence: 0.804, costMs: 1130, algorithmId: "alg-face-image", offsetMs: 7 * HOUR },
  { fileName: "id_photo_check.webp", mediaType: "image", result: "real", confidence: 0.988, costMs: 740, algorithmId: "alg-face-image", offsetMs: 9 * HOUR },
  { fileName: "testimonial_clip.mp4", mediaType: "video", result: "fake", confidence: 0.913, costMs: 10240, algorithmId: "alg-video-deepfake", offsetMs: 11 * HOUR },
  { fileName: "team_photo_2026.jpg", mediaType: "image", result: "real", confidence: 0.956, costMs: 860, algorithmId: "alg-face-image", offsetMs: 14 * HOUR },
  { fileName: "live_stream_cut.mp4", mediaType: "video", result: "fake", confidence: 0.768, costMs: 11800, algorithmId: "alg-video-deepfake", offsetMs: 18 * HOUR },
  { fileName: "portrait_edit_final.png", mediaType: "image", result: "fake", confidence: 0.881, costMs: 1320, algorithmId: "alg-face-image", offsetMs: 22 * HOUR },
  { fileName: "academic_talk.mp4", mediaType: "video", result: "real", confidence: 0.944, costMs: 8640, algorithmId: "alg-video-deepfake", offsetMs: 27 * HOUR },
  { fileName: "user_avatar_new.jpg", mediaType: "image", result: "real", confidence: 0.967, costMs: 690, algorithmId: "alg-face-image", offsetMs: 32 * HOUR },
  { fileName: "promo_face_swap.mp4", mediaType: "video", result: "fake", confidence: 0.935, costMs: 12460, algorithmId: "alg-video-deepfake", offsetMs: 38 * HOUR },
  { fileName: "family_photo_02.jpg", mediaType: "image", result: "real", confidence: 0.979, costMs: 720, algorithmId: "alg-face-image", offsetMs: 44 * HOUR },
  { fileName: "customer_review.mp4", mediaType: "video", result: "fake", confidence: 0.711, costMs: 9780, algorithmId: "alg-video-deepfake", offsetMs: 52 * HOUR },
  { fileName: "passport_scan.png", mediaType: "image", result: "real", confidence: 0.992, costMs: 640, algorithmId: "alg-face-image", offsetMs: 58 * HOUR },
  { fileName: "news_anchor_02.mp4", mediaType: "video", result: "fake", confidence: 0.897, costMs: 10920, algorithmId: "alg-video-deepfake", offsetMs: 66 * HOUR },
  { fileName: "employee_badge.jpg", mediaType: "image", result: "real", confidence: 0.951, costMs: 780, algorithmId: "alg-face-image", offsetMs: 72 * HOUR },
  { fileName: "short_video_export.mp4", mediaType: "video", result: "fake", confidence: 0.842, costMs: 8860, algorithmId: "alg-video-deepfake", offsetMs: 80 * HOUR },
  { fileName: "portrait_lighting.webp", mediaType: "image", result: "real", confidence: 0.934, costMs: 810, algorithmId: "alg-face-image", offsetMs: 90 * HOUR },
  { fileName: "webinar_recording.mp4", mediaType: "video", result: "real", confidence: 0.908, costMs: 9340, algorithmId: "alg-video-deepfake", offsetMs: 101 * HOUR },
  { fileName: "profile_dark.png", mediaType: "image", result: "fake", confidence: 0.866, costMs: 1190, algorithmId: "alg-face-image", offsetMs: 112 * HOUR },
  { fileName: "movie_clip_faceswap.mp4", mediaType: "video", result: "fake", confidence: 0.958, costMs: 13240, algorithmId: "alg-video-deepfake", offsetMs: 125 * HOUR },
  { fileName: "graduation_photo.jpg", mediaType: "image", result: "real", confidence: 0.971, costMs: 750, algorithmId: "alg-face-image", offsetMs: 138 * HOUR },
  { fileName: "product_review_face.mp4", mediaType: "video", result: "real", confidence: 0.889, costMs: 9620, algorithmId: "alg-video-deepfake", offsetMs: 152 * HOUR },
  { fileName: "old_photo_restore.png", mediaType: "image", result: "fake", confidence: 0.783, costMs: 1240, algorithmId: "alg-face-image", offsetMs: 168 * HOUR },
];

export const mockDetections: DetectionRecord[] = recordSeed.map(
  (item, index) => {
    const algorithm = mockAlgorithms.find((a) => a.id === item.algorithmId)!;
    return {
      id: `det_${String(1001 + index)}`,
      fileName: item.fileName,
      mediaType: item.mediaType,
      mediaUrl:
        item.mediaType === "image"
          ? placeholderImage(item.fileName, "#4f46e5", "#8b5cf6")
          : "",
      thumbnailUrl:
        item.mediaType === "image"
          ? placeholderImage(item.fileName, "#4f46e5", "#8b5cf6")
          : placeholderImage("视频帧预览", "#0ea5e9", "#4f46e5"),
      algorithmId: item.algorithmId,
      algorithmName: algorithm.name,
      result: item.result,
      confidence: item.confidence,
      costMs: item.costMs,
      createdAt: iso(item.offsetMs),
    };
  }
);

export const mockArticles: Article[] = [
  {
    id: "art_01",
    title: "如何识别 AI 换脸图像：五个实用检查点",
    summary:
      "从光照一致性、边缘伪影、频域特征等角度，快速判断一张人像照片是否存在伪造痕迹。",
    category: "检测指南",
    tags: ["换脸", "图像检测", "入门"],
    content:
      "# 如何识别 AI 换脸图像\n\nAI 换脸生成的图像往往在细节处留下痕迹，可以从以下五个方面入手：\n\n1. **光照一致性**：面部光线的方向是否与背景一致。\n2. **边缘伪影**：发丝、耳廓、下颌线附近是否出现不自然的过渡。\n3. **瞳孔与反射**：双眼高光位置是否合理。\n4. **牙齿纹理**：生成模型对牙齿细节的还原通常较弱。\n5. **频域特征**：上采样过程会在高频区域留下规律性伪影。\n\n> 以上方法只能作为初步判断，最终结论仍需依赖检测模型。",
    status: "published",
    createdAt: iso(20 * DAY),
    updatedAt: iso(2 * DAY),
  },
  {
    id: "art_02",
    title: "视频深度伪造检测的时序一致性方法",
    summary: "介绍基于帧间光流与时序注意力机制的深度伪造检测思路与工程实践。",
    category: "技术解析",
    tags: ["深度伪造", "视频检测", "时序建模"],
    content:
      "# 视频深度伪造检测\n\n单个视频帧可能看起来毫无破绽，但伪造视频在**帧与帧之间**往往难以保持物理一致。\n\n## 核心思路\n\n- 提取相邻帧的光流特征\n- 使用时序注意力聚合局部异常\n- 对可疑片段给出定位结果\n\n```python\nframes = extract_frames(video, fps=8)\nfeatures = flow_encoder(frames)\nscore = temporal_attention(features)\n```\n\n检测结果建议以片段维度呈现，便于人工复核。",
    status: "published",
    createdAt: iso(16 * DAY),
    updatedAt: iso(4 * DAY),
  },
  {
    id: "art_03",
    title: "检测阈值应该如何设置",
    summary: "阈值直接影响误报与漏报的平衡，本文给出面向不同业务的调参建议。",
    category: "运维手册",
    tags: ["阈值", "调参", "误报"],
    content:
      "# 检测阈值设置指南\n\n阈值越高，判定为伪造的门槛越高，**误报更少但漏报更多**。\n\n| 业务场景 | 建议阈值 | 说明 |\n| --- | --- | --- |\n| 内容审核 | 0.55 - 0.65 | 偏保守，优先召回 |\n| 身份核验 | 0.75 - 0.85 | 优先准确率 |\n| 舆情监控 | 0.60 - 0.70 | 平衡策略 |\n\n调整阈值后建议观察一周的误报率变化。",
    status: "published",
    createdAt: iso(12 * DAY),
    updatedAt: iso(6 * DAY),
  },
  {
    id: "art_04",
    title: "常见伪造类型与特征对照表",
    summary: "换脸、语音驱动、表情重演三类伪造方式的典型特征与检测要点。",
    category: "知识科普",
    tags: ["伪造类型", "特征"],
    content:
      "# 常见伪造类型\n\n- **换脸（Face Swap）**：身份替换，边界伪影明显。\n- **表情重演（Face Reenactment）**：表情迁移，肌肉运动不自然。\n- **语音驱动（Talking Head）**：唇形与语音对齐但牙齿细节模糊。\n\n检测时需要针对不同伪造类型选择对应的模型。",
    status: "published",
    createdAt: iso(9 * DAY),
    updatedAt: iso(7 * DAY),
  },
  {
    id: "art_05",
    title: "上传图片的最佳实践",
    summary: "分辨率、压缩与格式选择对检测结果的影响，以及推荐的预处理流程。",
    category: "使用帮助",
    tags: ["上传", "预处理"],
    content:
      "# 上传图片最佳实践\n\n- 优先使用原始分辨率的 JPEG / PNG\n- 避免二次截图与过度压缩\n- 单张图片不超过 5MB\n- 视频建议码率不低于 2Mbps\n\n清晰的输入是准确检测的前提。",
    status: "draft",
    createdAt: iso(5 * DAY),
    updatedAt: iso(1 * DAY),
  },
  {
    id: "art_06",
    title: "检测报告字段说明",
    summary: "解读检测报告中的置信度、耗时、算法版本等字段含义。",
    category: "使用帮助",
    tags: ["报告", "字段"],
    content:
      "# 检测报告字段说明\n\n| 字段 | 含义 |\n| --- | --- |\n| 结果 | 真实 / 伪造 |\n| 置信度 | 模型输出的伪造概率 |\n| 耗时 | 端到端检测时间 |\n| 算法版本 | 产生结论的模型版本 |\n\n报告仅作辅助判断，请结合人工复核。",
    status: "draft",
    createdAt: iso(3 * DAY),
    updatedAt: iso(12 * HOUR),
  },
  {
    id: "art_07",
    title: "为什么需要多算法交叉验证",
    summary: "单一模型存在盲区，多算法融合可以显著降低漏报率。",
    category: "技术解析",
    tags: ["多算法", "交叉验证"],
    content:
      "# 多算法交叉验证\n\n不同模型在不同伪造类型上的表现差异明显：\n\n1. 图像模型擅长频域伪影\n2. 视频模型擅长时序不一致\n3. 融合策略可采用加权投票\n\n建议对高风险场景启用双模型复核。",
    status: "published",
    createdAt: iso(30 * DAY),
    updatedAt: iso(15 * DAY),
  },
  {
    id: "art_08",
    title: "2026 年深度伪造技术趋势观察",
    summary: "生成模型能力快速演进，检测侧面临的挑战与应对方向。",
    category: "行业观察",
    tags: ["趋势", "行业"],
    content:
      "# 2026 年趋势观察\n\n- 生成质量持续提升，肉眼辨别难度加大\n- 实时视频伪造开始规模化出现\n- 检测模型需要持续增量训练\n- 合规与溯源机制逐步完善",
    status: "draft",
    createdAt: iso(2 * DAY),
    updatedAt: iso(6 * HOUR),
  },
];

const trend7d = [
  { date: toDateKey(6), total: 128, fake: 43 },
  { date: toDateKey(5), total: 156, fake: 58 },
  { date: toDateKey(4), total: 142, fake: 49 },
  { date: toDateKey(3), total: 189, fake: 72 },
  { date: toDateKey(2), total: 204, fake: 81 },
  { date: toDateKey(1), total: 176, fake: 64 },
  { date: toDateKey(0), total: 96, fake: 31 },
];

const trend30d = [
  ...Array.from({ length: 23 }).map((_, index) => {
    const total = 110 + ((index * 37) % 95);
    return {
      date: toDateKey(29 - index),
      total,
      fake: Math.round(total * (0.3 + ((index * 7) % 9) / 100)),
    };
  }),
  ...trend7d,
];

export function getAnalyticsSummary(range: "7d" | "30d"): AnalyticsSummary {
  const trend = range === "7d" ? trend7d : trend30d;
  const totalCount = trend.reduce((sum, item) => sum + item.total, 0);
  const fakeCount = trend.reduce((sum, item) => sum + item.fake, 0);

  return {
    totalCount,
    todayCount: trend[trend.length - 1]?.total ?? 0,
    fakeRate: totalCount ? fakeCount / totalCount : 0,
    avgConfidence: 0.916,
    trend,
    distribution: [
      { result: "real", count: totalCount - fakeCount },
      { result: "fake", count: fakeCount },
    ],
    byAlgorithm: [
      {
        algorithmId: "alg-face-image",
        name: "人脸图像伪造检测",
        count: Math.round(totalCount * 0.58),
      },
      {
        algorithmId: "alg-video-deepfake",
        name: "视频深度伪造检测",
        count: Math.round(totalCount * 0.42),
      },
    ],
  };
}

export const articleCategories = [
  "检测指南",
  "技术解析",
  "知识科普",
  "使用帮助",
  "运维手册",
  "行业观察",
];
