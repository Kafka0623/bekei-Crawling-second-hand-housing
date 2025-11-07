# fetch_listings.py
import requests
import time
import random
import pandas as pd
from bs4 import BeautifulSoup
import json
import urllib.parse
import os


# =====================================================
# 初始化会话
# =====================================================
def init_session(config):
    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept-Language': 'zh-CN,zh;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br'
    })
    session.cookies.update(config["cookies"])
    session.config = config
    return session


# =====================================================
# 工具函数
# =====================================================
def get_params(session):
    """生成请求参数"""
    return {
        '_t': str(int(time.time() * 1000)),
        'srcid': session.config['srcid']
    }


def get_total_pages(session, base_url):
    """获取总页数"""
    try:
        response = session.get(base_url, params=get_params(session))
        response.encoding = 'utf-8'
        soup = BeautifulSoup(response.text, 'html.parser')
        page_box = soup.select_one('div[comp-module="page"]')
        if page_box and 'page-data' in page_box.attrs:
            page_data = json.loads(page_box['page-data'])
            total_pages = page_data.get('totalPage', 1)
            print(f"从分页元素获取到总页数: {total_pages}")
            return total_pages
        print("无法从分页元素获取总页数，将爬取第一页")
        return 1
    except Exception as e:
        print(f"获取页数失败: {e}")
        return 1


# =====================================================
# 页面解析
# =====================================================
def parse_list_page(html):
    """解析列表页"""
    soup = BeautifulSoup(html, 'html.parser')
    items = soup.select('ul.sellListContent li.clear')

    results = []
    for item in items:
        try:
            title = item.select_one('.title a')
            total_price = item.select_one('.totalPrice span')
            unit_price = item.select_one('.unitPrice span')
            position_info = item.select_one('.positionInfo a')
            house_info = item.select_one('.houseInfo')
            follow_info = item.select_one('.followInfo')
            tags = [tag.text for tag in item.select('.tag span')]
            community = item.select_one('.positionInfo a')

            info = {
                '房源标题': title.text.strip() if title else '',
                '总价(万)': total_price.text.strip() if total_price else '',
                '单价(元/平)': unit_price.text.strip() if unit_price else '',
                '小区名称': community.text.strip() if community else '',
                '房屋信息': house_info.text.strip().replace('\n', '').replace(' ', '') if house_info else '',
                '楼层信息': position_info.text.strip() if position_info else '',
                '关注人数': follow_info.text.strip().split('人')[0] if follow_info else '',
                '房源标签': '|'.join(tags) if tags else '',
                '发布时间': follow_info.text.strip().split('人')[-1] if follow_info else '',
                '详情页链接': title['href'] if title and title.has_attr('href') else '',
                'VR看房': '有' if item.select_one('.vr_logo') else '无',
                '必看好房': '是' if item.select_one('.goodhouse_tag') else '否'
            }
            results.append(info)
        except Exception:
            continue
    return results


# =====================================================
# 抓取入口函数
# =====================================================
def fetch_listings(session, data_dir="data"):
    """抓取房源列表（不访问详情页）"""
    config = session.config
    all_data = []

    # 创建 data 文件夹
    os.makedirs(data_dir, exist_ok=True)
    output_path = os.path.join(data_dir, f"{config['city']}_{config['region']}_listings.csv")

    encoded_region = urllib.parse.quote(config['region'])
    base_url = f"https://{config['city']}.ke.com/ershoufang/{encoded_region}/"
    total_pages = get_total_pages(session, base_url)

    print(f"\n需要爬取 {total_pages} 页数据\n")

    for page in range(1, total_pages + 1):
        page_url = f"https://{config['city']}.ke.com/ershoufang/{encoded_region}/pg{page}"
        print(f"正在爬取第 {page} 页: {page_url}")
        try:
            time.sleep(random.uniform(1.5, 3.0))
            response = session.get(page_url, params=get_params(session), timeout=10)
            response.encoding = 'utf-8'
            list_data = parse_list_page(response.text)
            if list_data:
                all_data.extend(list_data)
                print(f"第 {page} 页完成，新增 {len(list_data)} 条，累计 {len(all_data)} 条")
            else:
                print(f"第 {page} 页无数据")
        except Exception as e:
            print(f"第 {page} 页失败: {e}")
        time.sleep(random.uniform(2, 3))

    # 保存文件
    pd.DataFrame(all_data).to_csv(output_path, index=False, encoding='utf_8_sig')
    print(f"\n列表数据已成功保存至: {output_path}")
    print(f"共采集 {len(all_data)} 条记录。")
    return all_data


# =====================================================
# 主程序入口
# =====================================================
if __name__ == "__main__":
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

    session = init_session(CONFIG)
    start_time = time.time()

    print("开始爬取在售房源列表数据...")
    final_data = fetch_listings(session, data_dir="data")

    print(f"完成，耗时 {(time.time()-start_time)/60:.1f} 分钟。")
