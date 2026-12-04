# NVIDIA DLI 课程地图

把 NVIDIA 深度学习培训中心（DLI）的课程整理成静态站点：56 门官方目录课程、9 条学习路径，每门课程一个独立详情页；另附 69 门目录外课程。

## 结构

- `index.html` — 首页：学习路径导航、搜索筛选、全部课程、选课路线、目录外课程（按类型子标签切换）、数据说明，并可导出课程清单 Excel
- `courses/<code>.html` — 课程详情页（课程介绍 / 学习目标 / 主题 / 大纲 / 先修要求 / 版本与官方链接 / 来源说明），官方目录课程与目录外课程各有一页；页头附 NVIDIA 官方课程页链接（简中 / 英文 / 繁体）
- `downloads/nv-dli-courses.xlsx` — 课程清单 Excel：分类、简介、本站详情页与 NVIDIA 官方页双链接
- `data/courses.json` — 官方目录课程数据（由 `tools/build_data.py` 从官方数据构建）
- `data/extra_courses.json` — 目录外课程数据（69 门，含官方中文与英文摘译说明）
- `data/extra_details.json` — 目录外课程中文正文（课程介绍、目标、主题、大纲、先修要求）
- `tools/extra_meta.json`、`tools/extra_cache/` — 目录外课程的官方 API 元数据快照
- `tools/` — 数据抓取、解析与站点生成脚本
- `assets/site.css`、`assets/site.js` — 样式与交互（主题切换、搜索筛选、目录高亮、目录外类型切换）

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
```

## 部署

GitHub Pages：Settings → Pages → Build and deployment → Deploy from a branch → `main` / `(root)`。

## 内容说明

- 官方中文：38 门课程直接整理官方简体中文内容
- 英文摘译：15 门仅有英文官方页的课程由本站摘译并标注
- 页面待完善：2 门官方页面仍为占位内容
- 已下架：1 门课程保留存档页
- 版本合并：11 组讲师工作坊（C-）与在线自主（S-）合并为一页对比
- 目录外课程：69 门课程未列入官方目录、不进站内搜索索引，仅直链可达，单独列于选课路线之后；每门课程均有站内中文详情页（官方中文或英文摘译）

本站为非官方课程导览，课程版权归 NVIDIA 所有；价格、时长与证书以官方页面为准。
