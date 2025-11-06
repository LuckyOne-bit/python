import requests
import json

def verify_amap_key(ak):
    # 高德天气查询API（根据城市编码获取实时天气，城市编码可查：https://www.mca.gov.cn/mzsj/xzqh/2022/202201xzqh.html）
    city_code = "410300"  # 示例：洛阳市城市编码
    api_url = f"https://restapi.amap.com/v3/weather/weatherInfo?key={ak}&city={city_code}"
    
    try:
        # 发送请求
        response = requests.get(api_url, timeout=10)
        response.raise_for_status()  # 捕获HTTP请求错误（如404、500）
        result = json.loads(response.text)
        
        # 解析结果（高德API返回status=1表示成功）
        if result.get("status") == "1":
            lives = result.get("lives", [])
            if lives:
                weather_info = lives[0]
                print(f"✅ Key验证成功！\n查询结果：\n省份：{weather_info['province']}\n城市：{weather_info['city']}\n实时天气：{weather_info['weather']}\n温度：{weather_info['temperature']}℃\n更新时间：{weather_info['reporttime']}")
                return True
        else:
            # 打印错误信息（如Key无效、配额不足）
            error_info = result.get("info", "未知错误")
            error_code = result.get("infocode", "无错误码")
            print(f"❌ Key验证失败：{error_info}（错误码：{error_code}）")
            return False
    except Exception as e:
        print(f"❌ 请求异常：{str(e)}（可能是网络问题或API地址错误）")
        return False

# 替换为你的Key
YOUR_AMAP_AK = "xxxx"
verify_amap_key(YOUR_AMAP_AK)