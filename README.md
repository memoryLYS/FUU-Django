# 实验室样品管理系统（Lab Sample Management System）

基于 Django 的实验室样品管理系统，数据模型直接对应你的 Excel 台账
（`test.xlsx`）。支持**角色登录**、**带色列精确查询/无色列模糊查询**、
**样品入库/出库登记（出库扫码改 Location）**、Excel 导入导出、MySQL 存储。

技术栈：**Python 3.7 + Django 3.2.18 + MySQL 8.0.3 + openpyxl**。

## 功能

- **登录（区分角色）**
  - **管理员**：可对个人操作账号进行 新增 / 修改 / 删除，并拥有全部样品功能。
  - **个人**：仅可对样品进行操作和管理（查询、增删改、出入库、导出），无权访问账号管理。
- **精确 / 模糊查询**：依据 Excel 表头是否带填充色自动划分——
  - 🟡 **带填充色列（精确匹配）**：`Project、Stage、SKU、SN、Location、Operator、Date`
  - ⬜ **无色列（模糊匹配）**：`CFG、DUT、Source、Remark`
- **入库登记**：扫描 / 输入 SN 将样品登记为在库，可带位置；支持连续扫描。
- **出库登记**：扫描 SN 后**自动弹出该样品的全部信息**，并弹出 **Location 选择**，
  确认后更新 MySQL 中的位置与状态（在库→出库），生成出入库流水。
- **出入库流水**：完整记录每次入/出库的操作人、原位置、目标位置、时间。
- **看板**：样品总数、在库/出库数、按阶段/项目/位置的分布、最近录入。
- **Excel 导出**：支持按当前查询条件导出（含状态列）。
- **Excel 导入**：页面上传 `.xlsx`，以 SN 为主键，可自动更新已存在记录。
- **管理后台**：Django Admin（`/admin/`）。

## 数据模型（对应 Excel 列 + 系统字段）

| Excel 列 | 模型字段 | 查询方式 | 说明 |
|---|---|---|---|
| Project | Sample.project（FK→Project） | 🟡 精确 | 项目，独立表，可含多个样品 |
| Stage | Sample.stage | 🟡 精确 | 阶段（DVT/EVT/ORT/ORT1/ORT6/PR/MP/其他） |
| SKU | sku | 🟡 精确 | 物料号 |
| CFG | cfg | ⬜ 模糊 | 配置 |
| DUT | dut | ⬜ 模糊 | 被测件 |
| SN | sn（唯一） | 🟡 精确 | 序列号，导入/出库主键 |
| Location | location | 🟡 精确 | 存放位置（出库时可改） |
| Source | source | ⬜ 模糊 | 来源 |
| Operator | operator | 🟡 精确 | 操作员 |
| Date | date | 🟡 精确 | 日期（留空默认当天） |
| Remark | remark | ⬜ 模糊 | 备注 |
| （系统） | status | — | 库存状态：在库 / 出库 |
| （系统） | StockLog | — | 出入库流水表 |

## 环境要求与配置

- Python 3.7、Django 3.2.18、MySQL 8.0.3
- 依赖：`pip install -r requirements.txt`（含 `mysqlclient`）

数据库连接参数通过环境变量配置（默认值如下）：

| 环境变量 | 默认值 | 说明 |
|---|---|---|
| `DB_ENGINE` | `mysql` | `mysql`=MySQL，`sqlite`=本地 SQLite（快速试用） |
| `DB_NAME` | `lab_samples` | 库名 |
| `DB_USER` | `root` | 用户名 |
| `DB_PASSWORD` | （空） | 密码 |
| `DB_HOST` | `127.0.0.1` | 主机 |
| `DB_PORT` | `3306` | 端口 |

## 快速开始

```bash
# 1. 进入项目目录
cd lab_sample_system

# 2. 安装依赖（建议虚拟环境）
python3 -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 3. 配置 MySQL 连接（如与默认不同）
export DB_NAME=lab_samples
export DB_USER=root
export DB_PASSWORD=你的密码

# 4. 建表
python manage.py migrate

# 5.（可选）从 Excel 导入初始样品
python manage.py import_samples test.xlsx

# 6. 创建超级管理员（用于 /admin/ 及管理员身份）
python manage.py createsuperuser

# 7. 启动
python manage.py runserver
# 访问 http://127.0.0.1:8000/
```

> 登录演示：管理员用 `createsuperuser` 创建的账号选择「管理员」身份登录；
> 个人账号由管理员在「账号管理」中新增，选择「个人」身份登录。

## Excel 导入两种方式

1. **命令行**：`python manage.py import_samples test.xlsx`
2. **网页**：登录后访问「导入」页面上传（默认以 SN 更新已有记录）

支持列头（中英文均可）：`Project/项目`、`Stage/阶段`、`SKU`、`CFG/配置`、
`DUT/被测件`、`SN/序列号`、`Location/位置/实验室`、`Source/来源`、
`Operator/操作员`、`Date/日期`、`Remark/备注`。

## 出库流程说明（需求第 5 条）

1. 进入「出库登记」，扫描枪扫入 SN（或手输）后按回车。
2. 页面自动弹出 Bootstrap 弹窗，展示该 SN 的**全部信息**（项目/阶段/SKU/CFG/DUT/SN/
   当前 Location/来源/操作员/日期/状态/备注）。
3. 弹窗内提供 **Location 下拉选择**，选好出库后的位置。
4. 点击「确认出库」→ 更新 MySQL 中该样品的 `location` 与 `status=出库`，
   并写入一条出库流水。

## 目录结构

```
lab_sample_system/
├── manage.py
├── requirements.txt
├── config/            # Django 配置（settings/urls/wsgi，含 MySQL）
├── samples/           # 样品管理应用
│   ├── models.py      # User / Project / Sample / StockLog
│   ├── views.py       # 登录权限、查询、出入库、用户管理、导入导出
│   ├── forms.py       # 登录、账号、样品、查询、入库、出库表单
│   ├── excel_io.py    # Excel 解析/导出
│   ├── admin.py
│   ├── urls.py
│   ├── management/commands/import_samples.py
│   └── templates/samples/   # 页面模板（含出库弹窗）
└── static/
```

## 安全提示（上线前必改）

- `config/settings.py` 中 `SECRET_KEY` 为演示值，生产环境必须替换。
- `DEBUG` 部署时应改为 `False`，并收紧 `ALLOWED_HOSTS`。
- 本系统已内置账号/角色鉴权；如需更细粒度，可基于 `request.user.role` 扩展。
