# CultureMate MVP

CultureMate 是一个通过“母语 + 学习语言 + 兴趣”寻找互补文化交流伙伴的 Web MVP，按 `Social_Product_PRD_MVP_v1.0.docx` 的 **PRD 02** 实现。

核心闭环：

> 注册 / 登录 → 设置语言资料 → 发现互补用户 → 发送伙伴邀请 → 对方接受或拒绝 → 双方看到 Partner 关系

本项目面向计算机科学本科实习展示，重点覆盖关系数据库建模、多对多语言关系、规则匹配、状态流转、身份权限、自动化测试和可复现运行环境。

## 已实现功能

- 账号注册、登录、退出；密码使用安全哈希保存。
- 创建和更新昵称、简介、兴趣标签。
- 至少设置一种母语和一种学习语言；拦截同一种语言重复分类。
- 规则匹配：优先展示“对方母语 = 我的学习语言，且对方学习语言 = 我的母语”的用户。
- 按对方 Native / Learning 语言筛选候选人。
- 查看公开用户资料、语言信息、兴趣和匹配原因。
- 发送伙伴邀请；拦截自我邀请、同向或反向重复待处理邀请。
- 只有邀请接收者可以接受或拒绝。
- 接受后双方伙伴列表都出现对方；未经接受不会建立关系。
- 拒绝后允许任一方重新发起邀请，但数据库仍只保留一个用户对关系。
- CSRF、服务端输入校验、HttpOnly / SameSite Cookie、请求大小限制和友好错误页。
- 响应式中文页面，可在电脑和手机浏览器中使用。
- 4 个演示用户、互补语言资料、一条已接受关系和一条待处理邀请。
- 16 项自动化测试。

## 技术栈

- Python 3.13
- Flask 3.1 + Jinja
- Flask-SQLAlchemy 3.1 + SQLite
- HTML + CSS
- pytest 8.4
- Git

## 目录结构

```text
02_CultureMate_MVP/
├─ run.py
├─ requirements.txt
├─ culturemate/
│  ├─ __init__.py          # App Factory、配置和错误处理
│  ├─ auth.py              # 注册、登录、退出
│  ├─ models.py            # User / Language / UserLanguage / PartnerRequest
│  ├─ main.py              # 资料、发现、邀请和伙伴流程
│  ├─ commands.py          # 演示数据
│  ├─ utils.py             # CSRF、登录保护和输入工具
│  ├─ templates/
│  └─ static/
├─ tests/
├─ scripts/
│  ├─ setup_e_drive.ps1
│  ├─ run_e_drive.ps1
│  └─ test_e_drive.ps1
├─ docs/
│  ├─ ACCEPTANCE_TESTS.md
│  └─ screenshots/
└─ instance/               # SQLite 数据库，不提交 Git
```

## 在 E 盘准备环境

PowerShell 中执行：

```powershell
cd E:\Internship_Projects\02_CultureMate_MVP
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup_e_drive.ps1
```

脚本会拒绝在非 E 盘目录运行，并将所有新增环境内容放在项目内部：

- `.venv/`：Python 虚拟环境
- `.cache/pip/`：pip 缓存
- `.cache/pycache/`：Python 字节码
- `.tmp/`：临时文件
- `instance/culturemate.db`：SQLite 数据库

当前电脑默认使用 `D:\Python313\python.exe` 创建虚拟环境。其他电脑可以指定 Python：

```powershell
.\scripts\setup_e_drive.ps1 -PythonExecutable "E:\Python313\python.exe"
```

## 电脑本地启动

首次使用建议写入演示数据：

```powershell
.\scripts\run_e_drive.ps1 -SeedDemo
```

以后直接运行：

```powershell
.\scripts\run_e_drive.ps1
```

浏览器打开 <http://127.0.0.1:5001>。

## 手机端访问

电脑和手机连接同一个可信 Wi-Fi，然后运行：

```powershell
.\scripts\run_e_drive.ps1 -Lan
```

运行 `ipconfig` 找到电脑 Wi-Fi 的 IPv4 地址，例如 `192.168.1.105`，手机访问：

```text
http://192.168.1.105:5001
```

Windows 防火墙弹窗只允许“专用网络”。不要在公共 Wi-Fi 上开放服务。

## 演示账号

密码统一为 `Demo123!`。

| 用户名 | 昵称 | 母语 | 学习语言 | 演示状态 |
|---|---|---|---|---|
| `xiaoyu` | 小雨 | 中文 | 英语 | 与 Emma 已是伙伴；收到 Haru 邀请 |
| `emma` | Emma | 英语 | 中文 | 与小雨精确互补 |
| `haru` | Haru | 日语 | 中文、英语 | 已向小雨发出邀请 |
| `amir` | Amir | 马来语、英语 | 中文 | 可发现候选人 |

## 自动化测试

```powershell
.\scripts\test_e_drive.ps1
```

当前基线：`16 passed`。测试覆盖账号安全、语言资料、互补排序、筛选、邀请状态、权限、重复关系和演示数据。

手工验收见 [docs/ACCEPTANCE_TESTS.md](docs/ACCEPTANCE_TESTS.md)。

## 数据模型

```mermaid
erDiagram
    USER ||--o{ USER_LANGUAGE : configures
    LANGUAGE ||--o{ USER_LANGUAGE : classifies
    USER ||--o{ PARTNER_REQUEST : sends
    USER ||--o{ PARTNER_REQUEST : receives
    USER {
        int id PK
        string username UK
        string email UK
        string password_hash
        string display_name
        string bio
        string interests
    }
    LANGUAGE {
        int id PK
        string code UK
        string name_zh
        string name_en
    }
    USER_LANGUAGE {
        int id PK
        int user_id FK
        int language_id FK
        string type
        string level
    }
    PARTNER_REQUEST {
        int id PK
        int sender_id FK
        int receiver_id FK
        int pair_low_id
        int pair_high_id
        string status
        string message
    }
```

`pair_low_id + pair_high_id` 具有唯一约束，因此 A→B 与 B→A 不会生成两条互相冲突的关系记录。

## 规则匹配说明

当前版本不宣称使用 AI。精确互补条件为：

```text
候选人的 Native ∩ 我的 Learning ≠ 空
并且
候选人的 Learning ∩ 我的 Native ≠ 空
```

满足两项的用户优先展示；其他资料完整的用户仍可浏览，避免规则过窄。兴趣只用于资料展示，不参与虚假的“智能评分”。

## 主要路由

| Method | Route | 用途 |
|---|---|---|
| GET / POST | `/auth/register` | 注册 |
| GET / POST | `/auth/login` | 登录 |
| GET / POST | `/profile` | 编辑个人与语言资料 |
| GET | `/partners/discover` | 发现和筛选候选伙伴 |
| GET | `/users/<id>` | 查看公开资料 |
| POST | `/users/<id>/invite` | 发送伙伴邀请 |
| GET | `/invitations` | 收到 / 发出的邀请 |
| POST | `/invitations/<id>/accept` | 接受邀请 |
| POST | `/invitations/<id>/reject` | 拒绝邀请 |
| GET | `/partners` | 已确认伙伴列表 |

## 安全与部署边界

- 所有状态变更使用 POST，并验证 CSRF Token。
- 密码只保存哈希，服务端校验所有输入。
- 只有邀请接收者可以处理邀请。
- 不收集证件、家庭住址、语音或视频数据。
- Flask 内置服务器仅用于本地和局域网演示。
- 互联网部署前应使用生产 WSGI、随机 `CULTUREMATE_SECRET_KEY`、HTTPS、PostgreSQL、限流、日志、备份和举报机制。

## 明确不进入本次 MVP 的功能

实时聊天、语音、视频、AI 纠错、课程与付费、教师认证、复杂推荐、打卡和内容审核后台均未加入。它们不影响“发现—邀请—确认伙伴”的实习验收闭环。

