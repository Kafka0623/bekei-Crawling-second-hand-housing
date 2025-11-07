## ⚠️ 安全提醒

本项目不会自动执行，所有抓取行为必须由用户手动运行。
请务必在 **本地** 或 **受控环境** 中执行，不要将代码部署到公共服务器或共享网络环境中。
请确保仅用于研究与分析目的，不要过度频繁访问，避免触发封禁或影响平台正常服务。

本项目用于批量采集贝壳找房二手房挂牌信息及房源详情信息。支持指定城市与区域，支持断点续跑与多 Cookie 防封机制，可用于城市房地产市场分析、房价估值建模等研究场景。

## 功能说明

| 组件 | 说明 |
|------|------|
| `fetch_listings.py` | 根据城市 + 区域，分页抓取挂牌房源列表 |
| `fetch_details_inplace.py` | 根据列表文件逐条补全详情页信息 |

项目特点：

- 自动保存 + 中断后续跑
- 自动检测封禁页面
- 多 Cookie / srcid 轮换，降低封号概率
- 可持续长期采集

---

## 环境要求

Python 版本：`3.8+`  
依赖库（如果未安装）：

```bash
pip install requests pandas beautifulsoup4
```
## 具体使用
按照需求与电脑cookie，在fetch_listings中修改如下字段:
```python
    CONFIG = {
        "city": "",
        "region": "",
        "cookies": {
            'lianjia_uuid': '',
            'lianjia_token': '',
            'security_ticket': '',
        },
        "srcid": ''
        }
```
按照需求与多开chorme得到的多个cookie，在fetch_details_inplace中修改如下字段:
```python
    CONFIG = {
    "city": "",
    "region": "",
}

# === Cookie + srcid 池（轮换使用） ===
COOKIES_POOL = [
    {
        'lianjia_uuid': '',
        'lianjia_token': '',
        'security_ticket': '',
        'srcid': ''
    },
    {
        'lianjia_uuid': '',
        'lianjia_token': '',
        'security_ticket': '',
        'srcid': ''
    },
    {
        'lianjia_uuid': '',
        'lianjia_token': '',
        'security_ticket': '',
        'srcid': ''
    }
]
```

## 免责声明
本项目仅用于研究、学习或个人数据分析，不得用于商业用途。
请在法律与对方网站允许范围内合理使用数据，对由此产生的风险和责任使用者自行承担