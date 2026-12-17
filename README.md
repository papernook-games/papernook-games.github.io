# GitHubPrivacy — Papernook Games 法律页面站点

一个仓库托管**所有游戏**的隐私政策、服务条款和 `app-ads.txt`，部署在 GitHub Pages：
`https://papernook-games.github.io`。

- 站点是**发行商级别**的：`/privacy/`、`/terms/` 是全工作室总政策，**每款游戏一个子路径**。
- `app-ads.txt` **只有一份**，永远在根目录（AdMob 只认 developer website 的根）。新增游戏**不需要**动它。
- `docs/` 是生成产物，直接推 GitHub，不要手改。**目录名必须是 `docs`**——GitHub Pages
  从分支发布时只允许根目录 `/` 或 `/docs` 两种，所以生成物放在 `docs/`，Pages 的
  Source 就是 `main` + `/docs`，仓库根目录的 `content/`、`build.py` 不会被公开。

## 目录

```
GitHubPrivacy/
├─ content/
│  ├─ studio.json          # 工作室名、地址、邮箱、域名、AdMob publisher id、生效日期
│  ├─ apps/
│  │  ├─ jelly-pop-seats.json
│  │  └─ paperbrawl.json   # 新增游戏 = 复制一个 json 改内容
│  ├─ privacy.md           # 隐私政策正文（所有游戏共用，含占位符）
│  └─ terms.md             # 服务条款正文（所有游戏共用）
├─ build.py                # 生成 docs/
├─ deploy.ps1              # 构建 + 提交 + 推送（会提示输入 GitHub token）
└─ docs/                   # 生成结果（提交进 git，Pages 直接托管）
```

## 日常操作

改完文案或加了游戏之后：

```powershell
cd D:\Dev2\GitHubPrivacy
python build.py      # 只生成，不推送；可以先打开 docs\index.html 看效果
.\deploy.ps1         # 构建 + commit + push，回车时按提示粘贴 GitHub token
```

`deploy.ps1` 需要一个有 `repo` 权限的 GitHub Personal Access Token（classic）：
GitHub → Settings → Developer settings → Personal access tokens → Tokens (classic) → Generate new token，
勾 `repo`，有效期自选。token 只在这条命令里用一次，不会写进 `.git/config`。

## 新增一款游戏

1. 复制 `content/apps/jelly-pop-seats.json` 为 `content/apps/<slug>.json`，改：
   - `slug`（URL 用，小写连字符，**上线后不要再改**）
   - `name`、`package`、`genre`、`status`（`live` / `in-development`）
   - `ads`：`admob` / `applovin` / `wechat` 用了哪个就 `true`
   - `iap`、`analytics`、`analytics_default`（`off` = 应用内默认关，`on` = 默认开）
   - `virtual_items`：这个游戏的虚拟物品描述（条款 §3 会用它）
2. `python build.py` → `.\deploy.ps1`。
3. 生成的新地址：
   - 商店里填的隐私政策：`https://papernook-games.github.io/apps/<slug>/privacy/`
   - 应用内条款：`https://papernook-games.github.io/apps/<slug>/terms/`
4. 把这两个地址写进该游戏的 `game.config.json`（`legal.privacyUrl` / `legal.termsUrl`）。
5. AdMob：AdMob 的 developer website **不用改**（还是 `https://papernook-games.github.io`），
   新应用的 app-ads.txt 校验会自动走同一份文件。

## 地址一览

| 地址 | 内容 |
|---|---|
| `/` | 工作室首页，列出所有游戏 |
| `/privacy/` | 总隐私政策（发行商级别，指向各游戏页） |
| `/terms/` | 总服务条款 |
| `/apps/<slug>/` | 单游戏页（名称、包名、法务与支持入口） |
| `/apps/<slug>/privacy/` | **该游戏的隐私政策（提交商店用这个）** |
| `/apps/<slug>/terms/` | 该游戏的服务条款 |
| `/app-ads.txt`、`/.well-known/app-ads.txt` | AdMob 授权卖方，唯一一份 |
| `/sitemap.xml`、`/robots.txt` | 搜索引擎用 |

## 合规要点（别踩）

- **URL 一旦提交到 Play Console 就不能失效。** 改 slug 等于换 URL，已上架的应用会指向 404，
  所以 `slug` 定下来就别动；确需改名就保留旧路径做跳转。
- **一款应用一个政策 URL。** 每款游戏用 `/apps/<slug>/privacy/`，页面上写明应用名和包名，
  审核时不会因为"政策里讲的是别的游戏"被打回。
- **app-ads.txt 只放根目录。** 放进 `/apps/...` 无效；`/.well-known/app-ads.txt` 是兼容路径，
  `.nojekyll` 必须存在，否则 GitHub Pages 的 Jekyll 会忽略点目录。
- **兜底**：`/privacy/`、`/terms/` 一直保留（已上架包里可能还链着它们），不要删。
- 新增/变更数据处理方式（新加 SDK、加 ATT、加订阅）时，同步改 `content/privacy.md` 和对应
  `apps/*.json` 的 `ads` / `analytics` 字段，并更新 `studio.json` 的 `effective_date`；
  商店的 Data safety 表要跟着改。
- EEA/英国/瑞士：AdMob → Privacy & messaging 里要发布 **EEA 消息**；美国州（CCPA/CPRA）
  要单独发布 **US states 消息**。两者都不发，等于应用里没有同意入口。
- 若以后换自有域名：先在新域名根目录放一份同样的 `app-ads.txt`，在 AdMob 重新校验，
  再去 Play Console 逐个改隐私政策 URL，最后才停用 `github.io`。

## 当前状态

| 游戏 | 包名 | 政策地址 | 状态 |
|---|---|---|---|
| Jelly Pop Seats | `com.papernook.jellypopseat` | `/apps/jelly-pop-seats/privacy/` | 即将上架 |
| PaperBrawl | `com.papernook.paperbrawl` | `/apps/paperbrawl/privacy/` | 开发中 |

PaperBrawl 上线前待确认：

- `ProjectSettings.asset` 里 `companyName` 还是 `Indie`、`applicationIdentifier` 为空 —— 打包前必须设成
  `com.papernook.paperbrawl` 和 `Papernook Games`，否则政策页写的包名和安装包对不上。
- `monetization.json` 里 `analytics.privacy.enabledByDefault` 是 `true`（页面当前按"默认开、可关"描述）。
  若要按 Jelly Pop Seats 的做法改成"默认关"，把它改成 `false` 并同步把
  `content/apps/paperbrawl.json` 的 `analytics_default` 改成 `off`。
