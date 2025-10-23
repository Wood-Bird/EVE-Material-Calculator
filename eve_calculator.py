#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EVE边境材料计算系统 - 完整独立版
整合批处理功能，支持外部CSV文件
"""

import json
import os
import sys
import csv
import math
from pathlib import Path
import chardet
from abc import ABC, abstractmethod
from typing import Dict, List, Set, Optional, Any


def get_resource_path(relative_path):
    """获取资源文件的绝对路径，支持打包后的exe和开发环境"""
    try:
        # 打包后的exe环境
        base_path = sys._MEIPASS
    except Exception:
        # 开发环境
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)


def get_data_path(filename):
    """获取数据文件的路径（与exe同目录）"""
    if getattr(sys, 'frozen', False):
        # 打包后的exe，获取exe所在目录
        base_path = os.path.dirname(sys.executable)
    else:
        # 开发环境，使用当前脚本所在目录
        base_path = os.path.dirname(os.path.abspath(__file__))

    return os.path.join(base_path, filename)


# 设置控制台编码和标题（原bat文件功能）
if os.name == 'nt':  # Windows系统
    os.system('chcp 65001 > nul')
    os.system('title EVE边境材料计算系统')

print("正在启动EVE边境材料计算系统...")


class ProductionStrategy(ABC):
    """生产策略抽象基类"""

    @abstractmethod
    def calculate_production_time(self, facility_stats: Dict, facility_configs: Dict) -> float:
        """计算生产时间"""
        pass

    @abstractmethod
    def get_display_name(self) -> str:
        """获取显示名称"""
        pass

    @abstractmethod
    def get_description(self) -> str:
        """获取策略描述"""
        pass


class ParallelProductionStrategy(ProductionStrategy):
    """并行生产策略 - 每条生产线独立工作"""

    def calculate_production_time(self, facility_stats: Dict, facility_configs: Dict) -> float:
        """计算并行生产时间"""
        max_time = 0
        for facility, stats in facility_stats.items():
            config = facility_configs.get(facility, {})
            count = config.get('count', 1)

            # 并行生产时间 = 总时间 / 生产线数量
            parallel_time = stats['total_time'] / count

            if parallel_time > max_time:
                max_time = parallel_time

        return max_time

    def get_display_name(self) -> str:
        return "并行生产"

    def get_description(self) -> str:
        return "每条生产线独立工作，同时生产不同物品"


class SerialProductionStrategy(ProductionStrategy):
    """串联生产策略 - 生产线按顺序处理任务"""

    def calculate_production_time(self, facility_stats: Dict, facility_configs: Dict) -> float:
        """计算串联生产时间"""
        total_time = 0
        for facility, stats in facility_stats.items():
            config = facility_configs.get(facility, {})
            count = config.get('count', 1)

            # 串联生产时间 = 每条生产线的总时间之和
            # 假设串联后可以连续生产，没有等待时间
            serial_time = stats['total_time']

            total_time += serial_time

        return total_time

    def get_display_name(self) -> str:
        return "串联生产"

    def get_description(self) -> str:
        return "生产线按顺序处理任务，适合自动化流水线"


class HybridProductionStrategy(ProductionStrategy):
    """混合生产策略 - 部分并行，部分串联"""

    def calculate_production_time(self, facility_stats: Dict, facility_configs: Dict) -> float:
        """计算混合生产时间"""
        # 按设施类型分组
        facility_groups = {}
        for facility, stats in facility_stats.items():
            # 提取设施类型（去掉大小）
            facility_type = facility.split('-')[0] if '-' in facility else facility

            if facility_type not in facility_groups:
                facility_groups[facility_type] = []
            facility_groups[facility_type].append((facility, stats))

        # 计算每组的最长时间
        group_times = []
        for facility_type, facilities in facility_groups.items():
            group_time = 0
            for facility, stats in facilities:
                config = facility_configs.get(facility, {})
                count = config.get('count', 1)

                # 组内并行，组间串联
                facility_time = stats['total_time'] / count
                group_time += facility_time

            group_times.append(group_time)

        return max(group_times) if group_times else 0

    def get_display_name(self) -> str:
        return "混合生产"

    def get_description(self) -> str:
        return "同类型生产线并行，不同类型生产线串联"


class ProductionOptimizer:
    """生产优化器 - 负责选择最优生产策略"""

    def __init__(self):
        self.strategies = {
            'parallel': ParallelProductionStrategy(),
            'serial': SerialProductionStrategy(),
            'hybrid': HybridProductionStrategy()
        }

    def get_available_strategies(self) -> Dict[str, Any]:
        """获取可用策略"""
        return {key: {
            'name': strategy.get_display_name(),
            'description': strategy.get_description()
        } for key, strategy in self.strategies.items()}

    def calculate_optimal_strategy(self, facility_stats: Dict, facility_configs: Dict) -> Dict[str, Any]:
        """计算最优策略"""
        results = {}

        for strategy_name, strategy in self.strategies.items():
            time = strategy.calculate_production_time(facility_stats, facility_configs)
            results[strategy_name] = {
                'time': time,
                'name': strategy.get_display_name(),
                'description': strategy.get_description()
            }

        # 找出最优策略（时间最短）
        best_strategy = min(results.items(), key=lambda x: x[1]['time'])

        return {
            'all_strategies': results,
            'best_strategy': best_strategy[0],
            'best_time': best_strategy[1]['time'],
            'best_name': best_strategy[1]['name']
        }


class Material:
    """材料定义"""

    def __init__(self, id, name_zh, name_en, is_raw=False, description=""):
        self.id = id
        self.name_zh = name_zh
        self.name_en = name_en
        self.is_raw = is_raw
        self.description = description

    def __str__(self):
        return f"{self.name_zh} ({self.name_en})"

    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'name_zh': self.name_zh,
            'name_en': self.name_en,
            'is_raw': self.is_raw,
            'description': self.description
        }


class Recipe:
    """配方定义"""

    def __init__(self, id, name, output_materials, input_materials, production_time,
                 facility_type="", facility_size="", description=""):
        self.id = id
        self.name = name
        self.output_materials = output_materials  # 字典：材料ID -> 数量
        self.input_materials = input_materials  # 字典：材料ID -> 数量
        self.production_time = production_time  # 秒
        self.facility_type = facility_type
        self.facility_size = facility_size
        self.description = description

    def __str__(self):
        facility_desc = f"{self.facility_type}"
        if self.facility_size:
            facility_desc += f"-{self.facility_size}"
        return f"{self.name} (时间: {self.production_time}秒, 设施: {facility_desc})"

    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'name': self.name,
            'output_materials': self.output_materials,
            'input_materials': self.input_materials,
            'production_time': self.production_time,
            'facility_type': self.facility_type,
            'facility_size': self.facility_size,
            'description': self.description
        }


class ProductionNode:
    """生产节点 - 表示生产链中的一个环节"""

    def __init__(self, material_id, quantity, recipe=None, level=0):
        self.material_id = material_id
        self.quantity = quantity
        self.recipe = recipe
        self.level = level
        self.children = []  # 子节点列表
        self.production_time = 0
        self.runs_needed = 0

        if recipe:
            # 计算需要运行多少次配方
            output_qty = recipe.output_materials.get(material_id, 1)
            self.runs_needed = math.ceil(quantity / output_qty)
            self.production_time = self.runs_needed * recipe.production_time


class MaterialDatabase:
    """材料数据库 - 从CSV文件加载"""

    def __init__(self, data_dir="data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)

        # 使用get_data_path获取CSV文件路径
        self.csv_file = Path(get_data_path("recipes.csv"))
        self.materials_file = self.data_dir / "materials.json"
        self.recipes_file = self.data_dir / "recipes.json"

        self.materials = {}
        self.recipes = {}  # 材料ID -> [配方列表]

        # 检查CSV文件是否存在，如果不存在则创建
        if not self.csv_file.exists():
            print(f"未找到CSV文件 {self.csv_file}，正在创建示例CSV文件...")
            self.create_sample_csv()

        self.load_data()

    def detect_encoding(self):
        """检测文件编码"""
        try:
            with open(self.csv_file, 'rb') as f:
                raw_data = f.read()
                result = chardet.detect(raw_data)
                encoding = result['encoding']
                confidence = result['confidence']
                print(f"检测到文件编码: {encoding} (置信度: {confidence:.2f})")
                return encoding if confidence > 0.7 else 'utf-8'
        except Exception as e:
            print(f"编码检测失败: {e}，使用默认编码utf-8")
            return 'utf-8'

    def create_sample_csv(self):
        """创建示例CSV文件"""
        try:
            # 定义示例数据 - 按照生产线类型排序
            sample_data = [
                # 生产线类型,产物1名称,产物1数量,产物2名称,产物2数量,产物3名称,产物3数量,材料1名称,材料1数量,材料2名称,材料2数量,材料3名称,材料3数量,单位生产时间(秒)
                ["生产线类型", "产物1名称", "产物1数量", "产物2名称", "产物2数量", "产物3名称", "产物3数量",
                 "材料1名称", "材料1数量", "材料2名称", "材料2数量", "材料3名称", "材料3数量", "单位生产时间(秒)"],
                ["湖荂儂L", "Eu-90 fuel", "600", "", "", "", "", "Eu-40 fuel", "600", "Catalytic Dust", "60", "", "",
                 "35"],
                ["湖荂儂L", "Packaged Carbon Weave", "1", "", "", "", "", "Batched Carbon Weave", "10", "", "", "", "",
                 "37"],
                ["湖荂儂L", "Packaged ReinforcedAlloys", "1", "", "", "", "", "Batched Reinforced Alloys", "10", "", "",
                 "", "", "32"],
                ["湖荂儂L", "Packaged ThermalComposites", "1", "", "", "", "", "Batched ThermalComposites", "10", "",
                 "", "", "", "32"],
                ["湖荂儂L", "Packaged Printed Circuits", "1", "", "", "", "", "Batched Printed Circuits", "10", "", "",
                 "", "", "24"],
                ["湖荂儂L", "Equilibrium Program Frame", "1", "", "", "", "", "Still Knot", "1", "Echo Chamber", "1",
                 "Cell Weave", "1347", "126"],
                ["湖荂儂L", "Coilgun Ammo 1(M)", "100", "", "", "", "", "Reinforced Alloys", "7", "", "", "", "", "13"],
                ["湖荂儂L", "Rapid Plasma Ammo 1(M)", "100", "", "", "", "", "Reinforced Alloys", "4", "Sulfides",
                 "800", "", "", "13"],
                ["湖荂儂L", "Howitzer Ammo 1(M)", "1", "", "", "", "", "Reinforced Alloys", "6", "Sulfides", "400", "",
                 "", "13"],
                ["湖荂儂L", "EM Disintegrator Charge(M)", "1", "", "", "", "", "Heavy Metals", "6", "Precious Metals",
                 "20", "", "", "3"],
                ["湖荂儂C", "A", "1", "", "", "", "", "B", "12", "C", "50", "", "", "20"],
                ["湖荂儂C", "X", "1", "呯邾", "9", "", "", "A", "10", "", "", "", "", "60"],
            ]

            # 写入CSV文件 - 使用逗号分隔，UTF-8编码
            with open(self.csv_file, 'w', encoding='utf-8', newline='') as f:
                writer = csv.writer(f)
                # 写入数据
                writer.writerows(sample_data)

            print(f"示例CSV文件已创建: {self.csv_file}")
            print("您可以根据需要修改此文件，然后重新启动程序或选择重新加载CSV数据。")
            return True

        except Exception as e:
            print(f"创建示例CSV文件失败: {e}")
            return False

    def load_data(self):
        """从CSV文件加载数据"""
        try:
            # 首先尝试从JSON加载（如果存在且比CSV新）
            if (self.materials_file.exists() and
                    self.recipes_file.exists() and
                    self.materials_file.stat().st_mtime > self.csv_file.stat().st_mtime and
                    self.recipes_file.stat().st_mtime > self.csv_file.stat().st_mtime):

                # 从JSON加载材料数据
                with open(self.materials_file, 'r', encoding='utf-8') as f:
                    materials_data = json.load(f)
                    for material_id, data in materials_data.items():
                        self.materials[material_id] = Material(**data)

                # 从JSON加载配方数据
                with open(self.recipes_file, 'r', encoding='utf-8') as f:
                    recipes_data = json.load(f)
                    for material_id, recipes_list in recipes_data.items():
                        self.recipes[material_id] = []
                        for recipe_data in recipes_list:
                            self.recipes[material_id].append(Recipe(**recipe_data))

                print(
                    f"从缓存加载数据库: {len(self.materials)}种材料, {sum(len(r) for r in self.recipes.values())}个配方")
                return True
            else:
                # 从CSV文件加载
                return self.load_from_csv()

        except Exception as e:
            print(f"数据库加载失败: {e}")
            # 尝试从CSV重新加载
            return self.load_from_csv()

    def load_from_csv(self):
        """从CSV文件加载数据"""
        try:
            print("正在从CSV文件加载数据...")

            # 检测文件编码
            encoding = self.detect_encoding()
            print(f"使用编码: {encoding}")

            # 清空现有数据
            self.materials.clear()
            self.recipes.clear()

            # 材料ID计数器
            material_id_counter = 1
            recipe_id_counter = 1

            # 用于跟踪材料名称到ID的映射
            material_name_to_id = {}

            # 首先收集所有材料名称
            with open(self.csv_file, 'r', encoding=encoding) as f:
                # 使用逗号分隔
                reader = csv.DictReader(f)

                # 获取表头并尝试修复乱码
                fieldnames = reader.fieldnames
                print(f"检测到的表头: {fieldnames}")

                # 尝试修复乱码表头
                fixed_fieldnames = self._fix_fieldnames(fieldnames, encoding)
                if fixed_fieldnames != fieldnames:
                    print(f"修复后的表头: {fixed_fieldnames}")
                    # 重新创建reader使用修复后的表头
                    f.seek(0)
                    next(f)  # 跳过原表头
                    reader = csv.DictReader(f, fieldnames=fixed_fieldnames)

                for row in reader:
                    # 获取生产线类型信息
                    facility = row.get('生产线类型', '').strip()
                    if not facility:
                        # 如果主要字段为空，尝试用其他可能的字段名
                        for key in row:
                            if '线' in key or '厂' in key or '设施' in key:
                                facility = row.get(key, '').strip()
                                if facility:
                                    break

                    if not facility:
                        continue  # 跳过没有生产线类型信息的行

                    # 解析设施类型和大小
                    facility_type = ""
                    facility_size = ""

                    # 生产线类型映射
                    facility_types = ["提炼厂", "船厂", "打印机", "组装厂", "湖荂儂"]  # 添加可能的乱码类型
                    facility_sizes = ["P", "S", "M", "L", "C"]

                    for f_type in facility_types:
                        if f_type in facility:
                            facility_type = f_type
                            remaining = facility.replace(f_type, "").strip()
                            if remaining in facility_sizes:
                                facility_size = remaining
                            break

                    # 如果没有匹配到已知类型，使用整个字符串作为类型
                    if not facility_type:
                        facility_type = facility

                    # 构建输出材料字典
                    output_materials = {}
                    for i in range(1, 4):
                        prod_key = f'产物{i}名称'
                        qty_key = f'产物{i}数量'

                        # 如果标准字段不存在，尝试寻找可能的字段
                        if prod_key not in row:
                            prod_key = self._find_similar_key(row, ['产物', '莉昜', '靡備'])
                        if qty_key not in row:
                            qty_key = self._find_similar_key(row, ['数量', '杅講'])

                        prod_name = row.get(prod_key, '').strip()
                        if prod_name:
                            # 清理可能的乱码字符
                            prod_name = self._clean_material_name(prod_name)
                            if prod_name not in material_name_to_id:
                                material_id = f"mat_{material_id_counter:04d}"
                                material_name_to_id[prod_name] = material_id
                                self.materials[material_id] = Material(
                                    id=material_id,
                                    name_zh=prod_name,
                                    name_en=prod_name,
                                    is_raw=False,
                                    description=""
                                )
                                material_id_counter += 1

                            prod_id = material_name_to_id.get(prod_name)
                            prod_qty_str = row.get(qty_key, '').strip()
                            if prod_id and prod_qty_str:
                                try:
                                    prod_qty = float(prod_qty_str)
                                    output_materials[prod_id] = prod_qty
                                except ValueError:
                                    print(f"警告: 产物{i}数量无效: {prod_qty_str}")

                    # 如果没有输出材料，跳过此行
                    if not output_materials:
                        continue

                    # 构建输入材料字典
                    input_materials = {}
                    for i in range(1, 4):
                        mat_key = f'材料{i}名称'
                        qty_key = f'材料{i}数量'

                        # 如果标准字段不存在，尝试寻找可能的字段
                        if mat_key not in row:
                            mat_key = self._find_similar_key(row, ['材料', '第蹋', '靡備'])
                        if qty_key not in row:
                            qty_key = self._find_similar_key(row, ['数量', '杅講'])

                        mat_name = row.get(mat_key, '').strip()
                        if mat_name:
                            # 清理可能的乱码字符
                            mat_name = self._clean_material_name(mat_name)
                            if mat_name not in material_name_to_id:
                                material_id = f"mat_{material_id_counter:04d}"
                                material_name_to_id[mat_name] = material_id
                                self.materials[material_id] = Material(
                                    id=material_id,
                                    name_zh=mat_name,
                                    name_en=mat_name,
                                    is_raw=False,
                                    description=""
                                )
                                material_id_counter += 1

                            mat_id = material_name_to_id.get(mat_name)
                            mat_qty_str = row.get(qty_key, '').strip()
                            if mat_id and mat_qty_str:
                                try:
                                    mat_qty = float(mat_qty_str)
                                    input_materials[mat_id] = mat_qty
                                except ValueError:
                                    print(f"警告: 材料{i}数量无效: {mat_qty_str}")

                    # 生产时间（秒）
                    time_key = '单位生产时间(秒)'
                    if time_key not in row:
                        time_key = self._find_similar_key(row, ['时间', '奀潔', '鏃'])

                    try:
                        production_time = float(row.get(time_key, '1').strip())
                    except ValueError:
                        print(f"警告: 生产时间无效: {row.get(time_key, '1')}")
                        production_time = 1.0

                    # 创建配方名称
                    main_output_name = list(output_materials.keys())[0]
                    main_output_mat = self.materials.get(main_output_name)
                    if main_output_mat:
                        recipe_name = f"{facility_type}{facility_size}-{main_output_mat.name_zh}"
                    else:
                        recipe_name = f"{facility_type}{facility_size}-配方"

                    # 创建配方对象
                    recipe_id = f"rec_{recipe_id_counter:04d}"
                    recipe = Recipe(
                        id=recipe_id,
                        name=recipe_name,
                        output_materials=output_materials,
                        input_materials=input_materials,
                        production_time=production_time,
                        facility_type=facility_type,
                        facility_size=facility_size,
                        description=""
                    )

                    # 为每个输出材料添加配方
                    for output_mat_id in output_materials.keys():
                        if output_mat_id not in self.recipes:
                            self.recipes[output_mat_id] = []
                        self.recipes[output_mat_id].append(recipe)

                    recipe_id_counter += 1

            # 确定哪些材料是基础材料（没有配方产出）
            for material_id, material in self.materials.items():
                material.is_raw = material_id not in self.recipes

            # 保存到JSON以便下次快速加载
            self.save_to_json()

            print(f"CSV数据加载成功: {len(self.materials)}种材料, {sum(len(r) for r in self.recipes.values())}个配方")
            return True

        except Exception as e:
            print(f"CSV文件加载失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def _fix_fieldnames(self, fieldnames, encoding):
        """尝试修复乱码表头"""
        # 常见的乱码映射
        common_fixes = {
            '汜莉盄濬倰': '生产线类型',
            '莉昜1靡備': '产物1名称',
            '莉昜1杅講': '产物1数量',
            '莉昜2靡備': '产物2名称',
            '莉昜2杅講': '产物2数量',
            '莉昜3靡備': '产物3名称',
            '莉昜3杅講': '产物3数量',
            '第蹋1靡備': '材料1名称',
            '第蹋1杅講': '材料1数量',
            '第蹋2靡備': '材料2名称',
            '第蹋2杅講': '材料2数量',
            '第蹋3靡備': '材料3名称',
            '第蹋3杅講': '材料3数量',
            '等弇汜莉奀潔(鏃)': '单位生产时间(秒)'
        }

        fixed = []
        for field in fieldnames:
            if field in common_fixes:
                fixed.append(common_fixes[field])
            else:
                fixed.append(field)

        return fixed

    def _find_similar_key(self, row, keywords):
        """在行中查找包含关键词的键"""
        for key in row:
            for keyword in keywords:
                if keyword in key:
                    return key
        return ''

    def _clean_material_name(self, name):
        """清理材料名称中的乱码字符"""
        # 这里可以添加特定的清理规则
        # 例如，移除已知的乱码字符或替换它们
        return name.strip()

    def save_to_json(self):
        """保存数据到JSON文件"""
        try:
            # 保存材料数据
            materials_data = {}
            for material_id, material in self.materials.items():
                materials_data[material_id] = material.to_dict()

            with open(self.materials_file, 'w', encoding='utf-8') as f:
                json.dump(materials_data, f, ensure_ascii=False, indent=2)

            # 保存配方数据
            recipes_data = {}
            for material_id, recipes in self.recipes.items():
                recipes_data[material_id] = [recipe.to_dict() for recipe in recipes]

            with open(self.recipes_file, 'w', encoding='utf-8') as f:
                json.dump(recipes_data, f, ensure_ascii=False, indent=2)

            return True
        except Exception as e:
            print(f"JSON保存失败: {e}")
            return False

    def search_materials(self, query, limit=5):
        """搜索材料"""
        query = query.lower()
        results = []

        for material in self.materials.values():
            if (query in material.name_zh.lower() or
                    query in material.name_en.lower() or
                    query in material.description.lower()):
                results.append(material)

        # 简单排序：完全匹配优先
        results.sort(key=lambda x: (
            query == x.name_zh.lower() or query == x.name_en.lower(),
            len(x.name_zh)
        ), reverse=True)

        return results[:limit]

    def get_material_by_name(self, name):
        """通过名称获取材料"""
        for material in self.materials.values():
            if (material.name_zh == name or
                    material.name_en.lower() == name.lower()):
                return material
        return None

    def get_recipes_for_material(self, material_id):
        """获取材料的配方列表"""
        return self.recipes.get(material_id, [])


class ProductionCalculator:
    """生产计算器"""

    def __init__(self, database):
        self.db = database
        self.visited_materials = set()  # 用于检测循环依赖
        self.optimizer = ProductionOptimizer()

    def calculate_production_plan(self, target_material_name, target_quantity,
                                  selected_recipe=None, facility_configs=None,
                                  production_strategy='parallel'):
        """计算生产计划 - 返回完整的生产树"""
        material = self.db.get_material_by_name(target_material_name)
        if not material:
            return None

        # 重置访问记录
        self.visited_materials.clear()

        # 如果是基础材料，直接返回简单计划
        if material.is_raw:
            plan = {
                'target_material': target_material_name,
                'target_quantity': target_quantity,
                'required_materials': {material.name_zh: target_quantity},
                'production_time': target_quantity * 120,  # 假设每单位120秒
                'recipe_used': None,
                'production_tree': ProductionNode(material.id, target_quantity, None, 0),
                'facility_stats': {},  # 空的生产线统计
                'facility_configs': facility_configs or {},  # 生产线配置
                'production_strategy': production_strategy
            }
            return plan

        # 获取该材料的配方
        recipes = self.db.get_recipes_for_material(material.id)
        if not recipes:
            print(f"错误：材料 {target_material_name} 没有配方，无法生产。")
            return None

        # 选择配方
        if selected_recipe is None:
            if len(recipes) == 1:
                recipe = recipes[0]
            else:
                # 让用户选择配方
                print(f"\n材料 {target_material_name} 有多个生产配方：")
                print("=" * 60)
                for i, recipe in enumerate(recipes, 1):
                    input_desc = self._format_input_materials(recipe.input_materials)
                    output_desc = self._format_output_materials(recipe.output_materials)
                    print(f"{i}. {recipe.name}")
                    print(f"   材料 → 产物: {input_desc} → {output_desc}")

                    # 格式化单个配方的生产时间
                    time_str = self._format_time(recipe.production_time)
                    print(f"   生产时间: {time_str}")

                    facility_desc = f"{recipe.facility_type}"
                    if recipe.facility_size:
                        facility_desc += f"-{recipe.facility_size}"
                    print(f"   所需设施: {facility_desc}")

                    if recipe.description:
                        print(f"   描述: {recipe.description}")
                    print()  # 配方之间空行

                while True:
                    try:
                        choice = int(input("请选择配方编号: "))
                        if 1 <= choice <= len(recipes):
                            recipe = recipes[choice - 1]
                            break
                        else:
                            print("无效选择，请重新输入。")
                    except ValueError:
                        print("请输入数字。")
        else:
            # 使用指定的配方
            recipe = selected_recipe

        # 创建生产树根节点
        root_node = ProductionNode(material.id, target_quantity, recipe, 0)

        # 递归构建生产树
        self._build_production_tree(root_node)

        # 计算生产线统计
        facility_stats = self._calculate_facility_stats(root_node)

        # 获取生产线配置
        if facility_configs is None:
            facility_configs = self._get_facility_configs(facility_stats)

        # 计算生产时间
        total_time = self._calculate_production_time(
            facility_stats, facility_configs, production_strategy)

        # 计算所有材料需求（扁平化）
        material_requirements = {}
        self._flatten_material_requirements(root_node, material_requirements)

        # 计算最优策略
        optimization_result = self.optimizer.calculate_optimal_strategy(
            facility_stats, facility_configs)

        plan = {
            'target_material': target_material_name,
            'target_quantity': target_quantity,
            'required_materials': material_requirements,
            'production_time': total_time,
            'recipe_used': recipe,
            'production_tree': root_node,
            'facility_stats': facility_stats,
            'facility_configs': facility_configs,
            'production_strategy': production_strategy,
            'optimization_result': optimization_result
        }

        return plan

    def _get_facility_configs(self, facility_stats):
        """获取用户输入的生产线配置"""
        facility_configs = {}

        if not facility_stats:
            return facility_configs

        print("\n请配置生产线：")
        print("-" * 50)

        for facility in sorted(facility_stats.keys()):
            print(f"\n配置 {facility} 生产线:")

            # 获取数量
            while True:
                try:
                    count_input = input(f"  生产线数量 (默认1): ").strip()
                    count = int(count_input) if count_input else 1
                    if count < 1:
                        print("  生产线数量必须大于0")
                        continue
                    break
                except ValueError:
                    print("  请输入有效数字")

            # 获取效率因子
            while True:
                try:
                    efficiency_input = input(f"  生产效率 (0.1-1.0, 默认1.0): ").strip()
                    efficiency = float(efficiency_input) if efficiency_input else 1.0
                    if not (0.1 <= efficiency <= 1.0):
                        print("  生产效率必须在0.1到1.0之间")
                        continue
                    break
                except ValueError:
                    print("  请输入有效数字")

            # 询问是否可以串联
            can_serial_input = input(f"  是否可以串联? (y/N): ").strip().lower()
            can_serial = can_serial_input == 'y'

            facility_configs[facility] = {
                'count': count,
                'efficiency': efficiency,
                'can_serial': can_serial
            }

        return facility_configs

    def _calculate_production_time(self, facility_stats, facility_configs, strategy):
        """根据策略计算生产时间"""
        strategy_obj = self.optimizer.strategies.get(strategy, self.optimizer.strategies['parallel'])

        # 应用效率因子
        adjusted_stats = {}
        for facility, stats in facility_stats.items():
            config = facility_configs.get(facility, {})
            efficiency = config.get('efficiency', 1.0)

            adjusted_stats[facility] = stats.copy()
            adjusted_stats[facility]['total_time'] = stats['total_time'] / efficiency

        return strategy_obj.calculate_production_time(adjusted_stats, facility_configs)

    def _build_production_tree(self, node, path=None):
        """递归构建生产树 - 防止循环依赖"""
        if path is None:
            path = []

        # 检查循环依赖
        if node.material_id in path:
            print(f"警告: 检测到循环依赖，跳过 {node.material_id}")
            return

        # 添加当前节点到路径
        path.append(node.material_id)

        if not node.recipe:
            path.pop()
            return

        # 对于每个输入材料，创建子节点
        for mat_id, quantity in node.recipe.input_materials.items():
            total_quantity = quantity * node.runs_needed
            material = self.db.materials.get(mat_id)

            if material.is_raw:
                # 基础材料，没有配方
                child_node = ProductionNode(mat_id, total_quantity, None, node.level + 1)
                node.children.append(child_node)
            else:
                # 中间产品，递归处理
                recipes = self.db.get_recipes_for_material(mat_id)
                if recipes:
                    # 使用第一个配方（可以扩展为让用户选择）
                    recipe = recipes[0]
                    child_node = ProductionNode(mat_id, total_quantity, recipe, node.level + 1)
                    node.children.append(child_node)
                    self._build_production_tree(child_node, path.copy())
                else:
                    # 没有配方，作为基础材料处理
                    child_node = ProductionNode(mat_id, total_quantity, None, node.level + 1)
                    node.children.append(child_node)

        # 移除当前节点从路径
        path.pop()

    def _flatten_material_requirements(self, node, requirements_dict):
        """扁平化材料需求（用于简单显示）"""
        if not node.children:  # 叶子节点（基础材料）
            material = self.db.materials.get(node.material_id)
            if material:
                if material.name_zh in requirements_dict:
                    requirements_dict[material.name_zh] += node.quantity
                else:
                    requirements_dict[material.name_zh] = node.quantity
        else:
            # 递归处理子节点
            for child in node.children:
                self._flatten_material_requirements(child, requirements_dict)

    def _calculate_facility_stats(self, node):
        """计算生产线统计"""
        facility_stats = {}

        def _collect_facility_stats(node):
            if node.recipe:
                facility_key = f"{node.recipe.facility_type}"
                if node.recipe.facility_size:
                    facility_key += f"-{node.recipe.facility_size}"

                if facility_key not in facility_stats:
                    facility_stats[facility_key] = {
                        'runs': 0,
                        'total_time': 0,
                        'materials': {}
                    }

                facility_stats[facility_key]['runs'] += node.runs_needed
                facility_stats[facility_key]['total_time'] += node.production_time

                # 收集该生产线所需的材料
                for mat_id, quantity in node.recipe.input_materials.items():
                    material = self.db.materials.get(mat_id)
                    if material:
                        total_qty = quantity * node.runs_needed
                        if material.name_zh in facility_stats[facility_key]['materials']:
                            facility_stats[facility_key]['materials'][material.name_zh] += total_qty
                        else:
                            facility_stats[facility_key]['materials'][material.name_zh] = total_qty

            for child in node.children:
                _collect_facility_stats(child)

        _collect_facility_stats(node)
        return facility_stats

    def _format_input_materials(self, input_materials):
        """格式化输入材料显示"""
        materials_desc = []
        for mat_id, quantity in input_materials.items():
            material = self.db.materials.get(mat_id)
            if material:
                materials_desc.append(f"{material.name_zh}×{quantity}")
        return " + ".join(materials_desc)

    def _format_output_materials(self, output_materials):
        """格式化输出材料显示"""
        materials_desc = []
        for mat_id, quantity in output_materials.items():
            material = self.db.materials.get(mat_id)
            if material:
                materials_desc.append(f"{material.name_zh}×{quantity}")
        return " + ".join(materials_desc)

    def _format_time(self, seconds):
        """格式化时间显示 - 基于秒"""
        if seconds < 60:
            # 小于1分钟，用秒表示
            return f"{int(seconds)} 秒"
        elif seconds < 3600:  # 1小时 = 3600秒
            # 小于1小时，用分钟和秒表示
            minutes = int(seconds // 60)
            remaining_seconds = seconds % 60
            if remaining_seconds == 0:
                return f"{minutes} 分钟"
            else:
                return f"{minutes} 分钟 {int(remaining_seconds)} 秒"
        elif seconds < 86400:  # 24小时 = 86400秒
            # 小于24小时，用小时和分钟表示
            hours = int(seconds // 3600)
            remaining_minutes = int((seconds % 3600) // 60)
            if remaining_minutes == 0:
                return f"{hours} 小时"
            else:
                return f"{hours} 小时 {remaining_minutes} 分钟"
        else:
            # 大于等于24小时，用天和小时表示
            days = int(seconds // 86400)
            remaining_hours = int((seconds % 86400) // 3600)
            if remaining_hours == 0:
                return f"{days} 天"
            else:
                return f"{days} 天 {remaining_hours} 小时"

    def display_production_tree(self, node, indent=0):
        """显示生产树"""
        material = self.db.materials.get(node.material_id)
        if not material:
            return ""

        prefix = "  " * indent
        time_str = self._format_time(node.production_time) if node.production_time > 0 else "基础材料"

        result = f"{prefix}└─ {material.name_zh} × {node.quantity:.1f} ({time_str})"

        if node.recipe:
            facility_desc = f"{node.recipe.facility_type}"
            if node.recipe.facility_size:
                facility_desc += f"-{node.recipe.facility_size}"
            result += f" [{facility_desc}, {node.runs_needed:.0f}次运行]"

        result += "\n"

        for child in node.children:
            result += self.display_production_tree(child, indent + 1)

        return result

    def display_facility_stats(self, facility_stats, facility_configs=None, strategy='parallel'):
        """显示生产线统计"""
        if not facility_stats:
            return "无生产线需求"

        result = ""
        for facility, stats in sorted(facility_stats.items()):
            config = facility_configs.get(facility, {}) if facility_configs else {}
            count = config.get('count', 1)
            efficiency = config.get('efficiency', 1.0)
            can_serial = config.get('can_serial', False)

            result += f"\n{facility}:\n"
            result += f"  配置: {count}条生产线, 效率: {efficiency:.1%}"
            if can_serial:
                result += f", 可串联"
            result += f"\n"

            result += f"  运行次数: {stats['runs']:.0f} 次\n"

            # 计算不同策略下的时间
            base_time = stats['total_time']
            adjusted_time = base_time / efficiency

            result += f"  基础生产时间: {self._format_time(base_time)}\n"
            result += f"  调整后时间: {self._format_time(adjusted_time)}\n"

            if strategy == 'parallel':
                parallel_time = adjusted_time / count
                result += f"  并行生产时间: {self._format_time(parallel_time)}\n"
            elif strategy == 'serial':
                result += f"  串联生产时间: {self._format_time(adjusted_time)}\n"

            if stats['materials']:
                result += f"  所需材料:\n"
                for material, quantity in sorted(stats['materials'].items()):
                    result += f"    - {material}: {quantity:.1f}\n"

        return result

    def display_strategy_comparison(self, optimization_result):
        """显示策略比较"""
        result = "\n生产策略比较:\n"
        result += "-" * 40 + "\n"

        for strategy_name, data in optimization_result['all_strategies'].items():
            marker = " → " if strategy_name == optimization_result['best_strategy'] else "   "
            result += f"{marker}{data['name']}: {self._format_time(data['time'])}\n"
            result += f"      {data['description']}\n"

        result += f"\n推荐策略: {optimization_result['best_name']}\n"
        result += f"最优时间: {self._format_time(optimization_result['best_time'])}"

        return result


class ConsoleUI:
    """控制台用户界面"""

    def __init__(self):
        self.db = MaterialDatabase()
        self.calculator = ProductionCalculator(self.db)
        self.running = True

    def clear_screen(self):
        """清屏"""
        os.system('cls' if os.name == 'nt' else 'clear')

    def show_header(self, title):
        """显示标题"""
        self.clear_screen()
        print("=" * 50)
        print(f"          EVE边境材料计算系统")
        print("=" * 50)
        print(f"当前操作: {title}")
        print("-" * 50)

    def main_menu(self):
        """主菜单"""
        while self.running:
            self.show_header("主菜单")
            print("请选择功能:")
            print("1. 进入材料计算器")
            print("2. 数据库材料清单")
            print("3. 重新加载CSV数据")
            print("4. 退出程序")
            print("-" * 50)

            choice = input("请输入选择 (1-4): ").strip()

            if choice == "1":
                self.material_calculator()
            elif choice == "2":
                self.material_list()
            elif choice == "3":
                self.reload_csv_data()
            elif choice == "4":
                self.running = False
                print("感谢使用，再见！")
            else:
                input("无效选择，按回车键继续...")

    def material_calculator(self):
        """材料计算器"""
        self.show_header("材料计算器")

        # 获取生产目标
        target_name = input("请输入要生产的材料名称 (中文/英文): ").strip()
        if not target_name:
            return

        # 查找材料
        target_material = self.db.get_material_by_name(target_name)
        if not target_material:
            print(f"\n未找到材料: {target_name}")
            similar = self.db.search_materials(target_name)
            if similar:
                print("您是不是要找:")
                for material in similar:
                    print(f"  - {material.name_zh} ({material.name_en})")
                print()
            input("按回车键返回...")
            return

        # 获取生产数量
        try:
            quantity = float(input(f"请输入要生产的数量 [{target_material.name_zh}]: ").strip())
        except ValueError:
            input("无效数量，按回车键返回...")
            return

        # 选择生产策略
        print("\n选择生产策略:")
        strategies = self.calculator.optimizer.get_available_strategies()
        for i, (key, strategy_info) in enumerate(strategies.items(), 1):
            print(f"{i}. {strategy_info['name']}")
            print(f"   {strategy_info['description']}")

        while True:
            try:
                choice = int(input("\n请选择策略编号: "))
                if 1 <= choice <= len(strategies):
                    strategy_key = list(strategies.keys())[choice - 1]
                    break
                else:
                    print("无效选择，请重新输入。")
            except ValueError:
                print("请输入数字。")

        # 计算生产计划
        print("\n正在计算生产计划...")
        plan = self.calculator.calculate_production_plan(
            target_material.name_zh, quantity, production_strategy=strategy_key)

        if plan:
            self._display_production_plan(plan)
        else:
            print("计算生产计划失败")

        input("\n按回车键返回主菜单...")

    def _display_production_plan(self, plan):
        """显示生产计划"""
        print(f"\n=== 生产计划: {plan['target_material']} x {plan['target_quantity']} ===")
        print("=" * 50)

        if plan['recipe_used']:
            print(f"使用配方: {plan['recipe_used'].name}")
            facility_desc = f"{plan['recipe_used'].facility_type}"
            if plan['recipe_used'].facility_size:
                facility_desc += f"-{plan['recipe_used'].facility_size}"
            print(f"所需设施: {facility_desc}")

            # 显示所有产出
            if len(plan['recipe_used'].output_materials) > 1:
                print("产出材料:")
                for mat_id, qty in plan['recipe_used'].output_materials.items():
                    material = self.db.materials.get(mat_id)
                    if material:
                        # 计算总产出数量
                        main_output_qty = list(plan['recipe_used'].output_materials.values())[0]
                        total_qty = qty * (plan['target_quantity'] / main_output_qty)
                        print(f"  - {material.name_zh}: {total_qty:.1f} 个")

            if plan['recipe_used'].description:
                print(f"配方描述: {plan['recipe_used'].description}")

        # 显示策略比较
        strategy_comparison = self.calculator.display_strategy_comparison(
            plan['optimization_result'])
        print(strategy_comparison)

        # 显示当前策略的生产时间
        current_strategy_name = self.calculator.optimizer.strategies[
            plan['production_strategy']].get_display_name()
        print(f"\n当前策略 ({current_strategy_name}) 生产时间: {self.calculator._format_time(plan['production_time'])}")

        # 显示生产线统计
        print(f"\n生产线需求统计:")
        print("-" * 50)
        facility_stats_display = self.calculator.display_facility_stats(
            plan['facility_stats'], plan['facility_configs'], plan['production_strategy'])
        print(facility_stats_display)

        # 显示完整的生产树
        print(f"\n完整生产链:")
        print("-" * 50)
        tree_display = self.calculator.display_production_tree(plan['production_tree'])
        print(tree_display)

        # 显示扁平化的材料需求
        if plan['required_materials']:
            print(f"\n材料需求汇总:")
            for material_name, quantity in sorted(plan['required_materials'].items()):
                print(f"  - {material_name}: {quantity:.1f} 个")

    def material_list(self):
        """材料清单"""
        self.show_header("数据库材料清单")

        print("材料列表:")
        print("-" * 60)
        print(f"{'中文名称':<15} {'类型':<8} {'配方数':<6}")
        print("-" * 60)

        for material in sorted(self.db.materials.values(), key=lambda x: x.name_zh):
            material_type = "基础" if material.is_raw else "产品"
            recipes_count = len(self.db.get_recipes_for_material(material.id))
            print(f"{material.name_zh:<15} {material_type:<8} {recipes_count:<6}")

        print(f"\n总计: {len(self.db.materials)} 种材料")

        # 显示配方统计
        total_recipes = sum(len(recipes) for recipes in self.db.recipes.values())
        print(f"配方总数: {total_recipes} 个")

        # 按设施类型统计
        facility_stats = {}
        for recipes in self.db.recipes.values():
            for recipe in recipes:
                key = f"{recipe.facility_type}"
                if recipe.facility_size:
                    key += f"-{recipe.facility_size}"
                facility_stats[key] = facility_stats.get(key, 0) + 1

        print("\n按生产线类型统计:")
        for facility, count in sorted(facility_stats.items()):
            print(f"  {facility}: {count} 个配方")

        input("\n按回车键返回...")

    def reload_csv_data(self):
        """重新加载CSV数据"""
        self.show_header("重新加载CSV数据")

        print("正在重新加载CSV数据...")

        # 重新创建数据库实例
        self.db = MaterialDatabase()
        self.calculator = ProductionCalculator(self.db)

        print("CSV数据重新加载完成！")
        input("按回车键返回主菜单...")


def main():
    """主程序"""
    try:
        # 设置控制台编码（原bat文件功能）
        if os.name == 'nt':
            os.system('chcp 65001 > nul')
            os.system('title EVE边境材料计算系统')

        print("正在启动EVE边境材料计算系统...")

        app = ConsoleUI()
        app.main_menu()

    except KeyboardInterrupt:
        print("\n\n程序被用户中断")
    except Exception as e:
        print(f"程序运行出错: {e}")
        input("按回车键退出...")


if __name__ == "__main__":
    main()