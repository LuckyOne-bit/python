'''
作者:lifan
日期: 2025-10-31
版本：V2 - 个人版API限流优化
功能：将WGS84坐标系转换为GCJ02加密坐标系（个人版API限流优化）
使用说明：
1. 在高德开放平台注册并获取API Key
2. 确保Excel文件（存储wgs84坐标系数据）包含SmX（经度）和SmY（维度）
3. 个人版API有严格的QPS限制，需要控制请求频率
4. 建议使用较小的批量大小和适当的延迟
'''

# 导入库文件和初始化
import pandas as pd   # 处理excel文件
import requests       # 发送HTTP请求，调用高德API
import time           # 添加延迟、避免API调用频率限制
import json           # json处理库
from typing import Tuple, Optional, List    # 类型注释，提高代码可读性
from colorama import init, Fore             # 彩色终端输出
init(autoreset=True)                        # 初始化colorama，自动重置颜色

# 核心类：坐标转换核心
class AMapCoordinateTransformer:
    """高德坐标转换器 - 个人版API限流优化"""
    
    # 类初始化和API验证
    def __init__(self, api_key: str):
        '''初始化转换器，设置API基础配置和限流参数'''
        self.api_key = api_key  # 高德API密钥
        self.base_url = 'https://restapi.amap.com/v3/assistant/coordinate/convert'  # 高德API固定地址
        self.session = requests.Session()   # 创建HTTP会话（复用连接，提效）
        self.last_request_time = 0  # 记录上次请求时间（用于限流计算）
        self.min_interval = 0.3     # 最小请求间隔（秒），个人版建议0.3-0.5，避免QPS超限
    
    # API有效性验证
    def validate_api_key(self) -> bool:
        """发送测试请求验证API Key是否有效"""
        test_params = {
            'locations': '116.397428,39.90923',  # 测试坐标
            'coordsys': 'gps',  # 源坐标系为WGS84
            'key': self.api_key,    # API密钥
            'output': 'JSON'    # 返回json格式
        }
        
        try:
            # 发送测试请求（超时5s）
            response = self.session.get(self.base_url, params=test_params, timeout=5)
            result = response.json()    # 解析返回的json数据
            return result['status'] == '1'  # 检查API返回状态，1代表请求成功
        except:
            return False    # 任何异常（网络错误、密钥无效）都返回验证失败
    
    # 限流请求控制
    def rate_limited_request(self, params):
        """限流请求 - 控制请求频率避免触发限流"""
        current_time = time.time()  # 获取当前时间
        elapsed = current_time - self.last_request_time # 计算和上次请求的时间差
        
        # 确保请求间隔不小于最小间隔
        if elapsed < self.min_interval:
            sleep_time = self.min_interval - elapsed    # 需要休眠的时间
            time.sleep(sleep_time)
        
        # 发送API请求（超时10s来适配网络波动）
        response = self.session.get(self.base_url, params=params, timeout=10)
        self.last_request_time = time.time()  # 更新最后请求时间
        return response
    
    # 单个坐标转换（适合少量数据）
    def wgs84_to_gcj02_single(self, lng: float, lat: float) -> Tuple[Optional[float], Optional[float]]:
        """单个坐标转换 - 限流版本"""
        try:
            # 构造单个坐标的请求参数（保留6位小数，符合高德API要求）
            params = {
                'locations': f'{lng:.6f},{lat:.6f}',
                'coordsys': 'gps',
                'key': self.api_key,
                'output': 'JSON'
            }

            response = self.rate_limited_request(params)    # 调用限流请求方法
            response.raise_for_status() # 若HTTP状态码非200，抛出异常
            
            result = response.json()    # 解析API返回数据
            
            if result['status'] == '1': # 转换成功
                coords = result['locations'].split(',') # 拆分返回的“经度,纬度”字符串
                return float(coords[0]), float(coords[1])   # 返回转换后的GCJ02坐标
            else:
                error_info = result.get('info', 'Unknown error')    # 获取错误信息
                error_code = result.get('infocode', 'Unknown code') # 获取错误码
                if error_code == '10021':  # 高德QPS超限错误码
                    print(f"{Fore.YELLOW}⚠️ QPS限制，增加延迟...{Fore.RESET}")
                    self.min_interval += 0.1  # 动态增加延迟
                return None, None   # 返回失败返回空值
                
        except Exception as e:
            print(f"转换错误: {e}")
            return None, None
    
    # 小批量坐标转换
    def wgs84_to_gcj02_small_batch(self, coords_list: List[Tuple[float, float]], batch_size: int = 10) -> List[Tuple[Optional[float], Optional[float]]]:
        """
        小批量转换 - 个人版API推荐（批量大小默认为10）
        使用较小的批量大小避免触发并发限制
        """
        # 若传入的批量数据超过设定值，截断为设定值（防止批量过大触发限制）
        if len(coords_list) > batch_size:
            coords_list = coords_list[:batch_size]
        
        try:
            # 构造批量坐标字符串：多个坐标用“|”分隔（高德API批量格式要求）
            locations = '|'.join([f'{lng:.6f},{lat:.6f}' for lng, lat in coords_list])
            
            #  构造批量请求参数
            params = {
                'locations': locations, # 批量坐标字符串
                'coordsys': 'gps',
                'key': self.api_key,
                'output': 'JSON'
            }

            response = self.rate_limited_request(params)    # 调用限流请求方法
            response.raise_for_status() # 若HTTP状态码非200，抛出异常
            
            result = response.json()     # 解析API返回数据
            
            if result['status'] == '1': # 批量转换成功
                locations_str = result['locations']  # API返回的批量结果字符串
                
                # 处理返回的坐标：兼容“;”或“|”分隔的格式（避免API返回格式波动）
                if ';' in locations_str:
                    coords = locations_str.split(';')
                elif '|' in locations_str:
                    coords = locations_str.split('|')
                else:
                    coords = [locations_str]    # 单个坐标的特殊情况
                
                results = []
                for coord_str in coords:    # 逐个解析批量结果
                    try:
                        if ',' in coord_str:    # 确保是“经度,纬度”格式
                            lng_str, lat_str = coord_str.split(',', 1)  # 拆分（只拆一次，避免异常）
                            results.append((float(lng_str.strip()), float(lat_str.strip())))    # 去除空格并转换为浮点数
                        else:
                            results.append((None, None))    # 格式错误返回空
                    except ValueError:
                        results.append((None, None))    # 转换失败返回空
                
                # 确保结果数量一致
                if len(results) < len(coords_list):
                    results.extend([(None, None)] * (len(coords_list) - len(results)))
                elif len(results) > len(coords_list):
                    results = results[:len(coords_list)]
                
                return results  # 返回批量转换结果
            else:
                error_info = result.get('info', 'Unknown error')
                error_code = result.get('infocode', 'Unknown code')
                print(f"❌ API错误 {error_code}: {error_info}")
                
                # 如果是限流错误，调整策略
                if error_code == '10021':
                    print(f"{Fore.YELLOW}⚠️ 触发QPS限制，建议减小批量大小或增加延迟{Fore.RESET}")
                
                return [(None, None)] * len(coords_list)
                
        except Exception as e:
            print(f"❌ 批量转换异常: {e}")
            return [(None, None)] * len(coords_list)

# 执行函数：批量转换逻辑
def batch_coordinate_transform_personal_edition(input_file: str, output_file: str, api_key: str,
                                             strategy: str = "adaptive", 
                                             initial_batch_size: int = 10,
                                             initial_delay: float = 0.3):
    """
    个人版API专用转换 - 针对限流优化
    
    Args:
        strategy: 转换策略 - "adaptive"(自适应), "safe"(安全), "fast"(快速)
        initial_batch_size: 初始批量大小
        initial_delay: 初始延迟时间
    """
    try:
        # 1读取数据
        df = pd.read_excel(input_file)  # 读取坐标数据（SmX列=经度，SmY列=纬度）
        total_rows = len(df)    # 统计总数据行数
        print(f"✅ 成功读取文件，共 {total_rows} 行数据")
        
        # 2初始化转换器并验证API Key
        transformer = AMapCoordinateTransformer(api_key)    # 创建转换器实例
        print("🔑 验证API Key...")

        if not transformer.validate_api_key():  # 调用API Key验证方法
            print(f"{Fore.RED}❌ API Key 无效！{Fore.RESET}")
            return  # 密钥无效直接退出
        
        print(f"{Fore.GREEN}✅ API Key 验证通过{Fore.RESET}")
        
        # 3根据策略调整参数
        if strategy == "safe":  # 安全策略（适合限流严格场景）
            batch_size = 5
            delay = 0.5
            use_batch = False  # 安全模式使用单坐标转换
        elif strategy == "adaptive":    # 自适应策略（默认，平衡效率和安全）
            batch_size = initial_batch_size
            delay = initial_delay
            use_batch = total_rows > 50  # 数据量大于50使用批量
        elif strategy == "fast":    # 快速策略（适合数据量较大，限流宽松场景）
            batch_size = min(initial_batch_size, 20)  # 快速模式限制批量大小，不超过20
            delay = max(initial_delay, 0.2) # 最小延迟不低于0.2秒
            use_batch = True
        else:
            batch_size = initial_batch_size
            delay = initial_delay
            use_batch = True
        
        print(f"🎯 使用策略: {strategy}, 批量大小: {batch_size}, 延迟: {delay}秒")
        
        # 4添加新列，在原Excel中新增3列，存储转换结果
        df['X_高德'] = None 
        df['Y_高德'] = None
        df['转换状态'] = '未转换'
        
        # 5预过滤有效坐标
        valid_coords = []   # 存储有效坐标（经度,纬度）元组
        valid_indices = []  # 存储有效坐标在原Excel中的行索引
        invalid_count = 0   # 统计无效坐标数量
        
        print("🔍 过滤有效坐标...")
        for index, row in df.iterrows():    # 逐行遍历Excel数据
            lng, lat = row['SmX'], row['SmY']   # 获取当前行的经度（SmX）和纬度（SmY）
            
            if pd.isna(lng) or pd.isna(lat):    # 坐标为空（NaN）
                df.at[index, '转换状态'] = '坐标为空'
                invalid_count += 1
                continue

            try:
                lng_float, lat_float = float(lng), float(lat)    # 转换为浮点数（验证是否为数字）
                # 验证坐标范围（经度：-180~180，纬度：-90~90，符合地理坐标规则）
                if -180 <= lng_float <= 180 and -90 <= lat_float <= 90:
                    valid_coords.append((lng_float, lat_float)) # 加入有效坐标列表
                    valid_indices.append(index) # 记录原行索引
                else:
                    df.at[index, '转换状态'] = '坐标超出范围'
                    invalid_count += 1
            except ValueError:  # 无法转换为浮点数（如坐标是文本、特殊字符）
                df.at[index, '转换状态'] = '坐标格式错误'
                invalid_count += 1
        
        valid_count = len(valid_coords) # 有效坐标总数
        print(f"✅ 过滤完成 - 有效坐标: {valid_count}, 无效坐标: {invalid_count}")
        
        if valid_count == 0:    # 无有效坐标，直接保存结果
            print(f"{Fore.YELLOW}⚠️ 没有有效坐标需要处理{Fore.RESET}")
            df.to_excel(output_file, index=False)
            return
        
        # 6执行坐标转换（根据策略选择批量/单坐标模式）
        success_count = 0   # 转换成功数量
        fail_count = 0      # 转换失败数量
        start_time = time.time()    # 记录转换开始时间
        
        if use_batch and batch_size > 1:    # 批量转换模式
            print(f"🚀 使用批量转换模式，批量大小: {batch_size}")
            total_batches = (valid_count + batch_size - 1) // batch_size    # 计算总批次数（向上取整）
            
            # 按批量拆分有效坐标，逐批转换
            for i in range(0, valid_count, batch_size):
                batch_start = i
                batch_end = min(i + batch_size, valid_count)    # 避免最后一批超出有效坐标范围
                batch_coords = valid_coords[batch_start:batch_end]  # 当前批的坐标
                batch_indices = valid_indices[batch_start:batch_end]    # 当前批坐标的原行索引
                
                current_batch = (i // batch_size) + 1   # 当前批次号
                print(f"🔄 处理批次 {current_batch}/{total_batches}...")
                
                # 小批量转换
                results = transformer.wgs84_to_gcj02_small_batch(batch_coords, batch_size)
                
                batch_success = 0
                # 逐行保存转换结果到Excel
                for j, (original_idx, (lng_gcj02, lat_gcj02)) in enumerate(zip(batch_indices, results)):
                    if lng_gcj02 is not None and lat_gcj02 is not None:
                        df.at[original_idx, 'X_高德'] = lng_gcj02
                        df.at[original_idx, 'Y_高德'] = lat_gcj02
                        df.at[original_idx, '转换状态'] = '成功'
                        success_count += 1
                        batch_success += 1
                    else:
                        df.at[original_idx, '转换状态'] = '转换失败'
                        fail_count += 1
                
                # 进度显示：已处理数量、进度百分比、本批成功率、预计剩余时间
                processed = min(batch_end, valid_count)
                progress = processed / valid_count * 100
                elapsed = time.time() - start_time
                
                if processed > 0:
                    speed = processed / elapsed # 转换速度（个/秒）
                    remaining_time = (valid_count - processed) / speed if speed > 0 else 0  # 预计剩余时间
                    remaining_str = f"{int(remaining_time // 60):02d}:{int(remaining_time % 60):02d}"   # 格式化剩余时间为“分:秒”
                else:
                    remaining_str = "计算中..."
                
                print(f"📊 进度: {processed}/{valid_count} ({progress:.1f}%) - 本批成功: {batch_success}/{len(batch_coords)} - 预计剩余: {remaining_str}")
                
                # 批次间延迟
                if batch_end < valid_count:
                    time.sleep(delay)
        
        else:
            # 单坐标转换模式（最安全）
            print("🛡️ 使用单坐标转换模式（避免限流）")
            for i, (original_idx, (lng, lat)) in enumerate(zip(valid_indices, valid_coords)):
                lng_gcj02, lat_gcj02 = transformer.wgs84_to_gcj02_single(lng, lat)
                
                if lng_gcj02 is not None and lat_gcj02 is not None:
                    df.at[original_idx, 'X_高德'] = lng_gcj02
                    df.at[original_idx, 'Y_高德'] = lat_gcj02
                    df.at[original_idx, '转换状态'] = '成功'
                    success_count += 1
                else:
                    df.at[original_idx, '转换状态'] = '转换失败'
                    fail_count += 1
                
                # 进度显示
                if (i + 1) % 10 == 0 or (i + 1) == valid_count:
                    progress = (i + 1) / valid_count * 100
                    elapsed = time.time() - start_time
                    
                    if (i + 1) > 0:
                        speed = (i + 1) / elapsed
                        remaining_time = (valid_count - i - 1) / speed if speed > 0 else 0
                        remaining_str = f"{int(remaining_time // 60):02d}:{int(remaining_time % 60):02d}"
                    else:
                        remaining_str = "计算中..."
                    
                    print(f"📊 进度: {i+1}/{valid_count} ({progress:.1f}%) - 预计剩余: {remaining_str}")
        
        # 保存结果
        df.to_excel(output_file, index=False)
        
        # 性能统计
        total_time = time.time() - start_time
        speed = success_count / total_time if total_time > 0 else 0
        
        print(f"\n{Fore.GREEN}🎉 转换完成！{Fore.RESET}")
        print(f"📊 统计信息:")
        print(f"   总数据量: {total_rows}")
        print(f"   有效坐标: {valid_count}")
        print(f"   {Fore.GREEN}成功转换: {success_count}{Fore.RESET}")
        print(f"   {Fore.RED}转换失败: {fail_count}{Fore.RESET}")
        print(f"   {Fore.YELLOW}无效坐标: {invalid_count}{Fore.RESET}")
        print(f"⏱️  性能指标:")
        print(f"   总耗时: {total_time:.1f}秒")
        print(f"   转换速度: {speed:.1f} 个/秒")
        print(f"💾 结果文件: {output_file}")
        
    except Exception as e:
        print(f"{Fore.RED}❌ 处理失败: {e}{Fore.RESET}")

# 自动重启机制
def batch_coordinate_transform_auto_retry(input_file: str, output_file: str, api_key: str):
    """
    自动重试版本 - 遇到限流时自动调整参数
    """
    strategies = [
        {"strategy": "safe", "batch_size": 1, "delay": 0.5},      # 最安全
        {"strategy": "adaptive", "batch_size": 5, "delay": 0.4},  # 中等
        {"strategy": "fast", "batch_size": 10, "delay": 0.3},     # 较快
    ]
    
    for i, config in enumerate(strategies):
        print(f"\n{Fore.CYAN}🔄 尝试策略 {i+1}/{len(strategies)}: {config['strategy']}{Fore.RESET}")
        
        try:
            batch_coordinate_transform_personal_edition(
                input_file=input_file,
                output_file=output_file,
                api_key=api_key,
                strategy=config["strategy"],
                initial_batch_size=config["batch_size"],
                initial_delay=config["delay"]
            )
            print(f"{Fore.GREEN}✅ 策略 {config['strategy']} 执行成功{Fore.RESET}")
            break  # 成功则退出循环
            
        except Exception as e:
            print(f"{Fore.YELLOW}⚠️ 策略 {config['strategy']} 失败: {e}{Fore.RESET}")
            if i == len(strategies) - 1:  # 所有策略都失败
                print(f"{Fore.RED}❌ 所有策略均失败，请检查API配置或稍后重试{Fore.RESET}")

# 使用示例
if __name__ == "__main__":
    # 请替换为您的实际API Key
    API_KEY = "xxxxxxx"
    
    # 方法1：自动重试版本（推荐）
    batch_coordinate_transform_auto_retry(
        input_file="C:/Users/27411/Desktop/test/input/equipments_WGS84.xlsx",
        output_file="C:/Users/27411/Desktop/test/output/equipments_gcl02V2.xlsx",
        api_key=API_KEY
    )
    
    # 方法2：直接使用安全版本
    # batch_coordinate_transform_personal_edition(
    #     input_file="C:/Users/27411/Desktop/test/input/C.xlsx",
    #     output_file="C:/Users/27411/Desktop/test/output/Cj2_safe.xlsx",
    #     api_key=API_KEY,
    #     strategy="safe",      # 最安全，避免限流
    #     initial_batch_size=5, # 小批量
    #     initial_delay=0.5     # 较长延迟
    # )
    
    # 方法3：使用自适应版本
    # batch_coordinate_transform_personal_edition(
    #     input_file="C:/Users/27411/Desktop/test/input/C.xlsx",
    #     output_file="C:/Users/27411/Desktop/test/output/Cj2_adaptive.xlsx",
    #     api_key=API_KEY,
    #     strategy="adaptive",  # 自动适应
    #     initial_batch_size=10,
    #     initial_delay=0.3
    # )