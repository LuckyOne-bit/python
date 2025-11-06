'''
作者: lifan
日期: 2025-10-30
版本：V1
功能：将WGS84坐标系转换为GCJ02加密坐标系
使用说明：
1. 在高德开放平台注册并获取API Key
2. 确保Excel文件（存储wgs84坐标系数据）包含SmX（经度）和SmY（维度）
'''

# 导入库文件
import pandas as pd   # 处理excel文件
import requests       # 发送HTTP请求，调用高德API
import time           # 添加延迟、避免API调用频率限制
import json           # json处理库
from typing import Tuple, Optional   # 用于类型显示
from colorama import init, Fore
init(autoreset=True)  # 自动重置颜色，避免影响终端

class AMapCoordinateTransformer:
    """高德坐标转换器"""
    
    def __init__(self, api_key: str):
        # 初始化方法，保存API密钥和基础URL
        self.api_key = api_key
        self.base_url = 'https://restapi.amap.com/v3/assistant/coordinate/convert'
    
    def validate_api_key(self) -> bool:
        """验证API Key是否有效"""
        # 测试参数，使用固定的gps坐标进行验证
        test_params = {
            'locations': '116.397428,39.90923',
            'coordsys': 'gps',
            'key': self.api_key,
            'output': 'JSON'
        }
        
        try:
            # 发送get请求给高德API
            response = requests.get(self.base_url, params=test_params, timeout=10)
            result = response.json()   # 解析JSON响应
            return result['status'] == '1'   # 检验状态码是否为(成功)
        except:
            return False    # 任何异常都返回false
    
    def wgs84_to_gcj02(self, lng: float, lat: float) -> Tuple[Optional[float], Optional[float]]:
        """将WGS84坐标转换为GCJ02坐标"""
        try:
            # 构建请求参数
            params = {
                'locations': f'{lng:.6f},{lat:.6f}',  # 限制精度为6位小数
                'coordsys': 'gps',                    # 输入坐标系统GPS（WGS84）
                'key': self.api_key,                  # API 密钥
                'output': 'JSON'                      # 返回格式为JSON
            }

            # 发送get请求
            response = requests.get(self.base_url, params=params, timeout=10)
            response.raise_for_status()               # 检查状态码是否为200
            
            result = response.json()                  # 解析JSON响应
            
            if result['status'] == '1':
                # 成功返回结果，拆分坐标
                coords = result['locations'].split(',')
                return float(coords[0]), float(coords[1])   # 返回转换后的经度和维度
            else:
                # 返回 API 错误信息
                error_info = result.get('info', 'Unknown error')
                print(f"API错误: {error_info}")
                return None, None
                
        except Exception as e:
            # 捕获所有异常
            print(f"转换错误: {e}")
            return None, None

def batch_coordinate_transform(input_file: str, output_file: str, api_key: str):
    """
    批量坐标转换，接收输入输出文件和API密钥
    """
    try:
        # 读取数据
        df = pd.read_excel(input_file)
        print(f"成功读取文件，共 {len(df)} 行数据")
        
        # 初始化转换器并验证API Key
        transformer = AMapCoordinateTransformer(api_key)
        print("验证API Key...")

        if not transformer.validate_api_key():
            print(f"{Fore.RED}ERR{Fore.RESET} API Key 无效！请检查以下问题：")
            print("1. 是否在高德开放平台注册并创建应用？")
            print("2. 是否开启了『Web服务』API权限？")
            print("3. API Key 是否正确复制？")
            print("4. 是否绑定了IP白名单（如有设置）？")
            return
        
        print(f"{Fore.GREEN}YES{Fore.RESET} API Key 验证通过")
        
        # 添加新列
        df['X_高德'] = None
        df['Y_高德'] = None
        
        # 初始化成功和失败计数器
        success_count = 0     
        fail_count = 0
        
        print("开始坐标转换...")
        
        for index, row in df.iterrows():
            # 遍历DataFrame的每一行，获取当前经纬度
            lng = row['SmX']
            lat = row['SmY']
            
            # 检查坐标是否为空，如果为空则跳过
            if pd.isna(lng) or pd.isna(lat):
                fail_count += 1
                continue

            # 调用坐标转换方法
            lng_gcj02, lat_gcj02 = transformer.wgs84_to_gcj02(float(lng), float(lat))   
            
            # 如果转换成功，将结果保存到新列中
            if lng_gcj02 and lat_gcj02:
                df.at[index, 'X_高德'] = lng_gcj02
                df.at[index, 'Y_高德'] = lat_gcj02
                success_count += 1
                
                if success_count % 10 == 0:
                    # 没成功10次显示1次进度
                    print(f"进度: {success_count}/{len(df)}")
            else:
                fail_count += 1
            
            # 重要：添加延迟避免频率限制
            time.sleep(0.2)  # 200ms延迟
        
        # 保存结果
        df.to_excel(output_file, index=False)    # 不保存行索引
        print(f"\n{Fore.GREEN}OK{Fore.RESET} 转换完成！")
        print(f"{Fore.GREEN}成功{Fore.RESET}: {success_count}, {Fore.RED}失败{Fore.RESET}: {fail_count}")
        print(f"结果保存至: {output_file}")
        
    except Exception as e:
        print(f"{Fore.RED}失败{Fore.RESET}处理失败: {e}")

# 使用示例
if __name__ == "__main__":
    # 请替换为您的实际API Key
    API_KEY = "xxxx"  # 根据实际需要替换
    
    batch_coordinate_transform(
        input_file="C:/Users/27411/Desktop/test/input/C.xlsx",   # 替换，待处理的文件夹
        output_file="C:/Users/27411/Desktop/test/output/Cj2.xlsx", # 替换，处理后数据存储目录
        # input_file="C:/Users/27411/Desktop/test/input/equipments_WGS84.xlsx",   # 替换，待处理的文件夹
        # output_file="C:/Users/27411/Desktop/test/output/equipments_gcl02.xlsx", # 替换，处理后数据存储目录

        api_key=API_KEY
    )