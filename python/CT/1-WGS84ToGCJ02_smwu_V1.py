# transform_with_amap.py
import iobjectspy as iop
import requests
import json
import os
import shutil
from typing import Dict, List, Tuple
import time
# 在脚本开头添加调试信息
import os
print("当前工作目录:", os.getcwd())
print("输出目录是否存在:", os.path.exists(r"C:/Users/27411/Desktop/test/output"))

class AmapCoordinateTransformer:
    def __init__(self, amap_key: str):
        """
        初始化高德地图坐标转换器
        
        Args:
            amap_key: 高德地图API Key
        """
        self.amap_key = amap_key
        self.base_url = "https://restapi.amap.com/v3/assistant/coordinate/convert"
        self.workspace = iop.Workspace()
        
    def wgs84_to_gcj02_amap(self, lng: float, lat: float) -> Tuple[float, float]:
        """
        使用高德地图API进行坐标转换（WGS84 → GCJ02）
        注意：高德API有调用频率限制，建议批量处理
        """
        try:
            # 构造请求参数
            params = {
                'key': self.amap_key,
                'locations': f'{lng},{lat}',
                'coordsys': 'gps'  # gps即WGS84
            }
            
            response = requests.get(self.base_url, params=params, timeout=10)
            data = response.json()
            
            if data['status'] == '1' and data['info'] == 'ok':
                # 解析返回的坐标
                locations = data['locations'].split(';')
                if locations:
                    gcj_lng, gcj_lat = map(float, locations[0].split(','))
                    return gcj_lng, gcj_lat
            
            # 如果API调用失败，使用备用算法
            return self._wgs84_to_gcj02_algorithm(lng, lat)
            
        except Exception as e:
            print(f"⚠️ 高德API调用失败，使用算法转换: {e}")
            return self._wgs84_to_gcj02_algorithm(lng, lat)
    
    def _wgs84_to_gcj02_algorithm(self, lng: float, lat: float) -> Tuple[float, float]:
        """
        备用算法：WGS84 → GCJ02（火星坐标系）
        参考：https://github.com/wandergis/coordTransform
        """
        import math
        
        # GCJ02 偏移参数
        a = 6378245.0
        ee = 0.006693421622965943
        
        def transform_lat(x, y):
            ret = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * math.sqrt(abs(x))
            ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
            ret += (20.0 * math.sin(y * math.pi) + 40.0 * math.sin(y / 3.0 * math.pi)) * 2.0 / 3.0
            ret += (160.0 * math.sin(y / 12.0 * math.pi) + 320 * math.sin(y * math.pi / 30.0)) * 2.0 / 3.0
            return ret
        
        def transform_lng(x, y):
            ret = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * math.sqrt(abs(x))
            ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
            ret += (20.0 * math.sin(x * math.pi) + 40.0 * math.sin(x / 3.0 * math.pi)) * 2.0 / 3.0
            ret += (150.0 * math.sin(x / 12.0 * math.pi) + 300.0 * math.sin(x / 30.0 * math.pi)) * 2.0 / 3.0
            return ret
        
        # 偏移计算
        dlat = transform_lat(lng - 105.0, lat - 35.0)
        dlng = transform_lng(lng - 105.0, lat - 35.0)
        
        radlat = lat / 180.0 * math.pi
        magic = math.sin(radlat)
        magic = 1 - ee * magic * magic
        sqrtmagic = math.sqrt(magic)
        
        dlat = (dlat * 180.0) / ((a * (1 - ee)) / (magic * sqrtmagic) * math.pi)
        dlng = (dlng * 180.0) / (a / sqrtmagic * math.cos(radlat) * math.pi)
        
        return lng + dlng, lat + dlat
    
    def transform_udb_dataset(self, input_udb_path: str, output_udb_path: str, 
                             batch_size: int = 100) -> bool:
        """
        转换UDB数据源，保持完全相同的结构和名称
        
        Args:
            input_udb_path: 输入UDB路径
            output_udb_path: 输出UDB路径（同名不同目录）
            batch_size: 批量处理大小（控制API调用频率）
        """
        try:
            print(f"🔄 开始转换UDB: {os.path.basename(input_udb_path)}")
            
            # 复制UDB文件（保持结构完全一致）
            if os.path.exists(output_udb_path):
                os.remove(output_udb_path)
            shutil.copy2(input_udb_path, output_udb_path)
            
            # 打开原始数据源（只读）
            src_datasource = self.workspace.open_datasource(input_udb_path)
            if not src_datasource:
                print(f"❌ 无法打开源数据源: {input_udb_path}")
                return False
            
            # 打开目标数据源（可写）
            dst_datasource = self.workspace.open_datasource(output_udb_path)
            if not dst_datasource:
                print(f"❌ 无法打开目标数据源: {output_udb_path}")
                return False
            
            # 处理每个数据集
            for dataset in src_datasource.datasets:
                print(f"  🔄 处理数据集: {dataset.name}")
                
                # 获取目标数据集的同名数据集
                target_dataset = dst_datasource.get_dataset(dataset.name)
                if not target_dataset:
                    print(f"  ⚠️ 目标数据集不存在: {dataset.name}")
                    continue
                
                # 转换几何数据
                self._transform_dataset_geometry(target_dataset, batch_size)
                
                print(f"  ✅ 完成: {dataset.name}")
            
            # 关闭数据源
            src_datasource.close()
            dst_datasource.close()
            
            print(f"✅ UDB转换完成: {os.path.basename(input_udb_path)}")
            return True
            
        except Exception as e:
            print(f"❌ UDB转换失败 {input_udb_path}: {e}")
            return False
    
    def _transform_dataset_geometry(self, dataset, batch_size: int = 100):
        """转换数据集的几何坐标（批量处理）"""
        try:
            recordset = dataset.query()
            record_count = recordset.record_count
            
            # 批量处理记录
            for start_idx in range(0, record_count, batch_size):
                end_idx = min(start_idx + batch_size, record_count)
                
                # 批量获取几何对象
                geometries = []
                for i in range(start_idx, end_idx):
                    geometry = recordset.get_geometry(i)
                    geometries.append((i, geometry))
                
                # 批量转换坐标
                transformed_geometries = []
                for i, geometry in geometries:
                    if geometry:
                        transformed = self._transform_single_geometry(geometry)
                        transformed_geometries.append((i, transformed))
                    else:
                        transformed_geometries.append((i, None))
                
                # 批量更新几何对象
                for i, transformed_geometry in transformed_geometries:
                    recordset.set_geometry(i, transformed_geometry)
                
                print(f"    📊 处理进度: {end_idx}/{record_count}")
                
                # 控制API调用频率
                time.sleep(0.1)
            
            # 更新数据集
            dataset.update(recordset)
            recordset.dispose()
            
        except Exception as e:
            print(f"    ❌ 数据集转换失败: {e}")
    
    def _transform_single_geometry(self, geometry):
        """转换单个几何对象"""
        geometry_type = geometry.type
        
        if geometry_type == iop.GeometryType.GT_POINT:
            point = geometry
            x, y = point.x, point.y
            new_x, new_y = self.wgs84_to_gcj02_amap(x, y)
            return iop.Point2D(new_x, new_y)
            
        elif geometry_type in [iop.GeometryType.GT_LINE, iop.GeometryType.GT_REGION]:
            # 对于复杂几何，递归转换所有点
            return self._transform_complex_geometry(geometry)
        
        return geometry
    
    def _transform_complex_geometry(self, geometry):
        """转换复杂几何对象（线、面等）"""
        if geometry.type == iop.GeometryType.GT_LINE:
            line = geometry
            new_points = []
            for i in range(line.point_count):
                point = line.get_point(i)
                new_x, new_y = self.wgs84_to_gcj02_amap(point.x, point.y)
                new_points.append(iop.Point2D(new_x, new_y))
            return iop.Line(new_points)
            
        elif geometry.type == iop.GeometryType.GT_REGION:
            region = geometry
            new_parts = []
            for part_index in range(region.part_count):
                new_points = []
                for point_index in range(region.get_part_point_count(part_index)):
                    point = region.get_point(part_index, point_index)
                    new_x, new_y = self.wgs84_to_gcj02_amap(point.x, point.y)
                    new_points.append(iop.Point2D(new_x, new_y))
                new_parts.append(new_points)
            return iop.Region(new_parts)
        
        return geometry
    
    def transform_smwu_workspace(self, input_smwu_path: str, output_smwu_path: str, 
                                output_udb_dir: str) -> bool:
        """
        转换整个工作空间，保持完全相同的结构
        
        Args:
            input_smwu_path: 输入工作空间路径
            output_smwu_path: 输出工作空间路径（同名）
            output_udb_dir: 输出UDB目录
        """
        try:
            print(f"🎯 开始转换工作空间: {os.path.basename(input_smwu_path)}")
            
            # 复制工作空间文件（保持原结构）
            if os.path.exists(output_smwu_path):
                os.remove(output_smwu_path)
            shutil.copy2(input_smwu_path, output_smwu_path)
            
            # 打开工作空间
            workspace = iop.Workspace.open(output_smwu_path)
            if not workspace:
                print(f"❌ 无法打开工作空间: {output_smwu_path}")
                return False
            
            # 处理所有UDB数据源
            for datasource in workspace.datasources:
                if datasource.engine_type == iop.DatasourceEngineType.DBT_UDB:
                    udb_name = os.path.basename(datasource.connection_info)
                    input_udb_path = datasource.connection_info
                    output_udb_path = os.path.join(output_udb_dir, udb_name)
                    
                    print(f"📦 处理数据源: {udb_name}")
                    
                    # 转换UDB数据源
                    if self.transform_udb_dataset(input_udb_path, output_udb_path):
                        # 更新工作空间中的数据源连接信息
                        # 注意：这里需要根据实际情况更新连接路径
                        # 假设输出UDB在同一相对路径下
                        datasource.connection_info = output_udb_path
            
            # 保存工作空间
            workspace.save()
            workspace.close()
            
            print(f"✅ 工作空间转换完成: {os.path.basename(output_smwu_path)}")
            return True
            
        except Exception as e:
            print(f"❌ 工作空间转换失败: {e}")
            return False

# 使用示例
def main():
    # 初始化转换器（替换为你的高德Key）
    AMAP_KEY = "xxx"  # 从高德开发者平台获取
    transformer = AmapCoordinateTransformer(AMAP_KEY)
    
    # 配置路径
    input_dir = r"C:/Users/27411/Desktop/test/input"          # 原始数据目录
    output_dir = r"C:/Users/27411/Desktop/test/output"         # 转换结果目录
    
    # 确保输出目录存在
    os.makedirs(output_dir, exist_ok=True)
    
    # 处理所有UDB文件
    for file_name in os.listdir(input_dir):
        if file_name.endswith('.udb'):
            input_udb = os.path.join(input_dir, file_name)
            output_udb = os.path.join(output_dir, file_name)  # 同名输出
            
            # 转换UDB
            transformer.transform_udb_dataset(input_udb, output_udb)
    
    # 处理工作空间文件
    for file_name in os.listdir(input_dir):
        if file_name.endswith('.smwu'):
            input_smwu = os.path.join(input_dir, file_name)
            output_smwu = os.path.join(output_dir, file_name)  # 同名输出
            
            # 转换工作空间
            transformer.transform_smwu_workspace(input_smwu, output_smwu, output_dir)

if __name__ == "__main__":
    main()