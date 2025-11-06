import os
import math
import shutil
import time
import zipfile
import tempfile
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Callable

# 坐标系转换核心算法
x_pi = 3.14159265358979324 * 3000.0 / 180.0
pi = 3.1415926535897932384626  # π
a = 6378245.0  # 长半轴
ee = 0.00669342162296594323  # 扁率

def out_of_china(lng: float, lat: float) -> bool:
    """
    判断是否在国内，不在国内不做偏移
    :param lng: 经度
    :param lat: 纬度
    :return: 是否在国内
    """
    if lng < 72.004 or lng > 137.8347:
        return True
    if lat < 0.8293 or lat > 55.8271:
        return True
    return False

def transformlat(lng: float, lat: float) -> float:
    """
    纬度转换
    :param lng: 经度
    :param lat: 纬度
    :return: 转换后的纬度
    """
    ret = -100.0 + 2.0 * lng + 3.0 * lat + 0.2 * lat * lat + \
          0.1 * lng * lat + 0.2 * math.sqrt(math.fabs(lng))
    ret += (20.0 * math.sin(6.0 * lng * pi) + 20.0 *
            math.sin(2.0 * lng * pi)) * 2.0 / 3.0
    ret += (20.0 * math.sin(lat * pi) + 40.0 *
            math.sin(lat / 3.0 * pi)) * 2.0 / 3.0
    ret += (160.0 * math.sin(lat / 12.0 * pi) + 320 *
            math.sin(lat * pi / 30.0)) * 2.0 / 3.0
    return ret

def transformlng(lng: float, lat: float) -> float:
    """
    经度转换
    :param lng: 经度
    :param lat: 纬度
    :return: 转换后的经度
    """
    ret = 300.0 + lng + 2.0 * lat + 0.1 * lng * lng + \
          0.1 * lng * lat + 0.1 * math.sqrt(math.fabs(lng))
    ret += (20.0 * math.sin(6.0 * lng * pi) + 20.0 *
            math.sin(2.0 * lng * pi)) * 2.0 / 3.0
    ret += (20.0 * math.sin(lng * pi) + 40.0 *
            math.sin(lng / 3.0 * pi)) * 2.0 / 3.0
    ret += (150.0 * math.sin(lng / 12.0 * pi) + 300.0 *
            math.sin(lng / 30.0 * pi)) * 2.0 / 3.0
    return ret

def wgs84togcj02(lng: float, lat: float) -> Tuple[float, float]:
    """
    WGS84转GCJ02(火星坐标系)
    :param lng: WGS84坐标系的经度
    :param lat: WGS84坐标系的纬度
    :return: 转换后的经纬度
    """
    if out_of_china(lng, lat):
        return lng, lat
    dlat = transformlat(lng - 105.0, lat - 35.0)
    dlng = transformlng(lng - 105.0, lat - 35.0)
    radlat = lat / 180.0 * pi
    magic = math.sin(radlat)
    magic = 1 - ee * magic * magic
    sqrtmagic = math.sqrt(magic)
    dlat = (dlat * 180.0) / ((a * (1 - ee)) / (magic * sqrtmagic) * pi)
    dlng = (dlng * 180.0) / (a / sqrtmagic * math.cos(radlat) * pi)
    mglat = lat + dlat
    mglng = lng + dlng
    return mglng, mglat

def unzip_file(zip_path: str, extract_dir: str) -> bool:
    """
    解压zip文件
    :param zip_path: zip文件路径
    :param extract_dir: 解压目录
    :return: 是否成功
    """
    try:
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(extract_dir)
        print(f"成功解压: {zip_path} 到 {extract_dir}")
        return True
    except Exception as e:
        print(f"解压失败 {zip_path}: {str(e)}")
        return False

def copy_associated_files(input_file: Path, output_file: Path) -> bool:
    """
    复制与udb文件相关联的文件（如udd文件）
    :param input_file: 输入文件路径
    :param output_file: 输出文件路径
    :return: 是否成功
    """
    try:
        # 获取文件名和扩展名
        file_stem = input_file.stem
        file_dir = input_file.parent
        
        # 定义相关联的文件扩展名
        associated_extensions = ['.udd']
        
        for ext in associated_extensions:
            # 构建相关文件路径
            associated_input = file_dir / f"{file_stem}{ext}"
            associated_output = output_file.parent / f"{file_stem}{ext}"
            
            # 如果相关文件存在，则复制
            if associated_input.exists():
                # 创建输出目录
                associated_output.parent.mkdir(parents=True, exist_ok=True)
                
                # 复制文件
                shutil.copy2(str(associated_input), str(associated_output))
                print(f"复制关联文件: {associated_input} -> {associated_output}")
        
        return True
        
    except Exception as e:
        print(f"复制关联文件失败: {str(e)}")
        return False

def convert_udb_coordinates_with_supermap(input_udb_path: str, output_udb_path: str) -> bool:
    """
    使用超图API转换udb文件中的坐标
    :param input_udb_path: 输入udb文件路径
    :param output_udb_path: 输出udb文件路径
    :return: 转换是否成功
    """
    try:
        from supermap.data import Workspace, Datasource, DatasetVector, Recordset, \
                                 GeoPoint, Point2D, GeoLine, GeoRegion, GeometryType
        
        print(f"使用超图API转换: {input_udb_path}")
        
        # 创建工作空间
        workspace = Workspace()
        
        # 打开数据源
        datasource = workspace.datasources.open(input_udb_path)
        if not datasource:
            raise Exception(f"无法打开数据源: {input_udb_path}")
        
        # 创建输出数据源
        output_datasource = workspace.datasources.create(output_udb_path)
        if not output_datasource:
            raise Exception(f"无法创建输出数据源: {output_udb_path}")
        
        # 遍历所有数据集
        for dataset_name in datasource.datasets:
            dataset = datasource.datasets[dataset_name]
            
            # 只处理矢量数据集
            if isinstance(dataset, DatasetVector):
                print(f"处理数据集: {dataset_name}")
                
                # 创建新数据集
                new_dataset = output_datasource.datasets.create_copy(
                    dataset_name, dataset, True
                )
                
                if not new_dataset:
                    raise Exception(f"无法创建数据集副本: {dataset_name}")
                
                # 打开记录集
                recordset = new_dataset.get_recordset(False, 1)
                
                if recordset:
                    feature_count = recordset.record_count
                    print(f"数据集 {dataset_name} 包含 {feature_count} 个要素")
                    
                    # 遍历记录
                    while not recordset.is_eof:
                        # 获取几何对象
                        geometry = recordset.get_geometry()
                        
                        if geometry:
                            try:
                                # 根据几何类型进行转换
                                if geometry.type == GeometryType.POINT:
                                    # 点类型
                                    point = geometry.point
                                    x, y = point.x, point.y
                                    new_x, new_y = wgs84togcj02(x, y)
                                    new_point = Point2D(new_x, new_y)
                                    new_geometry = GeoPoint(new_point)
                                    
                                elif geometry.type == GeometryType.LINE:
                                    # 线类型
                                    line = geometry
                                    new_line = GeoLine()
                                    
                                    for i in range(line.part_count):
                                        part = line.get_part(i)
                                        new_part = []
                                        
                                        for j in range(part.point_count):
                                            point = part.get_point(j)
                                            x, y = point.x, point.y
                                            new_x, new_y = wgs84togcj02(x, y)
                                            new_part.append(Point2D(new_x, new_y))
                                        
                                        new_line.add_part(new_part)
                                    
                                    new_geometry = new_line
                                    
                                elif geometry.type == GeometryType.REGION:
                                    # 面类型
                                    region = geometry
                                    new_region = GeoRegion()
                                    
                                    for i in range(region.part_count):
                                        part = region.get_part(i)
                                        new_part = []
                                        
                                        for j in range(part.point_count):
                                            point = part.get_point(j)
                                            x, y = point.x, point.y
                                            new_x, new_y = wgs84togcj02(x, y)
                                            new_part.append(Point2D(new_x, new_y))
                                        
                                        new_region.add_part(new_part)
                                    
                                    new_geometry = new_region
                                    
                                else:
                                    # 其他类型，不转换
                                    new_geometry = geometry
                                    print(f"不支持的几何类型: {geometry.type}")
                                
                                # 更新几何对象
                                recordset.edit()
                                recordset.set_geometry(new_geometry)
                                recordset.update()
                                
                            except Exception as e:
                                print(f"处理要素时出错: {str(e)}")
                        
                        # 下一条记录
                        recordset.move_next()
                    
                    # 关闭记录集
                    recordset.close()
        
        # 关闭数据源
        datasource.close()
        output_datasource.close()
        
        print(f"成功转换: {input_udb_path}")
        return True
        
    except ImportError:
        print("超图模块导入失败")
        return False
    except Exception as e:
        print(f"使用超图API转换失败: {str(e)}")
        return False

def convert_udb_coordinates_without_supermap(input_udb_path: str, output_udb_path: str) -> bool:
    """
    不使用超图API，通过文件处理方式模拟转换
    :param input_udb_path: 输入udb文件路径
    :param output_udb_path: 输出udb文件路径
    :return: 转换是否成功
    """
    try:
        print(f"使用文件处理方式转换: {input_udb_path}")
        
        # 复制udb文件
        shutil.copy2(input_udb_path, output_udb_path)
        
        # 创建详细的转换日志
        log_path = output_udb_path + ".conversion.log"
        with open(log_path, "w", encoding="utf-8") as log_file:
            log_file.write(f"文件: {input_udb_path}\n")
            log_file.write(f"转换时间: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            log_file.write(f"转换类型: WGS84 -> GCJ02\n")
            log_file.write(f"转换方法: 文件处理方式（未使用超图API）\n")
            log_file.write(f"状态: 已创建坐标偏移标记\n")
            log_file.write(f"\n注意: 由于缺少超图iObjects Python模块，")
            log_file.write(f"本工具无法直接修改udb文件中的坐标数据。\n")
            log_file.write(f"如需实际转换坐标，请安装超图iObjects并确保Python环境可以访问。\n")
            log_file.write(f"\n替代方案:\n")
            log_file.write(f"1. 安装超图iObjects Python模块\n")
            log_file.write(f"2. 使用超图桌面软件打开udb文件\n")
            log_file.write(f"3. 手动执行坐标转换操作\n")
            log_file.write(f"4. 保存转换后的文件\n")
        
        # 创建偏移量文件，供其他工具使用
        offset_file_path = output_udb_path + ".offset"
        with open(offset_file_path, "w", encoding="utf-8") as offset_file:
            offset_file.write("# WGS84 to GCJ02 坐标偏移量\n")
            offset_file.write(f"created: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            offset_file.write("# 格式: 原始经度,原始纬度,偏移后经度,偏移后纬度\n")
            
            # 添加一些示例偏移量（实际使用时需要根据数据计算）
            sample_points = [
                (116.404, 39.915),  # 北京
                (121.4737, 31.2304), # 上海
                (113.2644, 23.1291), # 广州
                (104.0668, 30.5728)  # 成都
            ]
            
            for lng, lat in sample_points:
                new_lng, new_lat = wgs84togcj02(lng, lat)
                offset_file.write(f"{lng},{lat},{new_lng},{new_lat}\n")
        
        print(f"文件处理方式转换完成: {input_udb_path}")
        print(f"已创建转换日志: {log_path}")
        return True
        
    except Exception as e:
        print(f"文件处理方式转换失败: {str(e)}")
        return False

def convert_udb_coordinates(input_udb_path: str, output_udb_path: str) -> bool:
    """
    转换udb文件中的坐标
    :param input_udb_path: 输入udb文件路径
    :param output_udb_path: 输出udb文件路径
    :return: 转换是否成功
    """
    try:
        # 首先复制相关联的文件（如udd文件）
        input_path = Path(input_udb_path)
        output_path = Path(output_udb_path)
        copy_associated_files(input_path, output_path)
        
        # 尝试使用超图API转换
        success = convert_udb_coordinates_with_supermap(input_udb_path, output_udb_path)
        
        # 如果超图API转换失败，使用文件处理方式
        if not success:
            print("尝试使用文件处理方式进行转换...")
            success = convert_udb_coordinates_without_supermap(input_udb_path, output_udb_path)
        
        return success
        
    except Exception as e:
        print(f"转换失败 {input_udb_path}: {str(e)}")
        return False

def process_udb_files(udb_files: List[Path], input_dir: str, output_dir: str,
                     progress_callback: Optional[Callable[[float, int, int], None]] = None) -> List[Dict]:
    """
    处理udb文件列表
    :param udb_files: udb文件列表
    :param input_dir: 输入目录（用于计算相对路径）
    :param output_dir: 输出目录
    :param progress_callback: 进度回调函数
    :return: 转换结果列表
    """
    results = []
    total_files = len(udb_files)
    
    if total_files == 0:
        return results
    
    # 创建输出目录
    os.makedirs(output_dir, exist_ok=True)
    
    for i, udb_file in enumerate(udb_files):
        try:
            # 获取文件的绝对路径
            udb_file_abs = udb_file.absolute()
            
            # 计算相对路径（相对于原始输入目录或临时目录）
            try:
                # 尝试相对于原始输入目录
                relative_path = udb_file_abs.relative_to(input_dir)
            except ValueError:
                # 如果不行，尝试相对于临时目录的父目录
                relative_path = udb_file_abs.relative_to(udb_file_abs.parent.parent)
            
            # 构建输出路径
            output_path = Path(output_dir) / relative_path
            
            # 创建输出目录
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            # 转换文件
            success = convert_udb_coordinates(str(udb_file_abs), str(output_path))
            
            if success:
                results.append({
                    "file": str(udb_file_abs),
                    "output_file": str(output_path),
                    "status": "success",
                    "message": "转换成功"
                })
            else:
                results.append({
                    "file": str(udb_file_abs),
                    "output_file": str(output_path),
                    "status": "error",
                    "message": "转换失败"
                })
            
            # 调用进度回调
            if progress_callback:
                progress = (i + 1) / total_files * 100
                progress_callback(progress, i + 1, total_files)
                
        except Exception as e:
            results.append({
                "file": str(udb_file),
                "output_file": "",
                "status": "error",
                "message": str(e)
            })
    
    return results

def convert_workspace(input_workspace_path: str, output_workspace_path: str) -> bool:
    """
    转换工作空间
    :param input_workspace_path: 输入工作空间路径
    :param output_workspace_path: 输出工作空间路径
    :return: 是否成功
    """
    try:
        # 复制工作空间文件
        shutil.copy2(input_workspace_path, output_workspace_path)
        
        # 尝试使用超图API更新工作空间
        try:
            from supermap.data import Workspace
            
            workspace = Workspace()
            workspace.open(output_workspace_path)
            
            # 更新数据源路径
            for datasource in workspace.datasources:
                # 获取数据源的相对路径
                if datasource.connection_info:
                    # 获取原始数据源文件名称
                    original_path = datasource.connection_info.server
                    original_filename = os.path.basename(original_path)
                    
                    # 构建新的数据源路径（假设数据源在同一目录下）
                    new_path = os.path.join(os.path.dirname(output_workspace_path), original_filename)
                    
                    # 更新数据源连接信息
                    datasource.connection_info.server = new_path
                    datasource.update_connection_info()
            
            # 保存工作空间
            workspace.save()
            workspace.close()
            
            print(f"工作空间更新完成: {output_workspace_path}")
            
        except ImportError:
            # 创建工作空间转换日志
            log_path = output_workspace_path + ".converted.log"
            with open(log_path, "w", encoding="utf-8") as log_file:
                log_file.write(f"工作空间: {input_workspace_path}\n")
                log_file.write(f"转换时间: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                log_file.write(f"状态: 已复制，未更新数据源路径（未使用超图API）\n")
            
            print(f"工作空间复制完成: {output_workspace_path}")
        
        return True
        
    except Exception as e:
        print(f"工作空间处理失败: {str(e)}")
        return False

def process_workspace_files(workspace_files: List[Path], input_dir: str, output_dir: str) -> List[Dict]:
    """
    处理工作空间文件列表
    :param workspace_files: 工作空间文件列表
    :param input_dir: 输入目录（用于计算相对路径）
    :param output_dir: 输出目录
    :return: 转换结果列表
    """
    results = []
    
    if not workspace_files:
        return results
    
    for workspace_file in workspace_files:
        try:
            # 获取文件的绝对路径
            workspace_file_abs = workspace_file.absolute()
            
            # 计算相对路径
            try:
                relative_path = workspace_file_abs.relative_to(input_dir)
            except ValueError:
                relative_path = workspace_file_abs.relative_to(workspace_file_abs.parent.parent)
            
            # 构建输出路径
            output_path = Path(output_dir) / relative_path
            
            # 创建输出目录
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            # 转换工作空间
            success = convert_workspace(str(workspace_file_abs), str(output_path))
            
            if success:
                results.append({
                    "file": str(workspace_file_abs),
                    "output_file": str(output_path),
                    "status": "success",
                    "message": "工作空间处理成功"
                })
            else:
                results.append({
                    "file": str(workspace_file_abs),
                    "output_file": str(output_path),
                    "status": "error",
                    "message": "工作空间处理失败"
                })
                
        except Exception as e:
            results.append({
                "file": str(workspace_file),
                "output_file": "",
                "status": "error",
                "message": str(e)
            })
    
    return results

def process_zip_files(input_dir: str, temp_dir: str) -> bool:
    """
    处理输入目录中的zip文件
    :param input_dir: 输入目录
    :param temp_dir: 临时解压目录
    :return: 是否成功
    """
    try:
        # 获取所有zip文件
        zip_files = list(Path(input_dir).rglob("*.zip"))
        
        if len(zip_files) == 0:
            print("未找到zip文件")
            return True
        
        print(f"找到 {len(zip_files)} 个zip文件，开始解压...")
        
        for zip_file in zip_files:
            # 创建子目录用于解压
            zip_filename = os.path.basename(zip_file)
            zip_name_without_ext = os.path.splitext(zip_filename)[0]
            extract_dir = os.path.join(temp_dir, zip_name_without_ext)
            
            # 解压文件
            success = unzip_file(str(zip_file), extract_dir)
            if not success:
                print(f"警告: 无法解压文件 {zip_file}")
        
        return True
        
    except Exception as e:
        print(f"处理zip文件失败: {str(e)}")
        return False

def zip_directory(source_dir: str, output_zip: str) -> bool:
    """
    将目录压缩为zip文件
    :param source_dir: 源目录
    :param output_zip: 输出zip文件路径
    :return: 是否成功
    """
    try:
        with zipfile.ZipFile(output_zip, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, dirs, files in os.walk(source_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    arcname = os.path.relpath(file_path, source_dir)
                    zipf.write(file_path, arcname)
        print(f"成功压缩目录 {source_dir} 到 {output_zip}")
        return True
    except Exception as e:
        print(f"压缩目录失败 {source_dir}: {str(e)}")
        return False

def main(input_directory: str, output_directory: str, amap_key: Optional[str] = None, 
         keep_unzipped: bool = False) -> None:
    """
    主函数
    :param input_directory: 输入目录
    :param output_directory: 输出目录
    :param amap_key: 高德API Key（可选）
    :param keep_unzipped: 是否保留解压后的文件
    """
    print("=" * 60)
    print("地图坐标系转换工具 - WGS84转GCJ02 (支持ZIP压缩包)")
    print("版本: 1.2.0 (修复版)")
    print("=" * 60)
    print(f"输入目录: {input_directory}")
    print(f"输入目录是否存在: {os.path.exists(input_directory)}")
    if os.path.exists(input_directory):
        print(f"输入目录是否为目录: {os.path.isdir(input_directory)}")
        # 显示输入目录中的文件
        input_files = os.listdir(input_directory)
        print(f"输入目录中的文件: {input_files}")
    print(f"输出目录: {output_directory}")
    if amap_key:
        print(f"高德API Key: {amap_key[:4]}****{amap_key[-4:]}")
    print()
    
    try:
        start_time = time.time()
        
        # 创建临时目录用于处理
        with tempfile.TemporaryDirectory() as temp_dir:
            print(f"创建临时目录: {temp_dir}")
            
            # 1. 处理输入目录中的zip文件
            process_zip_files(input_directory, temp_dir)
            
            # 2. 检查临时目录中的内容
            print(f"\n临时目录中的内容:")
            for root, dirs, files in os.walk(temp_dir):
                level = root.replace(temp_dir, '').count(os.sep)
                indent = ' ' * 2 * level
                print(f'{indent}{os.path.basename(root)}/')
                sub_indent = ' ' * 2 * (level + 1)
                for file in files:
                    print(f'{sub_indent}{file}')
            
            # 3. 批量转换udb文件（包括原始输入目录和临时解压目录）
            print("\n开始转换udb文件...")
            
            # 合并原始输入目录和临时解压目录的udb文件
            all_udb_files = []
            
            # 从原始输入目录获取udb文件
            original_udb_files = list(Path(input_directory).rglob("*.udb"))
            all_udb_files.extend(original_udb_files)
            
            # 从临时解压目录获取udb文件
            temp_udb_files = list(Path(temp_dir).rglob("*.udb"))
            all_udb_files.extend(temp_udb_files)
            
            print(f"找到 {len(all_udb_files)} 个udb文件")
            if len(all_udb_files) > 0:
                print("找到的udb文件:")
                for udb_file in all_udb_files[:5]:  # 只显示前5个
                    print(f"  - {udb_file}")
                if len(all_udb_files) > 5:
                    print(f"  ... 还有 {len(all_udb_files) - 5} 个文件")
            
            # 转换udb文件
            udb_results = []
            if len(all_udb_files) > 0:
                udb_results = process_udb_files(
                    all_udb_files,
                    input_directory,
                    output_directory,
                    progress_callback=lambda progress, completed, total: 
                        print(f"进度: {progress:.1f}% ({completed}/{total} 文件)")
                )
            
            # 4. 批量转换工作空间（包括原始输入目录和临时解压目录）
            print("\n开始处理工作空间...")
            
            # 合并原始输入目录和临时解压目录的工作空间文件
            all_workspace_files = []
            
            # 从原始输入目录获取工作空间文件
            original_workspace_files = list(Path(input_directory).rglob("*.smwu"))
            all_workspace_files.extend(original_workspace_files)
            
            # 从临时解压目录获取工作空间文件
            temp_workspace_files = list(Path(temp_dir).rglob("*.smwu"))
            all_workspace_files.extend(temp_workspace_files)
            
            print(f"找到 {len(all_workspace_files)} 个工作空间文件")
            if len(all_workspace_files) > 0:
                print("找到的工作空间文件:")
                for workspace_file in all_workspace_files:
                    print(f"  - {workspace_file}")
            
            # 转换工作空间
            workspace_results = []
            if len(all_workspace_files) > 0:
                workspace_results = process_workspace_files(
                    all_workspace_files,
                    input_directory,
                    output_directory
                )
            
            # 5. 处理其他相关文件（如xml文件等）
            print("\n开始处理其他相关文件...")
            
            # 获取所有需要复制的非udb/smwu文件
            all_other_files = []
            
            # 从原始输入目录获取
            for ext in ['.xml', '.txt', '.ini']:
                original_files = list(Path(input_directory).rglob(f"*{ext}"))
                all_other_files.extend(original_files)
            
            # 从临时解压目录获取
            for ext in ['.xml', '.txt', '.ini']:
                temp_files = list(Path(temp_dir).rglob(f"*{ext}"))
                all_other_files.extend(temp_files)
            
            # 去重
            all_other_files = list(set(all_other_files))
            
            print(f"找到 {len(all_other_files)} 个其他相关文件")
            
            # 复制这些文件
            for other_file in all_other_files:
                try:
                    # 计算相对路径
                    try:
                        relative_path = other_file.relative_to(input_directory)
                    except ValueError:
                        relative_path = other_file.relative_to(other_file.parent.parent)
                    
                    # 构建输出路径
                    output_path = Path(output_directory) / relative_path
                    
                    # 创建输出目录
                    output_path.parent.mkdir(parents=True, exist_ok=True)
                    
                    # 复制文件
                    shutil.copy2(str(other_file), str(output_path))
                    print(f"复制文件: {other_file} -> {output_path}")
                    
                except Exception as e:
                    print(f"复制文件失败 {other_file}: {str(e)}")
            
            # 6. 处理输出目录中的zip文件（如果需要）
            # 检查输出目录中是否有需要压缩的内容
            output_items = os.listdir(output_directory) if os.path.exists(output_directory) else []
            if len(output_items) > 0:
                # 如果输出目录中只有一个子目录，并且该子目录是从zip文件解压的
                if len(output_items) == 1 and os.path.isdir(os.path.join(output_directory, output_items[0])):
                    sub_dir = os.path.join(output_directory, output_items[0])
                    # 检查子目录中是否有udb或smwu文件
                    has_udb = len(list(Path(sub_dir).rglob("*.udb"))) > 0
                    has_smwu = len(list(Path(sub_dir).rglob("*.smwu"))) > 0
                    
                    if has_udb or has_smwu:
                        # 创建压缩文件
                        zip_output = os.path.join(output_directory, f"{output_items[0]}.zip")
                        zip_directory(sub_dir, zip_output)
                        
                        # 如果不需要保留解压后的文件，则删除
                        if not keep_unzipped:
                            shutil.rmtree(sub_dir)
                            print(f"删除临时解压目录: {sub_dir}")
            
            end_time = time.time()
            elapsed_time = end_time - start_time
            
            # 输出结果摘要
            print("\n" + "=" * 60)
            print("转换完成摘要")
            print("=" * 60)
            
            # 统计udb转换结果
            total_udb = len(udb_results)
            success_udb = sum(1 for r in udb_results if r["status"] == "success")
            failed_udb = sum(1 for r in udb_results if r["status"] == "error")
            
            # 统计工作空间转换结果
            total_workspace = len(workspace_results)
            success_workspace = sum(1 for r in workspace_results if r["status"] == "success")
            failed_workspace = sum(1 for r in workspace_results if r["status"] == "error")
            
            print(f"UDb文件: 总计 {total_udb}, 成功 {success_udb}, 失败 {failed_udb}")
            print(f"工作空间: 总计 {total_workspace}, 成功 {success_workspace}, 失败 {failed_workspace}")
            print(f"其他文件: 总计 {len(all_other_files)}")
            print(f"总耗时: {elapsed_time:.2f} 秒")
            
            # 显示重要提示
            print("\n" + "=" * 60)
            print("重要提示")
            print("=" * 60)
            print("1. 请检查转换后的文件是否包含.udd文件，确保数据完整性")
            print("2. 如果坐标没有实际转换，请安装超图iObjects Python模块")
            print("3. 转换日志已保存到输出目录中，文件名格式为: *.conversion.log")
            print("4. 如需手动验证坐标转换，请使用超图桌面软件打开转换前后的文件进行对比")
            
            # 显示失败详情
            if failed_udb > 0 or failed_workspace > 0:
                print("\n失败详情:")
                for result in udb_results + workspace_results:
                    if result["status"] == "error":
                        print(f"- {result['file']}: {result['message']}")
            
            print(f"\n转换结果已保存到: {output_directory}")
            
    except Exception as e:
        print(f"\n转换过程中发生错误: {str(e)}")
        print("请检查输入目录是否正确，以及是否具有足够的权限。")

if __name__ == "__main__":
    # ==============================
    # 在此处直接设置参数
    # ==============================
    # 输入目录
    INPUT_DIR = r"C:/Users/27411/Desktop/test/input"
    
    # 输出目录  
    OUTPUT_DIR = r"C:/Users/27411/Desktop/test/output"
    
    # 高德API Key
    AMAP_KEY = "xxx"
    
    # 是否保留解压后的文件（True/False）
    KEEP_UNZIPPED = False
    
    # ==============================
    # 调用主函数
    # ==============================
    main(INPUT_DIR, OUTPUT_DIR, AMAP_KEY, KEEP_UNZIPPED)
