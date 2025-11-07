# fetch_details_inplace.py
import os
import time
import random
import pandas as pd
import requests
from bs4 import BeautifulSoup

# ======================================================
# 基础配置
# ======================================================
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

DATA_DIR = "data"
# 每个城市/区域维护独立断点记录文件
PROGRESS_FILE = os.path.join(DATA_DIR, f"{CONFIG['city']}_{CONFIG['region']}_progress.txt")


# ======================================================
# 字段定义
# ======================================================
DETAIL_KEYS = [
    # 基本属性
    "房屋户型", "户型结构", "所在楼层", "建筑面积", "套内面积",
    "建筑类型", "建筑结构", "房屋朝向", "装修情况", "梯户比例",
    "配备电梯", "楼层高度",
    # 交易属性
    "挂牌时间", "上次交易", "房屋年限", "交易权属", "房屋用途",
    "产权所属", "抵押信息", "房本备件",
    # 扩展属性
    "核心卖点", "小区介绍", "周边配套", "交通出行"
]

# ======================================================
# 工具函数
# ======================================================
def init_session(cookies):
    s = requests.Session()
    s.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept-Language': 'zh-CN,zh;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br'
    })
    s.cookies.update(cookies)
    s.srcid = cookies.get("srcid", "")
    return s


def get_params(session):
    """每次请求动态生成参数"""
    return {
        "_t": str(int(time.time() * 1000)),
        "srcid": getattr(session, "srcid", "")
    }


def detect_blocked(resp):
    if resp.status_code in [403, 418, 429]:
        return True
    text = resp.text
    block_keywords = ["本次访问已被拦截", "访问验证", "异常访问行为", "滑动验证", "访问受限"]
    if any(k in text for k in block_keywords):
        return True
    soup = BeautifulSoup(text, "html.parser")
    if not soup.select_one(".base .content") and not soup.select_one(".introContent"):
        return True
    return False


def ensure_detail_columns(df):
    for col in DETAIL_KEYS:
        if col not in df.columns:
            df[col] = ""
    return df


def row_needs_detail(row) -> bool:
    for col in DETAIL_KEYS:
        if col in row and isinstance(row[col], str) and row[col].strip() != "":
            return False
    return True


def atomic_save_csv(df, path):
    tmp = path + ".tmp"
    df.to_csv(tmp, index=False, encoding="utf_8_sig")
    os.replace(tmp, path)


def rotate_cookie(idx):
    """轮换到下一个 Cookie+srcid"""
    next_idx = (idx + 1) % len(COOKIES_POOL)
    print(f"🌀 Cookie 切换至第 {next_idx + 1} 个账号")
    return next_idx


# ======================================================
# 详情页解析
# ======================================================
def parse_detail_page(url, session):
    """抓取详情页"""
    time.sleep(random.uniform(1.0, 2.0))
    resp = session.get(url, params=get_params(session), timeout=10)
    if detect_blocked(resp):
        raise RuntimeError("BLOCKED")

    resp.encoding = 'utf-8'
    soup = BeautifulSoup(resp.text, 'html.parser')
    detail = {}

    for li in soup.select('.base .content ul li'):
        label = li.select_one('.label')
        if label:
            key = label.text.strip().replace("：", "")
            val = li.text.replace(label.text, "").strip()
            detail[key] = val

    for li in soup.select('.transaction .content ul li'):
        label = li.select_one('.label')
        if label:
            key = label.text.strip().replace("：", "")
            val = li.text.replace(label.text, "").strip()
            detail[key] = val

    feature_block = soup.select_one('.introContent.showbasemore .feature .content')
    if feature_block:
        core = feature_block.select_one('.core')
        detail['核心卖点'] = core.text.strip() if core else ""
        around = feature_block.select('.around')
        if len(around) >= 3:
            detail['小区介绍'] = around[0].text.strip()
            detail['周边配套'] = around[1].text.strip()
            detail['交通出行'] = around[2].text.strip()

    return detail


# ======================================================
# 主函数
# ======================================================
def main():
    listings_path = os.path.join(DATA_DIR, f"{CONFIG['city']}_{CONFIG['region']}_listings.csv")
    if not os.path.exists(listings_path):
        print(f"未找到列表文件：{listings_path}")
        return

    df = pd.read_csv(listings_path)
    df = ensure_detail_columns(df)

    need_idx = [idx for idx, row in df.iterrows()
                if isinstance(row.get('详情页链接'), str)
                and row['详情页链接'].startswith("http")
                and row_needs_detail(row)]

    print(f"共有 {len(need_idx)} 行需要补全详情")

    # ======== 初始化会话 ========
    cookie_idx = 0
    session = init_session(COOKIES_POOL[cookie_idx])

    start_idx = 0
    if os.path.exists(PROGRESS_FILE):
        try:
            start_idx = int(open(PROGRESS_FILE).read().strip())
            print(f"检测到上次进度：从第 {start_idx} 条继续")
        except Exception:
            start_idx = 0

    processed = 0
    block_count = 0
    MAX_FAKE_BLOCKS = 5
    visit_count = 0
    MAX_VISITS_PER_COOKIE = 400

    for j, idx in enumerate(need_idx[start_idx:], start=start_idx + 1):
        url = df.at[idx, '详情页链接']
        try:
            detail = parse_detail_page(url, session)
            block_count = 0
            visit_count += 1

            for k, v in detail.items():
                if k not in df.columns:
                    df[k] = ""
                if df[k].dtype != "object":
                    df[k] = df[k].astype("object")
                df.at[idx, k] = v
            processed += 1

        except RuntimeError as e:
            if "BLOCKED" in str(e):
                block_count += 1
                print(f"⚠️ 第 {block_count} 次检测到封号页：{url}")
                if block_count >= MAX_FAKE_BLOCKS:
                    print("❌ 连续封号过多，保存进度并切换 Cookie...")
                    atomic_save_csv(df, listings_path)
                    with open(PROGRESS_FILE, "w") as f:
                        f.write(str(j))
                    cookie_idx = rotate_cookie(cookie_idx)
                    session = init_session(COOKIES_POOL[cookie_idx])
                    visit_count = 0
                    block_count = 0
                    print("冷却 180 秒...")
                    time.sleep(180)
                    continue
                else:
                    print("可能是假封号，跳过该链接继续...")
                    continue
            else:
                print(f"[详情失败] idx={idx} {e}")
                continue

        except Exception as e:
            print(f"[详情错误] idx={idx} url={url} 错误: {e}")
            continue

        # ======== 输出进度 ========
        if j % 5 == 0 or j == len(need_idx):
            pct = (j / len(need_idx)) * 100
            print(f"进度: {j}/{len(need_idx)} ({pct:.1f}%)")

        # ======== 定期保存 ========
        if j % 20 == 0 or j == len(need_idx):
            atomic_save_csv(df, listings_path)
            with open(PROGRESS_FILE, "w") as f:
                f.write(str(j))
            print(f"已落盘与保存进度 ({j}/{len(need_idx)})")

        # ======== Cookie 自动轮换 ========
        if visit_count >= MAX_VISITS_PER_COOKIE:
            print(f"🌀 已访问 {visit_count} 条，主动轮换 Cookie 防封 ...")
            cookie_idx = rotate_cookie(cookie_idx)
            session = init_session(COOKIES_POOL[cookie_idx])
            visit_count = 0
            time.sleep(30)

        # ======== 节奏控制 ========
        if j % 400 == 0:
            print("🕒 达到 400 条，强制休息 5 分钟防封号 ...")
            atomic_save_csv(df, listings_path)
            with open(PROGRESS_FILE, "w") as f:
                f.write(str(j))
            time.sleep(5 * 60)

        if j % random.randint(50, 100) == 0:
            pause = random.uniform(10, 30)
            print(f"随机中暂停 {pause:.1f} 秒 ...")
            time.sleep(pause)

        time.sleep(random.uniform(1.2, 2.3))

    atomic_save_csv(df, listings_path)
    with open(PROGRESS_FILE, "w") as f:
        f.write(str(len(need_idx)))
    print(f"✅ 全部完成，成功补全 {processed} 条详情。")


if __name__ == "__main__":
    main()
