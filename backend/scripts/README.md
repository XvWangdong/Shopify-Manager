# backend/scripts

后端运维/初始化脚本目录。脚本均通过真实 HTTP API 操作数据，不直接写库，保证业务规则、审计、事件与幂等键生效。

## 文件

- `README.md`：本目录说明
- `seed_product_demo.py`：商品域演示数据初始化脚本（幂等，可重复运行）。通过 `/api/v1` 接口写入：3 个站点（US01/UK01/DE01）、SEO 配置、抓取模板、Meta/卖家精灵抓取任务与候选、尽调→商品库、手动上传商品、素材上传与登记、素材生成任务与人工选用、站点化详情页草稿/检查/发布、Listing 上架/审批/驳回/下架。

## 用法

在 WSL Docker 栈已启动、API 可通过 `http://127.0.0.1:8080` 访问时执行：

```powershell
python backend/scripts/seed_product_demo.py --base-url http://127.0.0.1:8080/api/v1
```

或在 WSL 中将脚本拷入 `backend` 容器执行（脚本仅使用 Python 标准库）：

```bash
docker exec -i shopify-manager-backend-1 python - < backend/scripts/seed_product_demo.py
```

说明：脚本使用固定 `Idempotency-Key` 与名称/SKU 查找实现幂等；重复执行会跳过已存在的数据，不会重复创建站点、商品或素材。

## 子目录

当前无子目录。
