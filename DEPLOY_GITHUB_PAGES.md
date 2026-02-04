# GitHub Pages（零服务器）部署指南

本项目包含两部分：
- **公开作品集（静态站）**：发布到 GitHub Pages，任何人可访问
- **后台维护（本地 Admin）**：仅本地运行 Flask，用来编辑内容并导出静态数据

## 1. 本地维护内容（Admin）
1) 启动本地服务：
   - `python app.py`
2) 打开后台：
   - `http://127.0.0.1:5000/admin`
3) 编辑 Timeline / Gallery / WeChat，保存后刷新确认无误

## 2. 导出静态站（生成 docs/）
在项目根目录执行：
- `python tools/export_static.py --out-dir docs`

导出结果：
- `docs/index.html`：公开作品集首页
- `docs/data.json`：公开作品集数据（从数据库导出，已按 Journey 时间排序）
- `docs/static/uploads/`：图片资源
- `docs/admin/index.html`：静态站里的占位页（提示 Admin 仅本地可用）

## 3. 发布到 GitHub Pages（免费）
1) 新建 GitHub 仓库，把整个项目推上去（包含 `docs/`）
2) 在 GitHub 仓库页面进入：
   - Settings → Pages
3) 配置：
   - Source: Deploy from a branch
   - Branch: `main`（或你的默认分支）
   - Folder: `/docs`
4) 保存后等待 GitHub Pages 构建完成，即可获得公开访问链接

## 4. 更新作品集内容（推荐工作流）
每次更新：
1) 本地进 Admin 修改内容
2) 执行导出：
   - `python tools/export_static.py --out-dir docs`
3) 提交并推送 `docs/` 变更到 GitHub
4) GitHub Pages 自动刷新线上展示内容

## 说明
- 静态站不会公开 Admin 的真实编辑能力（无需后端、零运维、零费用）
- Admin 仍完整保留在本地，避免暴露到公网

