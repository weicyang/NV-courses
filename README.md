# NVIDIA DLI 课程地图

把 NVIDIA 深度学习培训中心（DLI）的课程整理成静态站点：56 门官方目录课程、15 项 DLI 认证与 7 条培训路径、9 个课程分类，每门课程一个独立详情页；另附 69 门目录外课程。

## 结构

- `index.html` — 首页：DLI 学习路径、课程分类导航、搜索筛选、全部课程、选课路线、目录外课程（按类型子标签切换）、数据说明，并可导出课程清单 Excel
- `data/learning_paths.json` — NVIDIA 官网认证学习路径（助理级 / 专业级）与按主题划分的培训路径、课程编号清单及 Academy 官方外链，DLI 课程构建时映射到本站课程详情页
- `data/cert_details.json` — 15 项认证的中文详情（英文名释义 / 考试时长 / 价格 / 题量 / 语言 / 建议基础 / 适合人群 / 考点权重与逐考点知识范围 / 推荐培训与延伸阅读链接 / 有效期），整理摘译自 NVIDIA 官方英文认证页；首页点击路径名称或认证价格按钮弹出可拖拽详情面板
- `courses/<code>.html` — 课程详情页（课程介绍 / 学习目标 / 主题 / 大纲 / 先修要求 / 版本与官方链接 / 来源说明），官方目录课程与目录外课程各有一页；页头附 NVIDIA 官方课程页链接（简中 / 英文 / 繁体）
- `downloads/nv-dli-courses.xlsx` — 课程清单 Excel：分类、简介、本站详情页与 NVIDIA 官方页双链接
- `downloads/nvidia-training-course-catalog.pdf` — NVIDIA 官方培训课程目录（2026 年 10 月，英文，23 页；页面不再挂链接，仅作存档与译文依据）
- `downloads/nvidia-training-course-catalog-zh.pdf` — 上述课程目录的中文译本（24 页，89 个条目全译，含译注；以英文原版为准）
- `downloads/nvidia-training-system-overview-zh.pdf` — 课程体系解读（DLI 与 Academy 的背景与课程类型对比、官方课程目录分类与平台对应、15 条认证路径按备考课程平台分类；2026-12 整理）
- `data/courses.json` — 官方目录课程数据（由 `tools/build_data.py` 从官方数据构建）
- `data/extra_courses.json` — 目录外课程数据（69 门，含官方中文与英文摘译说明）
- `data/extra_details.json` — 目录外课程中文正文（课程介绍、目标、主题、大纲、先修要求）
- `tools/extra_meta.json`、`tools/extra_cache/` — 目录外课程的官方 API 元数据快照
- `tools/` — 数据抓取、解析与站点生成脚本
- `assets/site.css`、`assets/site.js` — 样式与交互（主题切换、搜索筛选、目录高亮、目录外类型切换、可拖拽认证详情面板）
- `exam.html` — 在线做题页（练习模式）：1874 题全中文，即时判分 / 解析 / 收藏 / 错题本 / 进度 / 筛选搜索
- `assets/exam.css`、`assets/exam.js` — 做题页样式（暖纸 + NVIDIA 绿）与原生 JS 练习引擎（localStorage 持久化）
- `data/exam.json` — 题库完整数据（1874 题，单文件）；`data/exam_index.json` + `data/exam/<cert>.json` — 按认证拆分的懒加载版本（做题页实际加载）
- `tools/build_exam.py` — 从 `D:\exam\NV-AI应用考题库\中文分类题库` 构建做题数据（可用 `NV_BANK` 环境变量或首个参数覆盖题库路径）

## 本地预览

```bash
python -m http.server 8000
# 打开 http://localhost:8000/
```

## 重新构建

```bash
python tools/build_data.py   # 需要 tools/cache/ 中的官方 API 缓存
python tools/build_site.py
python tools/build_excel.py  # 重新生成 downloads/nv-dli-courses.xlsx
python tools/build_exam.py   # 重新生成 data/exam.json + data/exam/*.json（需访问题库源目录）
```

## 在线做题（练习模式）

`exam.html`（线上 `/NV-courses/exam.html`）从首页顶部导航「在线做题」与 hero 快捷链接进入。首版为**练习模式**：

- 单选即点即判、多选「提交本题」后判分；答对绿、答错红并高亮正确项；有解析则展示，无解析显示「本题暂无解析，正确答案已高亮」（不编造）。
- 开放题「显示参考要点」后自评「已掌握 / 待复习」，待复习自动入错题本。
- 收藏 ★、错题本（答错自动收入、重答正确自动移出）、题号导航网格、总进度与正确率、上一题 / 下一题。
- 筛选：级别 / 认证 / 主题（12 类）/ 题型 + 关键词搜索（`/` 聚焦、`Esc` 清空）；快捷键 `1–5` 选项、`←/→` 翻题、`Enter` 提交、`B` 收藏。
- 进度 / 收藏 / 错题本存于浏览器 localStorage，刷新后保留；支持深色模式与移动端布局。
- **限时模拟考模式留待后续**。

题库源为社区回忆·模拟题（非官方），中文翻译与解析回填脚本见题库工程 `D:\exam\NV-AI应用考题库`（`extract_remaining.py` / `assemble_remaining.py` / `backfill_align.py` / `backfill_insert.py` / `verify_zh.py`）。页面顶部常驻免责声明：仅供学习参考，不代表 NVIDIA 官方考题，版权归原作者/来源站点所有。

## 部署

GitHub Pages：Settings → Pages → Build and deployment → Deploy from a branch → `main` / `(root)`。

## 内容说明

- 官方中文：38 门课程直接整理官方简体中文内容
- 英文摘译：15 门仅有英文官方页的课程由本站摘译并标注
- 页面待完善：2 门官方页面仍为占位内容
- 已下架：1 门课程保留存档页
- 版本合并：11 组讲师工作坊（C-）与在线自主（S-）合并为一页对比
- 目录外课程：69 门课程未列入官方目录、不进站内搜索索引，仅直链可达，单独列于选课路线之后；每门课程均有站内中文详情页（官方中文或英文摘译）
- DLI 学习路径：15 项认证（助理级 7、专业级 8）与 7 条按主题划分的培训路径；DLI 课程链接至本站详情页，Academy 课程直链官网，官网有但本站未收录的课程会在路径行标注

本站为非官方课程导览，课程版权归 NVIDIA 所有；价格、时长与证书以官方页面为准。
